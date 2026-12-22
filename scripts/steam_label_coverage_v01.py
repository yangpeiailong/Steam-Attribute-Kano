"""10 万标注的可用性检查：逐属性样本量 + 格级覆盖。

关注两件事：
1. 每个属性各极性有多少条证据（PRCA 的因变量是"该属性出现且极性为负"，样本太薄会撑不住 Firth）
2. 按"属性提及数 ≥100"判定，550 个格还剩多少可用
"""
import csv
from collections import Counter, defaultdict
from pathlib import Path

BASE = Path(r"D:\BaiduSyncdisk\成都理工大学重要文件夹\2026年论文"
            r"\Steam_Research\Paper_B_Attribute_Kano")
FULL = BASE / "data" / "labels_100k_v01" / "review_labels_42.csv"
SAMPLE = BASE / "data" / "sample_label_100k_v01" / "sample_label_100k.csv"
OUT = BASE / "analysis" / "labels_100k_v01"
ATTRIBUTES = [f"A{i:02d}" for i in range(1, 15)]
POLARITIES = ("POS", "NEG", "NEU")


def main():
    language = {}
    with SAMPLE.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            language[row["review_id"]] = row["language"]

    polarity = defaultdict(Counter)          # (attribute, lang) -> polarity counts
    cell_attr = defaultdict(Counter)         # (game, lang, period) -> attribute mentions
    cell_reviews = Counter()
    with FULL.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            lang = language[row["review_id"]]
            cell = (row["game"], lang, row["period"])
            cell_reviews[cell] += 1
            mentioned = set()
            for attribute in ATTRIBUTES:
                codes = [p for p in POLARITIES if row[f"{attribute}:{p}"] == "1"]
                for p in codes:
                    polarity[(attribute, lang)][p] += 1
                if codes:
                    mentioned.add(attribute)
            for attribute in mentioned:
                cell_attr[cell][attribute] += 1

    with (OUT / "attribute_evidence.csv").open("w", encoding="utf-8-sig", newline="") as target:
        writer = csv.writer(target)
        writer.writerow(["attribute", "language", "pos", "neg", "neu", "total",
                         "neg_share_of_mentions"])
        for attribute in ATTRIBUTES:
            for lang in ("english", "schinese"):
                c = polarity[(attribute, lang)]
                total = c["POS"] + c["NEG"] + c["NEU"]
                writer.writerow([attribute, lang, c["POS"], c["NEG"], c["NEU"], total,
                                 round(c["NEG"] / total, 3) if total else ""])

    print("逐属性证据量（英 / 简中）:")
    print(f"{'属性':<5}{'英POS':>7}{'英NEG':>7}{'中POS':>7}{'中NEG':>7}{'英合计':>8}{'中合计':>8}")
    for attribute in ATTRIBUTES:
        en, zh = polarity[(attribute, "english")], polarity[(attribute, "schinese")]
        print(f"{attribute:<5}{en['POS']:>7}{en['NEG']:>7}{zh['POS']:>7}{zh['NEG']:>7}"
              f"{sum(en.values()):>8}{sum(zh.values()):>8}")

    # 格级可用性：每个属性的提及数达到阈值的格数
    print("\n按“属性提及数 ≥ N”判定的可用格数（总格数 %d）:" % len(cell_reviews))
    for threshold in (50, 100, 150, 200):
        usable = defaultdict(int)
        for cell, counts in cell_attr.items():
            for attribute, n in counts.items():
                if n >= threshold:
                    usable[attribute] += 1
        line = " ".join(f"{a}={usable[a]}" for a in ATTRIBUTES)
        print(f"  ≥{threshold}: {line}")
    usable_any = sum(1 for cell, counts in cell_attr.items()
                     if any(n >= 100 for n in counts.values()))
    print(f"\n至少一个属性 ≥100 提及的格: {usable_any} / {len(cell_reviews)}")
    print(f"至少一个属性 ≥50  提及的格: "
          f"{sum(1 for c, cnt in cell_attr.items() if any(n >= 50 for n in cnt.values()))}"
          f" / {len(cell_reviews)}")
    thin = [c for c, n in cell_reviews.items() if n < 100]
    print(f"样本本身不足 100 条的格: {len(thin)}")


if __name__ == "__main__":
    main()