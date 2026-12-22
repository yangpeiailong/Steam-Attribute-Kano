"""导出人工双盲核对表：中英各 150 条，按文本长度分档抽样，不含模型标签。

编码方式与码本一致：在对应属性的列里填 POS / NEG / NEU，没提到就留空。
算一致性时按"属性×极性"逐格比对(Cohen's kappa)，看中文侧的边界是否与英文一致。
"""
import csv
import json
import random
from pathlib import Path

BASE = Path(r"D:\BaiduSyncdisk\成都理工大学重要文件夹\2026年论文\Steam_Research"
            r"\Paper_B_Attribute_Kano\data")
SAMPLE = BASE / "sample_validate_v01" / "sample_validate.csv"
LABELS = BASE / "labels_validate_v01" / "review_labels_42.csv"
OUT = BASE.parent / "analysis" / "label_validate_v01" / "blind_check_300.csv"

PER_LANGUAGE = 150
ATTRIBUTES = [f"A{i:02d}" for i in range(1, 15)]
random.seed(42)


def bucket(length):
    return "<10" if length < 10 else "10-29" if length < 30 else \
        "30-99" if length < 100 else "100+"


def main():
    texts = {}
    with SAMPLE.open(encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            texts[row["review_id"]] = row

    picked = []
    for language in ("english", "schinese"):
        subset = [r for r in texts.values() if r["language"] == language]
        by_bucket = {}
        for row in subset:
            by_bucket.setdefault(bucket(int(row["text_length"])), []).append(row)
        share = {k: len(v) / len(subset) for k, v in by_bucket.items()}
        for name, rows in by_bucket.items():
            take = max(1, round(PER_LANGUAGE * share[name]))
            picked += random.sample(rows, min(take, len(rows)))

    # make sure the quota is hit exactly after rounding
    while len(picked) > PER_LANGUAGE * 2:
        picked.pop()
    print(f"抽取 {len(picked)} 条")

    fieldnames = ["序号", "language", "game", "period", "text_length",
                  "review_text"] + ATTRIBUTES
    order = sorted(picked, key=lambda r: (r["language"], -int(r["text_length"])))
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
    print(f"长度分档: <10 {sum(1 for x in lengths if x < 10)}, "
          f"10-29 {sum(1 for x in lengths if 10 <= x < 30)}, "
          f"30-99 {sum(1 for x in lengths if 30 <= x < 100)}, "
          f"100+ {sum(1 for x in lengths if x >= 100)}")
    print(f"表格: {OUT}")


if __name__ == "__main__":
    main()