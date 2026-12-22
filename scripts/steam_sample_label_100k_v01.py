"""抽 10 万条标注样本：中英各 5 万，按格分层，每格保底 100 条。

口径(与主面板一致):
  - 只用成熟评论(发售后 90 天之后)
  - 影之刃零只作个案，不进抽样
  - 每格保底 100 条，不足则全取；剩余额度按该格成熟样本量成比例分配
输出 sample_label_100k_v01/sample_label_100k.csv，字段与验证样本一致。
"""
import csv
import json
import random
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = Path(r"D:\BaiduSyncdisk\成都理工大学重要文件夹\2026年论文\Steam_Research"
            r"\Paper_B_Attribute_Kano")
ROOT = BASE / "data" / "raw_full_2023Q3_2026Q4"
POOL = BASE / "data" / "candidate_pool_v01.csv"
PANEL = BASE / "analysis" / "panel_v01" / "panel_cells.csv"
OUT = BASE / "data" / "sample_label_100k_v01"
OUT.mkdir(parents=True, exist_ok=True)

PER_LANGUAGE = 50_000
FLOOR = 100
MATURITY_DAYS = 90
CASE_ONLY = {4115450}
RELEASE_OVERRIDES = {
    1145360: datetime(2020, 9, 17, tzinfo=timezone.utc),
    1623730: datetime(2024, 1, 19, tzinfo=timezone.utc),
}
random.seed(20261221)


def release_dates():
    stamps = {}
    with POOL.open(encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            stamps[int(row["appid"])] = datetime.strptime(
                row["released"], "%b %d, %Y").replace(tzinfo=timezone.utc)
    stamps.update(RELEASE_OVERRIDES)
    return stamps


def allocate(cells, budget):
    total = sum(c["matured"] for c in cells)
    quota, fixed = {}, 0
    for cell in cells:
        quota[cell["key"]] = min(FLOOR, cell["matured"])
        fixed += quota[cell["key"]]
    spare = max(budget - fixed, 0)
    for cell in cells:
        extra = int(spare * cell["matured"] / total)
        quota[cell["key"]] = min(cell["matured"], quota[cell["key"]] + extra)
    # 整数截断剩下的额度补给最大的格
    left = budget - sum(quota.values())
    for cell in sorted(cells, key=lambda c: -c["matured"]):
        if left <= 0:
            break
        room = cell["matured"] - quota[cell["key"]]
        add = min(room, left)
        quota[cell["key"]] += add
        left -= add
    return quota


def reservoir(path, need, cutoff, release_ts):
    kept, seen = [], 0
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            row = json.loads(line)
            stamp = row.get("timestamp_created") or 0
            if stamp < cutoff or stamp < release_ts:
                continue
            seen += 1
            if len(kept) < need:
                kept.append(row)
            else:
                pick = random.randrange(seen)
                if pick < need:
                    kept[pick] = row
    return kept


def main():
    stamps = release_dates()
    cells = defaultdict(list)
    with PANEL.open(encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            app_id = int(row["appid"])
            if app_id in CASE_ONLY or int(row["matured"]) < 30:
                continue
            cells[row["language"]].append({
                "key": (app_id, row["game"], row["quarter"]),
                "matured": int(row["matured"]),
            })

    rows = []
    for language, budget in (("english", PER_LANGUAGE), ("schinese", PER_LANGUAGE)):
        quota = allocate(cells[language], budget)
        got = 0
        for (app_id, game, quarter), need in quota.items():
            release = stamps[app_id]
            cutoff = int((release + timedelta(days=MATURITY_DAYS)).timestamp())
            path = ROOT / f"{app_id}_{game}__{language}" / f"{quarter}.jsonl"
            kept = reservoir(path, need, cutoff, int(release.timestamp()))
            for row in kept:
                author = row.get("author") or {}
                rows.append({
                    "review_id": row["recommendationid"],
                    "app_id": app_id, "game": game, "language": language,
                    "period": quarter,
                    "voted_up": int(bool(row.get("voted_up"))),
                    "review_text": row.get("review") or "",
                    "text_length": len(row.get("review") or ""),
                    "playtime_forever": author.get("playtime_forever", ""),
                    "author_num_reviews": author.get("num_reviews", ""),
                    "votes_up": row.get("votes_up", ""),
                    "comment_count": row.get("comment_count", ""),
                })
                got += 1
        print(f"{language}: 目标 {budget:,} 实取 {got:,} ({len(quota)} 格)", flush=True)

    random.shuffle(rows)
    target = OUT / "sample_label_100k.csv"
    with target.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    for language in ("english", "schinese"):
        subset = [r for r in rows if r["language"] == language]
        lengths = sorted(r["text_length"] for r in subset)
        print(f"{language}: {len(subset):,} 条, 长度中位 {lengths[len(lengths)//2]}, "
              f"≥10字符 {sum(1 for x in lengths if x >= 10):,} 条")
    print(f"样本: {target}")


if __name__ == "__main__":
    main()