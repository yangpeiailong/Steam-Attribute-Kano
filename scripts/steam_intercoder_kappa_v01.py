"""两位标注人对同一批 100 条的一致性（人际信度）。

输入两份填好的表（A/B），按"序号"对齐；逐标签算 Cohen's kappa，另算
"是否提及某属性"的 kappa 与极性一致率，并按长度分档看分歧集中在哪。
"""
import csv
import json
from pathlib import Path

DIR = Path(r"D:\BaiduSyncdisk\成都理工大学重要文件夹\2026年论文\Steam_Research"
           r"\Paper_B_Attribute_Kano\analysis\label_validate_v01")
FILES = {"A": DIR / "reliability_100_labeled_A.csv",
         "B": DIR / "reliability_100_labeled_B.csv"}
OUT = DIR / "intercoder_report.json"

ATTRIBUTES = [f"A{i:02d}" for i in range(1, 15)]
POLARITIES = ("POS", "NEG", "NEU")
LABELS = [f"{a}:{p}" for a in ATTRIBUTES for p in POLARITIES]


def parse(raw):
    raw = (raw or "").strip().upper()
    if not raw:
        return set()
    parts = [p.strip() for p in raw.replace("／", "/").replace("/", ";")
             .replace("、", ";").replace(" ", "").split(";") if p.strip()]
    return {p for p in parts if p in POLARITIES}


def load(path):
    rows = {}
    with path.open(encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            labels = set()
            for attribute in ATTRIBUTES:
                for polarity in parse(row.get(attribute)):
                    labels.add(f"{attribute}:{polarity}")
            rows[row["序号"]] = {"language": row["language"],
                                 "length": int(row["text_length"] or 0),
                                 "labels": labels,
                                 "game": row["game"], "period": row["period"]}
    return rows


def kappa(pairs):
    n = len(pairs)
    both = sum(1 for a, b in pairs if a and b)
    only_a = sum(1 for a, b in pairs if a and not b)
    only_b = sum(1 for a, b in pairs if b and not a)
    neither = n - both - only_a - only_b
    po = (both + neither) / n
    pa, pb = (both + only_a) / n, (both + only_b) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return (1.0 if pe == 1 else (po - pe) / (1 - pe)), both, only_a, only_b


def bucket(length):
    return "<10" if length < 10 else "10-29" if length < 30 else \
        "30-99" if length < 100 else "100+"


def main():
    a, b = load(FILES["A"]), load(FILES["B"])
    shared = sorted(set(a) & set(b), key=int)
    print(f"A {len(a)} 条, B {len(b)} 条, 共同 {len(shared)} 条")

    report = {"rows": len(shared), "per_label": {}, "per_attribute": {}}
    kappas = []
    sums = {"both": 0, "only_a": 0, "only_b": 0}
    for label in LABELS:
        pairs = [(label in a[i]["labels"], label in b[i]["labels"]) for i in shared]
        value, both, only_a, only_b = kappa(pairs)
        report["per_label"][label] = {"kappa": round(value, 3), "both": both,
                                      "only_A": only_a, "only_B": only_b}
        sums["both"] += both
        sums["only_a"] += only_a
        sums["only_b"] += only_b
        if both + only_a + only_b >= 3:
            kappas.append(value)

    for attribute in ATTRIBUTES:
        pairs = [(any(l.startswith(attribute + ":") for l in a[i]["labels"]),
                  any(l.startswith(attribute + ":") for l in b[i]["labels"]))
                 for i in shared]
        value, both, only_a, only_b = kappa(pairs)
        report["per_attribute"][attribute] = {"kappa": round(value, 3), "both": both,
                                              "only_A": only_a, "only_B": only_b}

    agree = total = 0
    for i in shared:
        pa = {l.split(":")[0]: l.split(":")[1] for l in a[i]["labels"]}
        pb = {l.split(":")[0]: l.split(":")[1] for l in b[i]["labels"]}
        for attribute in set(pa) & set(pb):
            total += 1
            agree += int(pa[attribute] == pb[attribute])

    by_length = {}
    for name in ("<10", "10-29", "30-99", "100+"):
        ids = [i for i in shared if bucket(a[i]["length"]) == name]
        if not ids:
            continue
        any_pairs = [(bool(a[i]["labels"]), bool(b[i]["labels"])) for i in ids]
        value, both, only_a, only_b = kappa(any_pairs)
        by_length[name] = {"rows": len(ids), "any_label_kappa": round(value, 3),
                           "both": both, "only_A": only_a, "only_B": only_b}

    for language, code in (("english", "en"), ("schinese", "zh")):
        ids = [i for i in shared if a[i]["language"] == language]
        pairs = [(l in a[i]["labels"], l in b[i]["labels"]) for i in ids for l in LABELS]
        value, both, only_a, only_b = kappa(pairs)
        report[code] = {"rows": len(ids), "binary_kappa": round(value, 3),
                        "both": both, "only_A": only_a, "only_B": only_b}

    report["summary"] = {
        "mean_label_kappa": round(sum(kappas) / len(kappas), 3) if kappas else None,
        "labels_scored": len(kappas),
        "overall_recall_vs_A": round(sums["both"] / max(sums["both"] + sums["only_a"], 1), 3),
        "overall_recall_vs_B": round(sums["both"] / max(sums["both"] + sums["only_b"], 1), 3),
        "polarity_agreement": round(agree / total, 3) if total else None,
        "polarity_pairs": total,
        "by_length": by_length,
    }
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    s = report["summary"]
    print(f"\n逐标签平均 kappa: {s['mean_label_kappa']} ({s['labels_scored']} 个标签)")
    print(f"B 相对 A 的查全: {s['overall_recall_vs_A']} | A 相对 B: {s['overall_recall_vs_B']}")
    print(f"极性一致率: {s['polarity_agreement']} ({s['polarity_pairs']} 对)")
    print(f"英文二元 kappa: {report['en']['binary_kappa']} | 简中: {report['zh']['binary_kappa']}")
    print("按长度(是否有任一标签):")
    for name, block in by_length.items():
        print(f"  {name}: {block['rows']} 条, kappa={block['any_label_kappa']}, "
              f"双方都标={block['both']}, 仅A={block['only_A']}, 仅B={block['only_B']}")
    print("\n分歧最大的属性:")
    worst = sorted(report["per_attribute"].items(), key=lambda kv: kv[1]["kappa"])[:5]
    for attribute, block in worst:
        print(f"  {attribute}: kappa={block['kappa']} 双方={block['both']} "
              f"仅A={block['only_A']} 仅B={block['only_B']}")


if __name__ == "__main__":
    main()