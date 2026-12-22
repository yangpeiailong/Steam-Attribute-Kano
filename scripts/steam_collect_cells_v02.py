"""Full-fidelity Steam collection, one cell at a time, append-only.

Differs from steam_collect_cells_v01.py in two ways, both forced by scale:

  * --cap 0 means "take the whole cell". Black Myth in 2024Q3 alone holds ~805k
    Chinese reviews; buffering that in memory and dumping one JSON at the end
    means an 800 MB write and a full re-read on every resume.
  * reviews are appended to <quarter>.jsonl page by page, and the cursor lives in
    a separate small <quarter>.meta.json. A crash costs one page of work, not the
    whole cell.

Resume is idempotent at the cell level: a cell whose meta says done is skipped.
A crash between the append and the meta write can duplicate one page; the merge
step dedupes on recommendationid, so no cleaning is needed here.

Layout:
    <out>/<appid>_<name>__<language>/<quarter>.jsonl
    <out>/<appid>_<name>__<language>/<quarter>.meta.json

Usage:
    python steam_collect_cells_v02.py --out-root DIR --proxy http://127.0.0.1:1080 \
        --appids "2358720:BlackMythWukong" --language schinese \
        --start-quarter 2023Q3 --end-quarter 2026Q4 --cap 0
"""

import argparse
import gzip
import json
import os
import socket
import ssl
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPSHandler, ProxyHandler, Request, build_opener

PAGE = 100

DOH_SERVERS = ("223.5.5.5", "1.12.4.4", "223.6.6.6")


def resolve_over_https(host):
    """Ask a public DoH resolver for A records.

    The campus resolver returns NXDOMAIN for Steam domains while the addresses
    themselves are reachable, so we only need the address, not a tunnel.
    Proxy settings are ignored on purpose: a stale 127.0.0.1:1080 in the
    Windows registry would otherwise turn this lookup into a dead end.
    """
    context = ssl.create_default_context()
    opener = build_opener(ProxyHandler({}), HTTPSHandler(context=context))
    for resolver in DOH_SERVERS:
        try:
            query = urlencode({"name": host, "type": "A"})
            with opener.open(f"https://{resolver}/resolve?{query}", timeout=15) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except Exception:
            continue
        answers = [entry["data"] for entry in payload.get("Answer", [])
                   if entry.get("type") == 1]
        if answers:
            return answers[0]
    raise RuntimeError(f"could not resolve {host} over HTTPS DNS")


def pin_host(host, address):
    """Redirect DNS for one hostname while keeping TLS SNI and certificate checks."""
    original = socket.getaddrinfo

    def getaddrinfo(name, *args, **kwargs):
        if name == host:
            return original(address, *args, **kwargs)
        return original(name, *args, **kwargs)

    socket.getaddrinfo = getaddrinfo


class RateLimited(RuntimeError):
    pass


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


def fetch(app_id, cursor, start, end, language, opener, tries=4):
    query = urlencode({"input_json": json.dumps({
        "appid": app_id, "languages": [language], "purchase_type": 1,
        "review_type": 0, "filter": 1, "num_per_page": PAGE,
        "cursor": cursor, "date_range_start": start, "date_range_end": end - 1,
    })})
    url = f"https://api.steampowered.com/IUserReviewsService/GetAppReviews/v1/?{query}"
    request = Request(url, headers={"User-Agent": "SteamResearchBot",
                                    "Accept": "application/json"})
    for attempt in range(tries):
        try:
            with opener.open(request, timeout=90) as response:
                body = response.read()
                if response.headers.get("Content-Encoding", "").lower() == "gzip":
                    body = gzip.decompress(body)
                payload = json.loads(body.decode("utf-8"))
        except HTTPError as error:
            if error.code == 429:
                raise RateLimited("Steam rate limited; rerun the same command to resume.")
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


SYNC_TRIES = 8


def write_meta(path, meta):
    """Baidu sync holds files open now and then; retry instead of dying."""
    payload = json.dumps(meta, ensure_ascii=False, indent=2)
    for attempt in range(SYNC_TRIES):
        try:
            temporary = path.with_suffix(".tmp")
            temporary.write_text(payload, encoding="utf-8")
            os.replace(temporary, path)
            return
        except (PermissionError, OSError) as error:
            if attempt == SYNC_TRIES - 1:
                raise
            print(f"  {path.name} locked ({error.__class__.__name__}), retry "
                  f"{attempt + 1}", flush=True)
            time.sleep(10 * (attempt + 1))


def append_rows(path, rows):
    """Same reason: reopen per page so a sync lock costs one page, not a cell."""
    payload = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    for attempt in range(SYNC_TRIES):
        try:
            with path.open("a", encoding="utf-8") as sink:
                sink.write(payload)
                sink.flush()
                os.fsync(sink.fileno())
            return
        except (PermissionError, OSError) as error:
            if attempt == SYNC_TRIES - 1:
                raise
            print(f"  {path.name} locked ({error.__class__.__name__}), retry "
                  f"{attempt + 1}", flush=True)
            time.sleep(10 * (attempt + 1))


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
        for throttle in range(4):
            try:
                page = fetch(app_id, cursor, start, end, language, args.opener)
                break
            except RateLimited:
                if throttle == 3:
                    raise
                print(f"{app_id} | {quarter} | 429, backing off "
                      f"{(throttle + 1) * 120}s", flush=True)
                time.sleep((throttle + 1) * 120)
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-root", type=Path, required=True)
    parser.add_argument("--appids", required=True)
    parser.add_argument("--language", default="english", choices=("english", "schinese"))
    parser.add_argument("--start-quarter", default="2023Q3")
    parser.add_argument("--end-quarter", default="2026Q4")
    parser.add_argument("--cap", type=int, default=0,
                        help="0 = collect the whole cell; a positive value caps it.")
    parser.add_argument("--delay", type=float, default=1.0)
    parser.add_argument("--proxy")
    parser.add_argument("--doh", action="store_true",
                        help="pin api.steampowered.com via public DoH, no proxy needed.")
    args = parser.parse_args()

    quarters = quarter_range(args.start_quarter, args.end_quarter)
    games = [(int(p.split(":", 1)[0]), p.split(":", 1)[1])
             for p in args.appids.split(",") if p.strip()]
    # An explicit empty ProxyHandler means "never use a proxy", which matters
    # here: Windows keeps ProxyServer=127.0.0.1:1080 in the registry after the
    # proxy client quits, and urllib would otherwise honour that dead address.
    proxies = {"http": args.proxy, "https": args.proxy} if args.proxy else {}
    args.opener = build_opener(ProxyHandler(proxies))
    if args.doh:
        address = resolve_over_https("api.steampowered.com")
        pin_host("api.steampowered.com", address)
        print(f"DoH: api.steampowered.com -> {address}", flush=True)

    print(f"{len(games)} games x {len(quarters)} quarters x {args.language} | "
          f"cap={'full' if not args.cap else args.cap}", flush=True)
    for app_id, name in games:
        for quarter in quarters:
            try:
                collect_cell(app_id, name, args.language, quarter, args.cap, args)
            except RateLimited as error:
                raise SystemExit(f"{error} (stopped at {app_id} {quarter})") from error


if __name__ == "__main__":
    main()