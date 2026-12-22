"""验证 42 标签码本迁移到中文短评的效果。

对照口径: 英文 30k 主样本里 70.4% 的评论没有任何属性标签(仅在用标签子集内可估
计)；这里看中文是否明显更差，并按文本长度分档看漏标是否来自"短评无信息"。
"""
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

BASE = Path(r"D:\BaiduSyncdisk\成都理工大学重要文件夹\2026年论文\Steam_Research"
            r"\Paper_B_Attribute_Kano\data")
SAMPLE = BASE / "sample_validate_v01" / "sample_validate.csv"
LABELS = BASE / "labels_validate_v01" / "review_labels_42.csv"
OUT = BASE.parent / "analysis" / "label_validate_v01"
OUT.mkdir(parents=True, exist_ok=True)

LANGUAGE_NAME = {"english": "英文", "schinese": "简中"}
ATTRIBUTES = [f"A{i:02d}" for i in range(1, 15)]
LABEL_COLUMNS = [f"{a}:{p}" for a in ATTRIBUTES for p in ("POS", "NEG", "NEU")]


def load():
    texts = {}
    with SAMPLE.open(encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            texts[row["review_id"]] = row
    merged = []
    with LABELS.open(encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            meta = texts.get(row["review_id"], {})
            present = [c for c in LABEL_COLUMNS if row[c] == "1"]
            merged.append({"language": meta.get("language", ""),
                           "length": int(meta.get("text_length") or 0),
                           "labels": present,
                           "n": len(present)})
    return merged


def bucket(length):
    if length < 10:
        return "<10字符"
    if length < 30:
        return "10-29"
    if length < 100:
        return "30-99"
    return "100+"


def main():
    rows = load()
    report = {}
    for language in ("english", "schinese"):
        subset = [r for r in rows if r["language"] == language]
        if not subset:
            continue
        empty = sum(1 for r in subset if r["n"] == 0)
        mentions = Counter()
        for row in subset:
            for label in row["labels"]:
                mentions[label] += 1
        by_length = defaultdict(lambda: [0, 0])
        for row in subset:
            key = bucket(row["length"])
            by_length[key][0] += 1
            by_length[key][1] += row["n"] > 0
        report[language] = {
            "reviews": len(subset),
            "empty_rate": round(empty / len(subset), 4),
            "mean_labels": round(sum(r["n"] for r in subset) / len(subset), 3),
            "any_pos": round(sum(1 for r in subset
                                 if any(l.endswith(":POS") for l in r["labels"]))
                             / len(subset), 4),
            "any_neg": round(sum(1 for r in subset
                                 if any(l.endswith(":NEG") for l in r["labels"]))
                             / len(subset), 4),
            "attribute_mention_rate": {
                a: round(sum(mentions[f"{a}:{p}"] for p in ("POS", "NEG", "NEU"))
                         / len(subset), 3) for a in ATTRIBUTES},
            "by_length": {k: {"n": v[0], "informative_rate": round(v[1] / v[0], 3)}
                          for k, v in sorted(by_length.items())},
        }

    (OUT / "validate_summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = ["指标,英文,简中"]
    en, zh = report.get("english", {}), report.get("schinese", {})
    for key, name in (("reviews", "样本条数"), ("empty_rate", "无属性标签占比"),
                      ("mean_labels", "人均标签数"), ("any_pos", "含正面提及占比"),
                      ("any_neg", "含负面提及占比")):
        lines.append(f"{name},{en.get(key, '')},{zh.get(key, '')}")
    (OUT / "validate_summary.csv").write_text("\n".join(lines), encoding="utf-8-sig")

    print(json.dumps({k: {kk: vv for kk, vv in v.items()
                          if kk != "attribute_mention_rate"} for k, v in report.items()},
                     ensure_ascii=False, indent=2))
    print("\n属性提及率对比(英文 vs 简中):")
    for attribute in ATTRIBUTES:
        lines_en = en.get("attribute_mention_rate", {}).get(attribute, 0)
        lines_zh = zh.get("attribute_mention_rate", {}).get(attribute, 0)
        print(f"  {attribute}: {lines_en:.2f} vs {lines_zh:.2f}")


if __name__ == "__main__":
    main()