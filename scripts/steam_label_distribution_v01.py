"""10 万条标注的分布初检。

输出：
- dist_by_attribute.csv：逐属性 × 语言的提及率、极性构成
- dist_by_quarter.csv：逐季度规模与标签密度
- dist_by_length.csv：按长度分档的提及率（复核中文短评口径）
- distribution_summary.json：总体口径 + 与 2,000 条验证样本的对照
"""
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

BASE = Path(r"D:\BaiduSyncdisk\成都理工大学重要文件夹\2026年论文"
            r"\Steam_Research\Paper_B_Attribute_Kano")
FULL = BASE / "data" / "labels_100k_v01" / "review_labels_42.csv"
FULL_SAMPLE = BASE / "data" / "sample_label_100k_v01" / "sample_label_100k.csv"
VALID = BASE / "data" / "labels_validate_fs2_v01" / "review_labels_42.csv"
VALID_SAMPLE = BASE / "data" / "sample_validate_v01" / "sample_validate.csv"
OUT = BASE / "analysis" / "labels_100k_v01"
OUT.mkdir(parents=True, exist_ok=True)

ATTRIBUTES = [f"A{i:02d}" for i in range(1, 15)]
POLARITIES = ("POS", "NEG", "NEU")
LABELS = [f"{a}:{p}" for a in ATTRIBUTES for p in POLARITIES]
SHORT, LONG = "english", "schinese"


def bucket(length):
    return "<10" if length < 10 else "10-29" if length < 30 else \
        "30-99" if length < 100 else "100+"


def load_language(path):
    """review_labels_42.csv 未带语言列，从抽样表里按 review_id 取回。"""
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return {row["review_id"]: row["language"] for row in csv.DictReader(handle)}


def scan(path, languages):
    rows = 0
    no_label = Counter()
    total = Counter()
    label_hits = Counter()
    attr_hits = defaultdict(Counter)
    quarter = defaultdict(lambda: {"reviews": 0, "labels": 0, "no_label": 0})
    quarter_lang = defaultdict(lambda: {"reviews": 0, "labels": 0, "no_label": 0})
    length_bucket = defaultdict(lambda: {"reviews": 0, "no_label": 0, "labels": 0})
    length_lang = defaultdict(lambda: {"reviews": 0, "no_label": 0, "labels": 0})
    games = Counter()
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            rows += 1
            lang = languages[row["review_id"]]
            length = int(row["text_length"] or 0)
            count = int(row["n_labels"])
            total[lang] += 1
            total["all"] += 1
            if count == 0:
                no_label[lang] += 1
                no_label["all"] += 1
            games[row["game"]] += 1
            for label in LABELS:
                if row[label] == "1":
                    label_hits[(lang, label)] += 1
            for attribute in ATTRIBUTES:
                present = any(row[f"{attribute}:{p}"] == "1" for p in POLARITIES)
                if present:
                    attr_hits[lang][attribute] += 1
                    attr_hits["all"][attribute] += 1
            period = row["period"]
            for target in (quarter, None):
                pass
            q = quarter[period]
            q["reviews"] += 1
            q["labels"] += count
            q["no_label"] += int(count == 0)
            ql = quarter_lang[(lang, period)]
            ql["reviews"] += 1
            ql["labels"] += count
            ql["no_label"] += int(count == 0)
            b = length_bucket[bucket(length)]
            b["reviews"] += 1
            b["labels"] += count
            b["no_label"] += int(count == 0)
            bl = length_lang[(lang, bucket(length))]
            bl["reviews"] += 1
            bl["labels"] += count
            bl["no_label"] += int(count == 0)
    return dict(rows=rows, total=total, no_label=no_label, label_hits=label_hits,
                attr_hits=attr_hits, quarter=quarter, quarter_lang=quarter_lang,
                length=length_bucket, length_lang=length_lang, games=games)


def write_attribute_table(full, valid, path):
    with path.open("w", encoding="utf-8-sig", newline="") as target:
        writer = csv.writer(target)
        writer.writerow(["attribute", "language", "reviews", "mention_rate",
                         "pos_rate", "neg_rate", "neu_rate",
                         "mention_rate_validate2k", "validate_rows"])
        for attribute in ATTRIBUTES:
            for lang in (LONG, SHORT, "all"):
                n = full["total"][lang]
                if not n:
                    continue
                pos = full["label_hits"][(lang, f"{attribute}:POS")] if lang != "all" else \
                    sum(full["label_hits"][(l, f"{attribute}:POS")] for l in (LONG, SHORT))
                neg = full["label_hits"][(lang, f"{attribute}:NEG")] if lang != "all" else \
                    sum(full["label_hits"][(l, f"{attribute}:NEG")] for l in (LONG, SHORT))
                neu = full["label_hits"][(lang, f"{attribute}:NEU")] if lang != "all" else \
                    sum(full["label_hits"][(l, f"{attribute}:NEU")] for l in (LONG, SHORT))
                mention = full["attr_hits"][lang][attribute]
                vn = valid["total"][lang]
                vm = valid["attr_hits"][lang][attribute] if vn else None
                writer.writerow([attribute, lang, n, round(mention / n, 4),
                                 round(pos / n, 4), round(neg / n, 4), round(neu / n, 4),
                                 round(vm / vn, 4) if vn and vm is not None else "",
                                 vn or ""])


def write_quarter_table(full, path):
    with path.open("w", encoding="utf-8-sig", newline="") as target:
        writer = csv.writer(target)
        writer.writerow(["period", "language", "reviews", "no_label_rate", "labels_per_review"])
        for (lang, period), block in sorted(full["quarter_lang"].items()):
            writer.writerow([period, lang, block["reviews"],
                             round(block["no_label"] / block["reviews"], 4),
                             round(block["labels"] / block["reviews"], 3)])
        for period, block in sorted(full["quarter"].items()):
            writer.writerow([period, "all", block["reviews"],
                             round(block["no_label"] / block["reviews"], 4),
                             round(block["labels"] / block["reviews"], 3)])


def write_length_table(full, path):
    with path.open("w", encoding="utf-8-sig", newline="") as target:
        writer = csv.writer(target)
        writer.writerow(["length_bucket", "language", "reviews", "no_label_rate",
                         "labels_per_review"])
        order = {"<10": 0, "10-29": 1, "30-99": 2, "100+": 3}
        for (lang, name), block in sorted(full["length_lang"].items(),
                                          key=lambda kv: (order[kv[0][1]], kv[0][0])):
            writer.writerow([name, lang, block["reviews"],
                             round(block["no_label"] / block["reviews"], 4),
                             round(block["labels"] / block["reviews"], 3)])


def main():
    full = scan(FULL, load_language(FULL_SAMPLE))
    valid = scan(VALID, load_language(VALID_SAMPLE))
    write_attribute_table(full, valid, OUT / "dist_by_attribute.csv")
    write_quarter_table(full, OUT / "dist_by_quarter.csv")
    write_length_table(full, OUT / "dist_by_length.csv")

    summary = {"rows": full["rows"],
               "no_label_rate": {k: round(v / full["total"][k], 4)
                                 for k, v in full["no_label"].items()},
               "validate_no_label_rate": {k: round(v / valid["total"][k], 4)
                                          for k, v in valid["no_label"].items()},
               "labels_per_review": {k: round(sum(full["label_hits"][(k, l)] for l in LABELS)
                                              / full["total"][k], 3)
                                     for k in (LONG, SHORT)},
               "games": len(full["games"]),
               "length": {f"{l}/{b}": {"reviews": v["reviews"],
                                       "no_label_rate": round(v["no_label"] / v["reviews"], 4),
                                       "labels_per_review": round(v["labels"] / v["reviews"], 3)}
                          for (l, b), v in full["length_lang"].items()}}
    (OUT / "distribution_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"总行数 {full['rows']:,} | 游戏 {len(full['games'])} 款")
    for lang, name in ((LONG, "英文"), (SHORT, "简中"), ("all", "合计")):
        n = full["total"][lang]
        print(f"{name}: {n:,} 条 | 无标签 {full['no_label'][lang] / n:.1%}"
              f" | 验证样本 {valid['no_label'][lang] / max(valid['total'][lang], 1):.1%}"
              f" | 每条平均标签 {summary['labels_per_review'].get(lang, '')}")
    print("\n英文提及率前 8（属性层面）:")
    for attribute, hits in full["attr_hits"][LONG].most_common(8):
        print(f"  {attribute}: {hits / full['total'][LONG]:.1%}")
    print("简中提及率前 8:")
    for attribute, hits in full["attr_hits"][SHORT].most_common(8):
        print(f"  {attribute}: {hits / full['total'][SHORT]:.1%}")
    print("\n按长度:")
    for (lang, name), v in sorted(full["length_lang"].items()):
        print(f"  {lang:9s} {name:6s} {v['reviews']:>6,} 条 | 无标签 "
              f"{v['no_label'] / v['reviews']:.1%} | 标签/条 {v['labels'] / v['reviews']:.2f}")
    print("\n逐季度（合计）:")
    for period, v in sorted(full["quarter"].items()):
        print(f"  {period} {v['reviews']:>6,} 条 | 无标签 {v['no_label'] / v['reviews']:.1%}"
              f" | 标签/条 {v['labels'] / v['reviews']:.2f}")


if __name__ == "__main__":
    main()