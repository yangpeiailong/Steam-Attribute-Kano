"""统一的类型学判定：把"拟分离"从个案处理改成一条规则。

问题
----
10 万条样本的推荐率是 91.8%，好评型属性天然缺反例：A13 正例 15 条里 0 条
非推荐，A07 341 条里 3 条，A11 344 条里 9 条，A14 236 条里 9 条。这些属性的
reward（表扬的边际收益）在 Firth 下会给出 2~7 的大系数但区间宽到没有意义，
再拿 reward 去算 IA、去判 attractive / performance，等于在噪声上做分类。
之前是"看到区间宽就人工标注不可识别"，口径不统一，也不可复现。

规则（两级，先验阈值，与结果无关）
--------------------------------
第一级 可识别性：正例数 >= 100 且正例中非推荐数 >= 30 才认 reward 可估。
    理由：非推荐是 reward 的反例，30 条是让 95% 区间收敛到一个可用宽度所
    需的最小反例量；低于此数，正例侧几乎是完全分离的。
第二级 分类（按类型对信息的要求分档，而不是一刀切）：
    三个类型对估计精度的要求并不一样：
      must_be    主张"批评的代价高于表扬的收益" —— 主要吃惩罚侧（n_neg 大，
                 估计稳），奖励侧只需要不高于惩罚侧；
      attractive 主张"表扬的收益高于批评的代价" —— 必须有可靠的 reward，
                 否则 5.6 那种由完全分离撑起来的系数会把属性误判成 attraction；
      performance 主张"两侧相当" —— 同样要求两侧都可估。
    因此：
      reward 可估      → 沿用 bootstrap 符号一致率规则（>= 0.80）
      reward 不可估    → 只有当 share_pen_gt_rew >= 0.80 时才判
                         must_be(penalty_only)，且不报 reward 数值；
                         share_rew_gt_pen 再高也不判 attractive（reward 不可信）
      A13 这类正例 < 100 的 → insufficient_support，直接剔出类型学

输出
    analysis/robustness_v01/typology_final.csv
        每属性 x 每规格的判定，附依据（identified / penalty_only / none）
    analysis/robustness_v01/typology_final_crossspec.csv
        合并两个规格后的最终判定与不稳定标记
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(r"D:\BaiduSyncdisk\成都理工大学重要文件夹\2026年论文\Steam_Research"
            r"\Paper_B_Attribute_Kano")
OUT = BASE / "analysis" / "robustness_v01"

SRC = {
    "noFE": BASE / "analysis" / "prca_100k_v01" / "prca_coefficients_all_groups.csv",
    "gameFE": BASE / "analysis" / "prca_100k_gamefe_v01" / "prca_coefficients_all.csv",
}
FLAGS = OUT / "identification_flags.csv"

MIN_POS = 100
MIN_COUNTER = 30
LEAN_CUT = 0.80


def classify(row, flags):
    f = flags.get(row["attribute"], {})
    n_pos = f.get("n_pos", 0)
    n_cnt = f.get("n_pos_nonrecommend", 0)
    identified = (n_pos >= MIN_POS) and (n_cnt >= MIN_COUNTER)

    out = {"n_pos": n_pos, "n_pos_nonrecommend": n_cnt,
           "reward_identified": identified, "reward_reported": np.nan}

    if identified:
        out["reward_reported"] = row["reward"]
        ps, rs = row["share_pen_gt_rew"], row["share_rew_gt_pen"]
        if pd.notna(ps) and ps >= LEAN_CUT:
            label, basis = "must_be", "identified"
        elif pd.notna(rs) and rs >= LEAN_CUT:
            label, basis = "attractive", "identified"
        else:
            label, basis = "performance", "identified"
    else:
        ps = row["share_pen_gt_rew"]
        if n_pos < MIN_POS:
            label, basis = "insufficient_support", "none"
        elif pd.notna(ps) and ps >= LEAN_CUT:
            label, basis = "must_be(penalty_only)", "penalty_only"
        else:
            label, basis = "indeterminate", "none"
    out["type_final"] = label
    out["basis"] = basis
    return out


def main():
    flags_df = pd.read_csv(FLAGS)
    flags_all = {r["attribute"]: r for _, r in
                 flags_df[flags_df["group"] == "all"].iterrows()}

    frames = []
    for spec, path in SRC.items():
        coefs = pd.read_csv(path)
        coefs = coefs[coefs["group"] == "all"].copy()
        recs = []
        for _, row in coefs.iterrows():
            rec = {"spec": spec, "attribute": row["attribute"],
                   "penalty": row["penalty"], "reward": row["reward"],
                   "ia": row["ia"], "penalty_lo": row["penalty_lo"],
                   "penalty_hi": row["penalty_hi"], "reward_lo": row["reward_lo"],
                   "reward_hi": row["reward_hi"],
                   "share_pen_gt_rew": row["share_pen_gt_rew"],
                   "share_rew_gt_pen": row["share_rew_gt_pen"],
                   "type_old": row["type_primary"],
                   "stability_old": row["stability"]}
            rec.update(classify(row, flags_all))
            recs.append(rec)
        frames.append(pd.DataFrame(recs))

    out = pd.concat(frames, ignore_index=True)
    cols = ["spec", "attribute", "penalty", "reward", "ia", "penalty_lo",
            "penalty_hi", "reward_lo", "reward_hi", "n_pos", "n_pos_nonrecommend",
            "reward_identified", "share_pen_gt_rew", "share_rew_gt_pen",
            "type_old", "stability_old", "type_final", "basis"]
    out = out[cols].sort_values(["attribute", "spec"])
    out.to_csv(OUT / "typology_final.csv", index=False, encoding="utf-8-sig")

    pivot = out.pivot(index="attribute", columns="spec", values="type_final")
    pivot["basis"] = out.groupby("attribute")["basis"].first()
    pivot["reward_identified"] = out.groupby("attribute")["reward_identified"].first()
    pivot["n_pos"] = out.groupby("attribute")["n_pos"].first()
    pivot["n_pos_nonrecommend"] = out.groupby("attribute")["n_pos_nonrecommend"].first()
    pivot["penalty_noFE"] = out[out.spec == "noFE"].set_index("attribute")["penalty"]
    pivot["reward_noFE"] = out[out.spec == "noFE"].set_index("attribute")["reward"]

    def agree(a, b):
        if a == b:
            return "一致"
        if "indeterminate" in (a, b):
            return "一侧不可判"
        return "翻转"

    pivot["crossspec"] = [agree(a, b) for a, b in zip(pivot["noFE"], pivot["gameFE"])]
    pivot = pivot.reset_index()
    pivot.to_csv(OUT / "typology_final_crossspec.csv", index=False,
                 encoding="utf-8-sig")

    print(pivot.to_string(index=False, float_format=lambda v: f"{v: .3f}"))
    summary = {
        "rule": {"min_pos": MIN_POS, "min_counterexamples": MIN_COUNTER,
                 "lean_cut": LEAN_CUT,
                 "identified": "share_pen_gt_rew 或 share_rew_gt_pen >= 0.80",
                 "reward_unidentified_must_be": "share_pen_gt_rew >= 0.80 -> must_be(penalty_only)",
                 "reward_unidentified_other": "attractive / performance 一律不判，标 indeterminate",
                 "reward_reported_only_if": "n_pos >= 100 且 n_pos_nonrecommend >= 30"},
        "counts": pivot["crossspec"].value_counts().to_dict(),
        "indeterminate": pivot.loc[pivot["noFE"].str.startswith("indeterminate"),
                                   "attribute"].tolist(),
        "insufficient_support": pivot.loc[
            pivot["noFE"] == "insufficient_support", "attribute"].tolist(),
    }
    (OUT / "typology_final_rule.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n" + json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
