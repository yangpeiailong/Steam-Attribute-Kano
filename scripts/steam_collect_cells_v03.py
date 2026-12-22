"""Full-fidelity Steam collection, one cell at a time, append-only.

Three problems shaped this script, in order of how they showed up:

  1. Scale. --cap 0 means "take the whole cell". Black Myth in 2024Q3 alone holds
     ~805k Chinese reviews; buffering that in memory and dumping one JSON at the
     end means an 800 MB write and a full re-read on every resume. So reviews are
     appended to <quarter>.jsonl page by page, and the cursor lives in a separate
     small <quarter>.meta.json. A crash costs one page of work, not the cell.
  2. DNS. The campus resolver answers NXDOMAIN for Steam hostnames, while the
     addresses themselves are reachable. --doh asks a public DoH resolver for the
     address and pins it at the resolver layer; TLS still validates the real
     hostname. No tunnel, no proxy.
  3. Address rotation. The campus network blackholes individual Steam addresses
     for stretches of time: 184.26.43.202 answers one minute and times out the
     next, while its siblings stay up. So the script keeps a candidate pool,
     probes for a live one, and rotates on connection failure instead of dying.

Resume is idempotent at the cell level: a cell whose meta says done is skipped.
A crash between the append and the meta write can duplicate one page; the merge
step dedupes on recommendationid, so no cleaning is needed here.

Layout:
    <out>/<appid>_<name>__<language>/<quarter>.jsonl
    <out>/<appid>_<name>__<language>/<quarter>.meta.json

Usage (no proxy, campus-network safe):
    python steam_collect_cells_v02.py --out-root DIR --doh \
        --appids "2358720:BlackMythWukong" --language schinese --cap 0
"""

import argparse
import gzip
import json
import os
import socket
import ssl
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPSHandler, ProxyHandler, Request, build_opener

PAGE = 100
API_HOST = "api.steampowered.com"
DOH_SERVERS = ("223.5.5.5", "119.29.29.29", "1.12.4.4", "223.6.6.6", "180.76.76.76")
# Addresses that have answered at some point in this project. Akamai rotates
# within these ranges and the campus filter is not consistent about which ones
# it drops, so a stale seed is still a useful candidate, not dead weight.
SEED_ADDRESSES = ("184.26.43.202", "184.26.43.214", "184.26.43.58",
                  "2.16.6.205", "2.16.6.226", "23.220.114.106")
PROBE_TIMEOUT = 3
SYNC_TRIES = 8

_PINNED = {"address": None}


class RateLimited(RuntimeError):
    pass


class NoRoute(RuntimeError):
    pass


def doh_addresses(host):
    """Collect A records from any reachable public resolver (plain HTTPS)."""
    context = ssl.create_default_context()
    opener = build_opener(ProxyHandler({}), HTTPSHandler(context=context))
    found = []
    for resolver in DOH_SERVERS:
        try:
            query = urlencode({"name": host, "type": "A"})
            with opener.open(f"https://{resolver}/resolve?{query}", timeout=15) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except Exception:
            continue
        found += [entry["data"] for entry in payload.get("Answer", [])
                  if entry.get("type") == 1]
    return found


def probe(address, timeout=PROBE_TIMEOUT):
    """A TCP handshake is not enough here.

    The campus filter lets SYN/ACK through and then resets or blackholes the
    TLS stream, so a connect-only probe happily returns a dead address and each
    bad pick costs a full request timeout. Validate with a real one-review call.
    """
    try:
        with socket.create_connection((address, 443), timeout=timeout):
            pass
    except OSError:
        return False

    context = ssl.create_default_context()
    payload = urlencode({"input_json": json.dumps({"appid": 105600, "num_per_page": 1})})
    path = f"/IUserReviewsService/GetAppReviews/v1/?{payload}"
    request = (f"GET {path} HTTP/1.1\r\nHost: {API_HOST}\r\n"
               f"User-Agent: SteamResearchProbe\r\nAccept: application/json\r\n"
               f"Connection: close\r\n\r\n")
    try:
        with socket.create_connection((address, 443), timeout=timeout) as raw:
            with context.wrap_socket(raw, server_hostname=API_HOST) as tls:
                tls.settimeout(8)
                tls.sendall(request.encode())
                head = tls.recv(64)
        return head.startswith(b"HTTP/1.") and b" 200" in head.split(b"\r\n")[0]
    except Exception:
        return False


def install_pin(host):
    """Resolve `host` to whatever _PINNED holds; TLS keeps validating `host`."""
    original = socket.getaddrinfo

    def getaddrinfo(name, *args, **kwargs):
        if name == host and _PINNED["address"]:
            return original(_PINNED["address"], *args, **kwargs)
        return original(name, *args, **kwargs)

    socket.getaddrinfo = getaddrinfo


class Endpoint:
    """Candidate addresses for the API host, with rotation on failure.

    A dropped address is usually not dead, only throttled: 184.26.43.202 times
    out at 15:31 and answers 200 again at 15:40. So a failure earns a cooldown,
    not a blacklist, and the pool is retried when everything is cooling.
    """

    COOLDOWN = 600

    def __init__(self, host, use_doh, memory_path=None):
        self.host = host
        self.use_doh = use_doh
        self.candidates = []
        self.cooldown = {}
        self.address = None
        self.healthy = []   # validated addresses, used in order of discovery
        self.memory_path = memory_path
        self.recent = self.load_recent()

    def load_recent(self):
        if not self.memory_path or not self.memory_path.exists():
            return []
        try:
            return [line.strip() for line in
                    self.memory_path.read_text(encoding="utf-8").splitlines()
                    if line.strip()]
        except OSError:
            return []

    def remember(self, address):
        """Persist addresses that actually answered.

        DoH keeps returning freshly rotated Akamai edges, most of which the
        campus filter drops within minutes. Addresses that worked before are the
        best predictors of what works next, so they are tried first.
        """
        if address in self.recent:
            self.recent.remove(address)
        self.recent.insert(0, address)
        self.recent = self.recent[:20]
        if self.memory_path:
            try:
                self.memory_path.write_text("\n".join(self.recent), encoding="utf-8")
            except OSError:
                pass

    def refresh(self):
        pool = []
        if self.use_doh:
            discovered = doh_addresses(self.host)
            print(f"DoH {self.host} -> {', '.join(discovered) or 'no answer'}", flush=True)
            pool = list(discovered)
        # interleave remembered and seed addresses so a short probe window still
        # reaches the ones with a track record
        fallback = self.recent + list(SEED_ADDRESSES)
        merged, i, j = [], 0, 0
        while i < len(pool) or j < len(fallback):
            if i < len(pool):
                merged.append(pool[i]); i += 1
            if j < len(fallback):
                merged.append(fallback[j]); j += 1
        seen, ordered = set(), []
        for address in merged:
            if address not in seen:
                seen.add(address)
                ordered.append(address)
        now = time.time()
        self.candidates = [a for a in ordered
                           if self.cooldown.get(a, 0) <= now]

    def connect(self):
        """Hand back an address that a real request has already succeeded from.

        Probing costs up to 11s per candidate when the filter is active, and the
        old code re-probed on every single reconnection, which is what dragged
        the run down to 43k rows/hour. Validated addresses are cached and reused
        until they fail.
        """
        while self.healthy:
            address = self.healthy[0]
            self.address = address
            install_pin(self.host)
            _PINNED["address"] = address
            print(f"using {address} (cached)", flush=True)
            return address

        for round_number in range(4):
            self.refresh()
            for address in self.candidates[:14]:
                if probe(address):
                    self.address = address
                    self.healthy.append(address)
                    self.remember(address)
                    install_pin(self.host)
                    _PINNED["address"] = address
                    print(f"using {address}", flush=True)
                    return address
            print(f"no candidate answered (round {round_number + 1}/4); waiting 45s", flush=True)
            time.sleep(45)
        raise NoRoute("no reachable address for " + self.host)

    def rotate(self):
        if self.address:
            self.cooldown[self.address] = time.time() + self.COOLDOWN
            if self.address in self.healthy:
                self.healthy.remove(self.address)
            print(f"  {self.address} dropped; cooling {self.COOLDOWN}s", flush=True)
        self.address = None
        return self.connect()


def quarter_bounds(label):
    year, q = int(label[:4]), int(label[-1])
    start_month = 3 * (q - 1) + 1
    start = datetime(year, start_month, 1, tzinfo=timezone.utc)
    end = datetime(year + (start_month == 10), (start_month + 3 - 1) % 12 + 1, 1,
                   tzinfo=timezone.utc)
    return int(start.timestamp()), int(end.timestamp())


def quarter_range(first, last):
    y0, q0 = int(first[:4]), int(first[-1])
    y1, q1 = int(last[:4]), int(last[-1])
    out, y, q = [], y0, q0
    while (y, q) <= (y1, q1):
        out.append(f"{y}Q{q}")
        q += 1
        if q == 5:
            y, q = y + 1, 1
    return out


def fetch(app_id, cursor, start, end, language, opener, tries=1):
    """One request. Retrying is fetch_page's job, not here.

    The old version retried four times inside, each with a 45s timeout and a
    5/10/15s sleep. On an address the campus filter had already blackholed that
    burned about three minutes before the caller even learned anything, which is
    how the run dropped to 13k rows/hour on 2025-12-18 morning while a single
    page took 1.1s whenever it connected.
    """
    query = urlencode({"input_json": json.dumps({
        "appid": app_id, "languages": [language], "purchase_type": 1,
        "review_type": 0, "filter": 1, "num_per_page": PAGE,
        "cursor": cursor, "date_range_start": start, "date_range_end": end - 1,
    })})
    url = f"https://{API_HOST}/IUserReviewsService/GetAppReviews/v1/?{query}"
    request = Request(url, headers={"User-Agent": "SteamResearchBot",
                                    "Accept": "application/json"})
    for attempt in range(tries):
        try:
            with opener.open(request, timeout=20) as response:
                body = response.read()
                if response.headers.get("Content-Encoding", "").lower() == "gzip":
                    body = gzip.decompress(body)
                payload = json.loads(body.decode("utf-8"))
        except HTTPError as error:
            if error.code == 429:
                raise RateLimited("Steam rate limited") from error
            if error.code < 500 or attempt == tries - 1:
                raise
            time.sleep(5 * (attempt + 1))
            continue
        except (URLError, TimeoutError, ValueError, OSError):
            if attempt == tries - 1:
                raise
            time.sleep(5 * (attempt + 1))
            continue
        page = payload.get("response", payload)
        page.setdefault("reviews", [])
        return page
    raise RuntimeError("unreachable")


def write_meta(path, meta):
    """Baidu sync holds files open now and then; wait it out, never give up.

    Bailing out after a fixed number of retries costs a whole cell: the caller
    treats the exception as "this cell failed" and moves on, so the pages already
    fetched stay on disk but the cell is never marked done. Waiting is cheaper.
    """
    payload = json.dumps(meta, ensure_ascii=False, indent=2)
    attempt = 0
    while True:
        try:
            temporary = path.with_suffix(".tmp")
            temporary.write_text(payload, encoding="utf-8")
            os.replace(temporary, path)
            return
        except (PermissionError, OSError) as error:
            attempt += 1
            if attempt % 5 == 1:
                print(f"  {path.name} locked ({error.__class__.__name__}), "
                      f"waited {attempt - 1} rounds", flush=True)
            time.sleep(15)


def append_rows(path, rows):
    """Same reason: reopen per page so a sync lock costs one page, not a cell."""
    payload = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    attempt = 0
    while True:
        try:
            with path.open("a", encoding="utf-8") as sink:
                sink.write(payload)
                sink.flush()
                os.fsync(sink.fileno())
            return
        except (PermissionError, OSError) as error:
            attempt += 1
            if attempt % 5 == 1:
                print(f"  {path.name} locked ({error.__class__.__name__}), "
                      f"waited {attempt - 1} rounds", flush=True)
            time.sleep(15)


def fetch_page(app_id, cursor, start, end, language, args):
    """One page, retried forever.

    An unattended overnight run must not die because the campus filter dropped
    four connections in a row, which is exactly what happened on 2025-12-17:
    the old code raised after the fourth failure and the whole game list was
    abandoned. Here every failure just rotates the address and waits.
    """
    while True:
        try:
            return fetch(app_id, cursor, start, end, language, args.opener)
        except RateLimited:
            print(f"{app_id} | 429, backing off 300s", flush=True)
            time.sleep(300)
        except (URLError, TimeoutError, OSError, ValueError) as error:
            print(f"{app_id} | {error.__class__.__name__}; rotating", flush=True)
            if args.endpoint is not None:
                try:
                    args.endpoint.rotate()
                except NoRoute as route_error:
                    print(f"  {route_error}; whole pool blocked, sleeping 180s",
                          flush=True)
                    time.sleep(180)
            else:
                time.sleep(30)


def collect_cell(app_id, name, language, quarter, cap, args):
    folder = args.out_root / f"{app_id}_{name}__{language}"
    folder.mkdir(parents=True, exist_ok=True)
    jsonl = folder / f"{quarter}.jsonl"
    meta_path = folder / f"{quarter}.meta.json"
    start, end = quarter_bounds(quarter)

    meta = {"appid": app_id, "language": language, "quarter": quarter,
            "start_utc": start, "end_exclusive_utc": end,
            "cursor": "*", "total_cell": None, "collected": 0,
            "pages": 0, "done": False, "cap": cap}
    if meta_path.exists():
        meta.update(json.loads(meta_path.read_text(encoding="utf-8")))
        if meta.get("done"):
            print(f"{app_id} | {quarter} | done | {meta['collected']:,}", flush=True)
            return

    cursor = meta["cursor"]
    pages = meta["pages"]
    collected = meta["collected"]
    started = time.time()

    while True:
        page = fetch_page(app_id, cursor, start, end, language, args)

        summary = page.get("query_summary") or {}
        if meta["total_cell"] is None:
            meta["total_cell"] = int(summary.get("total_reviews")
                                     or page.get("total_matching") or 0)
        batch = page.get("reviews") or []
        if batch:
            append_rows(jsonl, batch)
        pages += 1
        collected += len(batch)

        new_cursor = page.get("cursor")
        finished = (not batch or not new_cursor or new_cursor == cursor
                    or (cap and collected >= cap)
                    or (meta["total_cell"] and collected >= meta["total_cell"]))
        meta.update({"cursor": new_cursor or cursor, "collected": collected,
                     "pages": pages, "done": bool(finished),
                     "updated_utc": int(time.time())})
        write_meta(meta_path, meta)

        if pages % 50 == 0:
            rate = collected / max(1e-9, time.time() - started) * 3600
            print(f"{app_id} | {quarter} | {collected:,}/{meta['total_cell']:,} "
                  f"| {rate:,.0f}/h", flush=True)
        if finished:
            break
        cursor = new_cursor
        time.sleep(args.delay)

    print(f"{app_id} | {quarter} | complete {collected:,}/{meta['total_cell']:,}",
          flush=True)


def acquire_lock(path):
    """One collector per tag, enforced by a pid file.

    Two processes writing the same cell is worse than either one stopping: each
    holds the .jsonl open, both hit PermissionError on the other's handle, and
    with the wait-forever policy in append_rows they simply stall with zero
    progress, which is exactly what happened on 2025-12-18 15:35.
    """
    if path.exists():
        try:
            other = int(path.read_text().strip() or 0)
        except ValueError:
            other = 0
        if other and other != os.getpid():
            alive = True
            try:
                import ctypes
                handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, other)
                if not handle:
                    alive = False
                else:
                    ctypes.windll.kernel32.CloseHandle(handle)
            except Exception:
                alive = True
            if alive:
                raise SystemExit(f"another collector holds {path.name} (pid {other})")
    path.write_text(str(os.getpid()), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-root", type=Path, required=True)
    parser.add_argument("--appids", required=True)
    parser.add_argument("--language", default="english", choices=("english", "schinese"))
    parser.add_argument("--start-quarter", default="2023Q3")
    parser.add_argument("--end-quarter", default="2026Q4")
    parser.add_argument("--cap", type=int, default=0,
                        help="0 = collect the whole cell; a positive value caps it.")
    parser.add_argument("--delay", type=float, default=0.5)
    parser.add_argument("--proxy", help="optional fallback; omit for direct access")
    parser.add_argument("--doh", action="store_true",
                        help="pin api.steampowered.com via public DoH, no proxy needed.")
    parser.add_argument("--tag", default="",
                        help="stream label, written to a _DONE marker on completion")
    parser.add_argument("--log", help="write progress here instead of stdout")
    args = parser.parse_args()

    # Write the log ourselves rather than trusting a redirected stdout: when the
    # launching scheduled task pointed stdout at a file the sync client had open,
    # every print blocked on a stuck pipe and the collector sat idle with a live
    # TCP connection and zero progress (2025-12-18 15:41).
    if args.log:
        stream = open(args.log, "a", encoding="utf-8", buffering=1)
        sys.stdout = stream
        sys.stderr = stream

    # An explicit empty ProxyHandler means "never use a proxy", which matters
    # here: Windows keeps ProxyServer=127.0.0.1:1080 in the registry after the
    # proxy client quits, and urllib would otherwise honour that dead address.
    proxies = {"http": args.proxy, "https": args.proxy} if args.proxy else {}
    args.opener = build_opener(ProxyHandler(proxies))

    args.out_root.mkdir(parents=True, exist_ok=True)
    acquire_lock(args.out_root / f".lock_{args.tag or args.language}")

    args.endpoint = None
    if args.doh and not args.proxy:
        args.endpoint = Endpoint(API_HOST, use_doh=True,
                                 memory_path=args.out_root / ".good_ips")
        args.endpoint.connect()

    quarters = quarter_range(args.start_quarter, args.end_quarter)
    games = [(int(p.split(":", 1)[0]), p.split(":", 1)[1])
             for p in args.appids.split(",") if p.strip()]

    print(f"{len(games)} games x {len(quarters)} quarters x {args.language} | "
          f"cap={'full' if not args.cap else args.cap}", flush=True)
    for app_id, name in games:
        for quarter in quarters:
            try:
                collect_cell(app_id, name, args.language, quarter, args.cap, args)
            except Exception as error:  # one bad cell must not end the run
                print(f"{app_id} | {quarter} | aborted: {error.__class__.__name__}: "
                      f"{error}", flush=True)
                time.sleep(60)

    if args.tag:
        marker = args.out_root / f"_DONE_{args.tag}.txt"
        marker.write_text(datetime.now().isoformat(), encoding="utf-8")
        print(f"stream {args.tag} finished", flush=True)


if __name__ == "__main__":
    main()