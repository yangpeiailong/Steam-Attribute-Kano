"""人工标注与模型标注的一致性核对。

用户填的表没有 review_id 列，按 (game, period, text_length, 正文前 80 字) 对齐回
2,000 条验证样本的模型标签。逐标签算 Cohen's kappa(42 个二元列)，另算"是否提及
某属性"的 kappa(14 列)，分语言汇总，看清中文侧是否明显更差。
"""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

BASE = Path(r"D:\BaiduSyncdisk\成都理工大学重要文件夹\2026年论文\Steam_Research"
            r"\Paper_B_Attribute_Kano\data")
HUMAN = Path(r"C:\Users\administered\Documents\deepseek-harness\default-workspace"
             r"\blind_check_audit\blind_check_300_v01_labeled.csv")
SAMPLE = BASE / "sample_validate_v01" / "sample_validate.csv"
MODEL = (Path(sys.argv[1]) if len(sys.argv) > 1
         else BASE / "labels_validate_v01" / "review_labels_42.csv")
OUT = BASE.parent / "analysis" / "label_validate_v01" / MODEL.parent.name
OUT.mkdir(parents=True, exist_ok=True)

ATTRIBUTES = [f"A{i:02d}" for i in range(1, 15)]
POLARITIES = ("POS", "NEG", "NEU")
LABEL_COLUMNS = [f"{a}:{p}" for a in ATTRIBUTES for p in POLARITIES]


def key(game, period, length, text):
    return (game, period, int(length), (text or "")[:80].replace("\r", ""))


def kappa(pairs):
    """Cohen's kappa for (human, model) binary pairs."""
    n = len(pairs)
    if not n:
        return None, 0, 0
    both = sum(1 for h, m in pairs if h and m)
    only_h = sum(1 for h, m in pairs if h and not m)
    only_m = sum(1 for h, m in pairs if m and not h)
    neither = n - both - only_h - only_m
    po = (both + neither) / n
    ph = (both + only_h) / n
    pm = (both + only_m) / n
    pe = ph * pm + (1 - ph) * (1 - pm)
    if pe == 1:
        return 1.0, both, only_m
    return (po - pe) / (1 - pe), both, only_m


def main():
    sample = {}
    with SAMPLE.open(encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            sample[key(row["game"], row["period"], row["text_length"],
                       row["review_text"])] = row["review_id"]

    model = {}
    with MODEL.open(encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            model[row["review_id"]] = {c for c in LABEL_COLUMNS if row[c] == "1"}

    merged, unmatched = [], []
    with HUMAN.open(encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            review_id = sample.get(key(row["game"], row["period"],
                                       row["text_length"], row["review_text"]))
            if review_id is None:
                unmatched.append(row["序号"])
                continue
            human = set()
            for attribute in ATTRIBUTES:
                raw = (row.get(attribute) or "").strip().upper()
                if not raw:
                    continue
                # 一条评论对同一属性既夸又骂时用户写成 "POS;NEG"，按规则 3 两个都算
                parts = [p.strip() for p in raw.replace("／", "/")
                         .replace("/", ";").replace("、", ";").replace(" ", "")
                         .split(";") if p.strip()]
                for part in parts:
                    if part in POLARITIES:
                        human.add(f"{attribute}:{part}")
                    else:
                        print(f"!! 第{row['序号']}行 {attribute} 取值异常: {raw!r}")
            merged.append({"language": row["language"], "id": review_id,
                           "human": human, "model": model.get(review_id, set()),
                           "length": int(row["text_length"])})

    print(f"对上 {len(merged)} 条，未匹配 {len(unmatched)} 条 {unmatched[:10]}")

    report = {"matched": len(merged), "unmatched": len(unmatched)}
    for language in ("english", "schinese"):
        subset = [r for r in merged if r["language"] == language]
        if not subset:
            continue
        per_label, kappas = {}, []
        for label in LABEL_COLUMNS:
            pairs = [(label in r["human"], label in r["model"]) for r in subset]
            value, both, only_model = kappa(pairs)
            per_label[label] = {"kappa": None if value is None else round(value, 3),
                                "both": both, "only_model": only_model}
            if value is not None and both + only_model >= 3:
                kappas.append(value)
        per_attr = {}
        for attribute in ATTRIBUTES:
            pairs = [(any(l.startswith(attribute + ":") for l in r["human"]),
                      any(l.startswith(attribute + ":") for l in r["model"]))
                     for r in subset]
            value, both, only_model = kappa(pairs)
            per_attr[attribute] = {"kappa": None if value is None else round(value, 3),
                                   "both": both, "only_model": only_model}
        # 极性一致率：两边都标了同一属性时，极性是否一致
        agree = total = 0
        for row in subset:
            human_attr = {l.split(":")[0]: l.split(":")[1] for l in row["human"]}
            model_attr = {l.split(":")[0]: l.split(":")[1] for l in row["model"]}
            for attribute in set(human_attr) & set(model_attr):
                total += 1
                agree += int(human_attr[attribute] == model_attr[attribute])
        report[language] = {
            "reviews": len(subset),
            "human_any_rate": round(sum(1 for r in subset if r["human"]) / len(subset), 3),
            "model_any_rate": round(sum(1 for r in subset if r["model"]) / len(subset), 3),
            "mean_label_kappa": round(sum(kappas) / len(kappas), 3) if kappas else None,
            "labels_compared": len(kappas),
            "polarity_agreement": round(agree / total, 3) if total else None,
            "polarity_pairs": total,
            "per_attribute": per_attr,
            "per_label": per_label,
        }

    (OUT / "kappa_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = ["属性,英文kappa,英文双方命中,英文仅模型命中,简中kappa,简中双方命中,简中仅模型命中"]
    en, zh = report.get("english", {}), report.get("schinese", {})
    for attribute in ATTRIBUTES:
        a = en.get("per_attribute", {}).get(attribute, {})
        b = zh.get("per_attribute", {}).get(attribute, {})
        lines.append(f"{attribute},{a.get('kappa', '')},{a.get('both', '')},"
                     f"{a.get('only_model', '')},{b.get('kappa', '')},"
                     f"{b.get('both', '')},{b.get('only_model', '')}")
    (OUT / "kappa_by_attribute.csv").write_text("\n".join(lines), encoding="utf-8-sig")

    for language in ("english", "schinese"):
        block = report.get(language, {})
        print(f"\n{language}: {block.get('reviews')} 条 | 人工提及率 "
              f"{block.get('human_any_rate')} vs 模型 {block.get('model_any_rate')} | "
              f"平均 kappa {block.get('mean_label_kappa')} "
              f"({block.get('labels_compared')} 个标签) | 极性一致率 "
              f"{block.get('polarity_agreement')} ({block.get('polarity_pairs')} 对)")
        for attribute in ATTRIBUTES:
            row = block.get("per_attribute", {}).get(attribute, {})
            if row:
                print(f"   {attribute} kappa={row['kappa']} 双方命中={row['both']} "
                      f"仅模型={row['only_model']}")


if __name__ == "__main__":
    main()