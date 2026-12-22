"""导出 100 条人际信度复核表：中英各 50，按长度分档分层，不含模型标签。

与 blind_check_300 的区别: 那次核的是"人 vs 模型"，这次核的是"人 vs 人"，
用来报标注信度(inter-coder reliability)。两位标注人各自独立填，不许对答案。
"""
import csv
import random
from pathlib import Path

BASE = Path(r"D:\BaiduSyncdisk\成都理工大学重要文件夹\2026年论文\Steam_Research"
            r"\Paper_B_Attribute_Kano")
SAMPLE = BASE / "data" / "sample_label_100k_v01" / "sample_label_100k.csv"
OUT = BASE / "analysis" / "label_validate_v01" / "reliability_100.csv"

PER_LANGUAGE = 50
ATTRIBUTES = [f"A{i:02d}" for i in range(1, 15)]
random.seed(2026)
random.seed(2026)


def bucket(length):
    return "<10" if length < 10 else "10-29" if length < 30 else \
        "30-99" if length < 100 else "100+"


def main():
    with SAMPLE.open(encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))

    picked = []
    for language in ("english", "schinese"):
        subset = [r for r in rows if r["language"] == language]
        by_bucket = {}
        for row in subset:
            by_bucket.setdefault(bucket(int(row["text_length"])), []).append(row)
        # 极短评(<10)也留一点，因为它决定"该不该给标签"的判断边界
        weights = {"<10": 0.2, "10-29": 0.35, "30-99": 0.3, "100+": 0.15}
        for name, share in weights.items():
            pool = by_bucket.get(name) or []
            take = max(1, round(PER_LANGUAGE * share))
            picked += random.sample(pool, min(take, len(pool)))
        # 补齐到 50 条
        while len([r for r in picked if r["language"] == language]) < PER_LANGUAGE:
            row = random.choice(subset)
            if row not in picked:
                picked.append(row)
        while len([r for r in picked if r["language"] == language]) > PER_LANGUAGE:
            for r in reversed(picked):
                if r["language"] == language:
                    picked.remove(r)
                    break

    fieldnames = ["序号", "language", "game", "period", "text_length",
                  "review_text"] + ATTRIBUTES
    order = sorted(picked, key=lambda r: (r["language"], int(r["text_length"])))
    with OUT.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for index, row in enumerate(order, 1):
            record = {"序号": index, "language": row["language"], "game": row["game"],
                      "period": row["period"], "text_length": row["text_length"],
                      "review_text": row["review_text"]}
            record.update({a: "" for a in ATTRIBUTES})
            writer.writerow(record)
    lengths = [int(r["text_length"]) for r in order]
    print(f"共 {len(order)} 条 | <10 {sum(1 for x in lengths if x < 10)}, "
          f"10-29 {sum(1 for x in lengths if 10 <= x < 30)}, "
          f"30-99 {sum(1 for x in lengths if 30 <= x < 100)}, "
          f"100+ {sum(1 for x in lengths if x >= 100)}")
    print(OUT)


if __name__ == "__main__":
    main()