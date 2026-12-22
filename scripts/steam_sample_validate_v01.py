"""抽 2,000 条中英各半的验证样本，用于检验 42 标签码本能否迁移到中文短评。

设计:
  - 只用成熟评论(发售后 90 天之后)，与主面板口径一致
  - 每语言 1,000 条；每个可用格保底 2 条，其余按成熟样本量成比例分配
  - 影之刃零只作个案，不进验证样本
  - 保留 review_text 供标注，附 text_length 便于事后看"短评漏标"是否集中在极短文本
"""
import csv
import json
import random
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(r"D:\BaiduSyncdisk\成都理工大学重要文件夹\2026年论文\Steam_Research"
            r"\Paper_B_Attribute_Kano\data\raw_full_2023Q3_2026Q4")
POOL = ROOT.parent / "candidate_pool_v01.csv"
PANEL = ROOT.parent.parent / "analysis" / "panel_v01" / "panel_cells.csv"
OUT = ROOT.parent / "sample_validate_v01"
OUT.mkdir(parents=True, exist_ok=True)

PER_LANGUAGE = 1000
FLOOR = 2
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
    """Floor per cell, then hand out the rest in proportion to matured size."""
    total = sum(c["matured"] for c in cells)
    spare = budget - FLOOR * len(cells)
    quota = {}
    for cell in cells:
        share = spare * cell["matured"] / total
        quota[cell["key"]] = FLOOR + int(share)
    # hand out what integer truncation left over, biggest cells first
    left = budget - sum(quota.values())
    for cell in sorted(cells, key=lambda c: -c["matured"])[:max(left, 0)]:
        quota[cell["key"]] += 1
    return quota


def reservoir(path, need, cutoff, release_ts):
    """Keep `need` matured rows drawn uniformly without loading the file."""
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
                    "app_id": app_id,
                    "game": game,
                    "language": language,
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
        print(f"{language}: 目标 {budget} 实取 {got} ({len(quota)} 格)")

    random.shuffle(rows)
    target = OUT / "sample_validate.csv"
    with target.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    for language in ("english", "schinese"):
        subset = [r for r in rows if r["language"] == language]
        lengths = sorted(r["text_length"] for r in subset)
        print(f"{language}: {len(subset)} 条, 文本长度中位 {lengths[len(lengths) // 2]}, "
              f"极短(<10字符) {sum(1 for x in lengths if x < 10)} 条")
    print(f"样本: {target}")


if __name__ == "__main__":
    main()