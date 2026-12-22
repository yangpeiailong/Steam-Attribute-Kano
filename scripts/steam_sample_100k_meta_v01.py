"""为 10 万标注样本补齐回归所需的评论元数据。

sample_label_100k.csv 当初只留了建模最小集，缺 votes_funny / weighted_vote_score /
steam_purchase / received_for_free / written_during_early_access / primarily_steam_deck /
refunded 七个控制变量。这里回扫原始 566 个 jsonl，只挑这 10 万个 recommendationid，
拼成 sample_label_100k_meta.csv，字段名与 sample_unstratified.csv 对齐，
以便直接喂给 steam_prca_noncomp_v01.py。
"""
import csv
import json
from pathlib import Path

BASE = Path(r"D:\BaiduSyncdisk\成都理工大学重要文件夹\2026年论文"
            r"\Steam_Research\Paper_B_Attribute_Kano\data")
RAW = BASE / "raw_full_2023Q3_2026Q4"
SAMPLE = BASE / "sample_label_100k_v01" / "sample_label_100k.csv"
OUT = BASE / "sample_label_100k_v01" / "sample_label_100k_meta.csv"

FIELDS = ["sample_id", "review_id", "app_id", "game", "language", "period", "voted_up",
          "review_text", "text_length", "playtime_forever", "author_num_reviews",
          "votes_up", "votes_funny", "weighted_vote_score", "comment_count",
          "steam_purchase", "received_for_free", "written_during_early_access",
          "primarily_steam_deck", "refunded"]


def main():
    with SAMPLE.open(encoding="utf-8-sig", newline="") as handle:
        sample = list(csv.DictReader(handle))
    wanted = {row["review_id"]: row for row in sample}
    print(f"样本 {len(sample):,} 条，待匹配 {len(wanted):,} 个 review_id")

    found = {}
    files = sorted(RAW.glob("*/*.jsonl"))
    for index, path in enumerate(files, 1):
        prefix, language = path.parent.name.split("__", 1)
        app_id, game = prefix.split("_", 1)
        period = path.stem
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                try:
                    record = json.loads(line)
                except ValueError:
                    continue
                rid = record.get("recommendationid")
                if rid not in wanted:
                    continue
                author = record.get("author") or {}
                text = record.get("review") or ""
                found[rid] = {
                    "review_id": rid, "app_id": app_id, "game": game,
                    "language": record.get("language", language), "period": period,
                    "voted_up": record.get("voted_up"),
                    "review_text": text, "text_length": len(text),
                    "playtime_forever": author.get("playtime_forever", ""),
                    "author_num_reviews": author.get("num_reviews", ""),
                    "votes_up": record.get("votes_up", ""),
                    "votes_funny": record.get("votes_funny", ""),
                    "weighted_vote_score": record.get("weighted_vote_score", ""),
                    "comment_count": record.get("comment_count", ""),
                    "steam_purchase": record.get("steam_purchase", ""),
                    "received_for_free": record.get("received_for_free", ""),
                    "written_during_early_access": record.get("written_during_early_access", ""),
                    "primarily_steam_deck": record.get("primarily_steam_deck", ""),
                    "refunded": record.get("refunded", ""),
                }
        if index % 50 == 0:
            print(f"  已扫 {index}/{len(files)} 个文件 | 命中 {len(found):,}")

    missing = set(wanted) - set(found)
    print(f"命中 {len(found):,} / {len(wanted):,} | 缺 {len(missing)}")
    if missing:
        print("缺失样例:", list(missing)[:5])

    with OUT.open("w", encoding="utf-8-sig", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        for row in sample:
            hit = found.get(row["review_id"])
            if hit is None:
                continue
            hit["sample_id"] = row.get("sample_id", row["review_id"])
            writer.writerow(hit)
    print(f"写出 {OUT}")


if __name__ == "__main__":
    main()