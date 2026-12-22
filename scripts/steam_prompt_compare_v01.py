"""三版提示词在 298 条人工核对样本上的对比：kappa、查全、查准、提及率。

版本:
  base  原版 42 标签提示词(A 篇沿用的那版)
  fs1   加了 few-shot，但第一条示例把"总体好评"教成了 A01
  fs2   few-shot 修正版：总体好评/差评 -> 空，A01 必须点名玩法
"""
import csv
import json
from pathlib import Path

BASE = Path(r"D:\BaiduSyncdisk\成都理工大学重要文件夹\2026年论文\Steam_Research"
            r"\Paper_B_Attribute_Kano")
DATA = BASE / "data"
HUMAN = Path(r"C:\Users\administered\Documents\deepseek-harness\default-workspace"
             r"\blind_check_audit\blind_check_300_v01_labeled.csv")
OUT = BASE / "analysis" / "label_validate_v01" / "prompt_comparison.csv"

VERSIONS = {
    "base": DATA / "labels_validate_v01" / "review_labels_42.csv",
    "fs1": DATA / "labels_validate_fs_v01" / "review_labels_42.csv",
    "fs2": DATA / "labels_validate_fs2_v01" / "review_labels_42.csv",
}
ATTRIBUTES = [f"A{i:02d}" for i in range(1, 15)]
POLARITIES = ("POS", "NEG", "NEU")
LABELS = [f"{a}:{p}" for a in ATTRIBUTES for p in POLARITIES]
SAMPLE = DATA / "sample_validate_v01" / "sample_validate.csv"


def key(game, period, length, text):
    return (game, period, int(length), (text or "")[:80].replace("\r", ""))


def kappa(pairs):
    n = len(pairs)
    both = sum(1 for h, m in pairs if h and m)
    only_h = sum(1 for h, m in pairs if h and not m)
    only_m = sum(1 for h, m in pairs if m and not h)
    neither = n - both - only_h - only_m
    po = (both + neither) / n
    ph, pm = (both + only_h) / n, (both + only_m) / n
    pe = ph * pm + (1 - ph) * (1 - pm)
    return (1.0 if pe == 1 else (po - pe) / (1 - pe)), both, only_h, only_m


def main():
    index = {}
    with SAMPLE.open(encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            index[key(row["game"], row["period"], row["text_length"],
                      row["review_text"])] = row["review_id"]

    human = {}
    with HUMAN.open(encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            review_id = index.get(key(row["game"], row["period"],
                                      row["text_length"], row["review_text"]))
            if review_id is None:
                continue
            labels = set()
            for attribute in ATTRIBUTES:
                raw = (row.get(attribute) or "").strip().upper()
                if not raw:
                    continue
                parts = [p.strip() for p in raw.replace("/", ";")
                         .replace("、", ";").replace(" ", "").split(";") if p.strip()]
                labels |= {f"{attribute}:{p}" for p in parts if p in POLARITIES}
            human[review_id] = {"language": row["language"], "labels": labels}

    rows = []
    for name, path in VERSIONS.items():
        model = {}
        with path.open(encoding="utf-8-sig") as handle:
            for row in csv.DictReader(handle):
                model[row["review_id"]] = {c for c in LABELS if row[c] == "1"}
        for language in ("english", "schinese"):
            ids = [i for i, v in human.items() if v["language"] == language]
            sums = {"both": 0, "only_h": 0, "only_m": 0}
            kappas = []
            for label in LABELS:
                pairs = [(label in human[i]["labels"], label in model.get(i, set()))
                         for i in ids]
                value, both, only_h, only_m = kappa(pairs)
                sums["both"] += both
                sums["only_h"] += only_h
                sums["only_m"] += only_m
                if both + only_h + only_m >= 3:
                    kappas.append(value)
            recall = sums["both"] / max(sums["both"] + sums["only_h"], 1)
            precision = sums["both"] / max(sums["both"] + sums["only_m"], 1)
            rows.append({
                "version": name, "language": language, "reviews": len(ids),
                "human_any": round(sum(1 for i in ids if human[i]["labels"]) / len(ids), 3),
                "model_any": round(sum(1 for i in ids if model.get(i)) / len(ids), 3),
                "mean_kappa": round(sum(kappas) / len(kappas), 3) if kappas else None,
                "labels_scored": len(kappas),
                "recall": round(recall, 3), "precision": round(precision, 3),
            })

    with OUT.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for row in rows:
        print(row)
    print(f"\n{OUT}")


if __name__ == "__main__":
    main()