"""Collect Steam reviews cell by cell (game x quarter x language), with a cap.

Why not just reuse steam_collect_panel_window_v03.py: full-window collection is
proportional to the total review volume, and the volume is enormous. Measured
throughput through the proxy is ~6 s/page (100 reviews), i.e. ~60k reviews/hour,
so the 24-game bilingual expansion would take ~83 hours. Nothing in the analysis
needs that: the labelled sample is fixed at ~100k, so what matters is coverage of
the game x quarter cells, not the raw count inside each cell.

This script therefore walks the cells and takes at most --cap reviews per cell,
recording the true cell size (total_matching) alongside, so proportional sampling
downstream can still use the correct weight.

Bias note: reviews come back newest-first within a cell, so a capped cell is a
sample of the tail of that quarter. With cap=2000 a cell is normally covered in
full; when a cell is larger, the sample skews toward the end of the quarter. Keep
the cap at or above the median cell size and record the shortfall per cell.

Output layout (one directory per game and language, as v03 does):

    <out>/<appid>_<name>__<language>/cells.csv      one row per quarter
    <out>/<appid>_<name>__<language>/<quarter>.json reviews + metadata

Usage:
    python steam_collect_cells_v01.py --out-root DIR --proxy http://127.0.0.1:1080 \
        --appids "2358720:BlackMythWukong" --language schinese \
        --start-quarter 2023Q3 --end-quarter 2026Q4 --cap 2000
"""

import argparse
import gzip
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import ProxyHandler, Request, build_opener


class RateLimited(RuntimeError):
    pass


def quarter_bounds(label):
    """'2023Q3' -> (start_epoch, end_epoch_exclusive) in UTC."""
    year, q = int(label[:4]), int(label[-1])
    start_month = 3 * (q - 1) + 1
    start = datetime(year, start_month, 1, tzinfo=timezone.utc)
    end = datetime(year + (start_month == 10), (start_month + 3 - 1) % 12 + 1, 1,
                   tzinfo=timezone.utc)
    return int(start.timestamp()), int(end.timestamp())


def quarter_range(first, last):
    y0, q0 = int(first[:4]), int(first[-1])
    y1, q1 = int(last[:4]), int(last[-1])
    out = []
    y, q = y0, q0
    while (y, q) <= (y1, q1):
        out.append(f"{y}Q{q}")
        q += 1
        if q == 5:
            y, q = y + 1, 1
    return out


def fetch(app_id, cursor, start, end, language, opener, page_size=100, tries=4):
    query = urlencode({"input_json": json.dumps({
        "appid": app_id, "languages": [language], "purchase_type": 1,
        "review_type": 0, "filter": 1, "num_per_page": page_size,
        "cursor": cursor, "date_range_start": start, "date_range_end": end - 1,
    })})
    url = f"https://api.steampowered.com/IUserReviewsService/GetAppReviews/v1/?{query}"
    request = Request(url, headers={"User-Agent": "SteamResearchBot",
                                    "Accept": "application/json"})
    for attempt in range(tries):
        try:
            with opener.open(request, timeout=60) as response:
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
        except (URLError, TimeoutError, ValueError):
            if attempt == tries - 1:
                raise
            time.sleep(5 * (attempt + 1))
            continue
        page = payload.get("response", payload)
        page.setdefault("reviews", [])
        return page
    raise RuntimeError("unreachable")


def save_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as target:
        json.dump(payload, target, ensure_ascii=False)
    os.replace(temporary, path)


def collect_cell(app_id, name, language, quarter, cap, args):
    destination = args.out_root / f"{app_id}_{name}__{language}" / f"{quarter}.json"
    start, end = quarter_bounds(quarter)

    total = None
    reviews = {}
    cursor = "*"
    pages = 0

    if destination.exists():
        old = json.loads(destination.read_text(encoding="utf-8"))
        meta = old.get("metadata", {})
        if meta.get("total_cell") is not None and pages_done_ok(meta, cap):
            print(f"{app_id} | {quarter} | already done | "
                  f"{meta.get('collected', 0):,}/{meta.get('total_cell', 0):,}", flush=True)
            return
        reviews = {str(r["recommendationid"]): r for r in old.get("reviews", [])}
        cursor = meta.get("cursor", "*")
        total = meta.get("total_cell")

    page_cap = max(1, (cap + 99) // 100)
    while pages < page_cap:
        page = fetch(app_id, cursor, start, end, language, args.opener)
        summary = page.get("query_summary") or {}
        if total is None:
            total = int(summary.get("total_reviews") or page.get("total_matching") or 0)
        batch = page.get("reviews") or []
        for row in batch:
            reviews[str(row["recommendationid"])] = row
        pages += 1
        new_cursor = page.get("cursor")
        if not batch or not new_cursor or new_cursor == cursor:
            break
        cursor = new_cursor
        if len(reviews) >= cap:
            break
        time.sleep(args.delay)

    rows = list(reviews.values())[:cap]
    save_json(destination, {
        "metadata": {
            "appid": app_id, "language": language, "quarter": quarter,
            "start_utc": start, "end_exclusive_utc": end,
            "total_cell": total, "collected": len(rows),
            "capped": bool(total and len(rows) < total),
            "cursor": cursor, "cap": cap,
        },
        "reviews": rows,
    })
    print(f"{app_id} | {quarter} | {len(rows):,}/{total:,} "
          f"{'CAP' if total and len(rows) < total else 'full'}", flush=True)


def pages_done_ok(meta, cap):
    total = meta.get("total_cell") or 0
    collected = meta.get("collected") or 0
    return collected >= min(total, cap)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-root", type=Path, required=True)
    parser.add_argument("--appids", required=True,
                        help='Comma list of appid:name pairs, e.g. "2358720:BlackMythWukong".')
    parser.add_argument("--language", default="english", choices=("english", "schinese"))
    parser.add_argument("--start-quarter", default="2023Q3")
    parser.add_argument("--end-quarter", default="2026Q4")
    parser.add_argument("--cap", type=int, default=2000,
                        help="Max reviews kept per cell (quarter x language x game).")
    parser.add_argument("--delay", type=float, default=1.0)
    parser.add_argument("--proxy")
    args = parser.parse_args()

    quarters = quarter_range(args.start_quarter, args.end_quarter)
    games = [(int(p.split(":", 1)[0]), p.split(":", 1)[1])
             for p in args.appids.split(",") if p.strip()]
    args.opener = (build_opener(ProxyHandler({"http": args.proxy, "https": args.proxy}))
                   if args.proxy else build_opener())

    print(f"{len(games)} games x {len(quarters)} quarters x {args.language} | cap={args.cap}",
          flush=True)
    for app_id, name in games:
        for quarter in quarters:
            try:
                collect_cell(app_id, name, args.language, quarter, args.cap, args)
            except RateLimited as error:
                raise SystemExit(f"{error} (stopped at {app_id} {quarter})") from error


if __name__ == "__main__":
    main()