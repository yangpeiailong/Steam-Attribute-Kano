"""把已跑过的规格汇总成论文用的稳健性表。

三类输出：
1. robustness_noncomp.csv —— 2×2 规格矩阵（是否加游戏 FE × 新旧 must-be 集合）× 三个语
   言组，RQ3 的五个关键项及区间；
2. typology_robustness.csv —— PRCA 三因素类型在两套规格下的对照，附跨规格是否一致；
3. identification_flags.csv —— 逐属性的可识别性诊断（正例数、正例推荐率），标出拟分离
   导致 reward/IA 不可估的属性。
"""
import csv
import importlib.util
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
BASE = Path(r"D:\BaiduSyncdisk\成都理工大学重要文件夹\2026年论文"
            r"\Steam_Research\Paper_B_Attribute_Kano\analysis")
OUT = BASE / "robustness_v01"
OUT.mkdir(parents=True, exist_ok=True)

SPECS = [
    {"spec": "S1", "game_fe": "否", "must_be": "旧集合 A05,A06,A07,A08,A11",
     "dir": "noncomp_100k_v01"},
    {"spec": "S2", "game_fe": "否", "must_be": "新集合 A06,A08,A12,A14",
     "dir": "noncomp_100k_v02"},
    {"spec": "S3", "game_fe": "是", "must_be": "旧集合 A05,A06,A07,A08,A11",
     "dir": "noncomp_100k_oldfe"},
    {"spec": "S4", "game_fe": "是", "must_be": "最终集合 A06,A12,A14",
     "dir": "noncomp_100k_main"},
]
TERMS = ["mb_fail", "pos_other", "neg_other",
         "mb_fail_x_pos_other", "mb_fail_x_neg_other"]
TERM_CN = {
    "mb_fail": "必须项失效",
    "pos_other": "其他属性正面提及",
    "neg_other": "其他属性负面提及",
    "mb_fail_x_pos_other": "失效 × 其他属性正面",
    "mb_fail_x_neg_other": "失效 × 其他属性负面",
}


def load_terms(spec):
    path = BASE / spec["dir"] / "noncomp_terms_100k.csv"
    if not path.exists():
        return None
    df = pd.read_csv(path)
    return df


def build_noncomp():
    frames = []
    for spec in SPECS:
        df = load_terms(spec)
        if df is None:
            print(f"缺 {spec['spec']}：{spec['dir']}")
            continue
        df = df[df["term"].isin(TERMS)].copy()
        df["规格"] = spec["spec"]
        df["游戏固定效应"] = spec["game_fe"]
        df["must_be 集合"] = spec["must_be"]
        frames.append(df)
    out = pd.concat(frames, ignore_index=True)
    out["term_cn"] = out["term"].map(TERM_CN)
    out = out[["规格", "游戏固定效应", "must_be 集合", "group", "term", "term_cn",
               "coef", "se", "boot_lo", "boot_hi", "share_negative",
               "mb_fail_share", "rows", "n_replicates"]]
    out = out.rename(columns={"group": "语言组"})
    out.to_csv(OUT / "robustness_noncomp.csv", index=False, encoding="utf-8-sig")
    return out


def build_typology():
    no_fe = pd.read_csv(BASE / "prca_100k_v01" / "prca_coefficients_all.csv")
    fe = pd.read_csv(BASE / "prca_100k_gamefe_v01" / "prca_coefficients_all.csv")
    a = no_fe[no_fe["group"] == "all"][["attribute", "penalty", "reward", "ia",
                                        "ia_lo", "ia_hi", "type_primary", "stability"]]
    b = fe[fe["group"] == "all"][["attribute", "penalty", "reward", "ia",
                                  "ia_lo", "ia_hi", "type_primary", "stability"]]
    merged = a.merge(b, on="attribute", suffixes=("_无FE", "_有FE"))
    merged["跨规格一致"] = [
        "一致" if (x == y and x not in ("insufficient_support",)) else
        ("不可识别" if "insufficient_support" in (x, y) else "翻转")
        for x, y in zip(merged["type_primary_无FE"], merged["type_primary_有FE"])
    ]
    merged["最低稳定性"] = merged[["stability_无FE", "stability_有FE"]].min(axis=1)
    merged = merged.sort_values("最低稳定性", ascending=False)
    merged.to_csv(OUT / "typology_robustness.csv", index=False, encoding="utf-8-sig")
    return merged


def build_identification():
    """正例太少或正例几乎全为推荐的属性，reward 在统计上不可分离。"""
    spec = importlib.util.spec_from_file_location("prca", HERE / "steam_prca_v01.py")
    prca = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prca)
    data = Path(r"D:\BaiduSyncdisk\成都理工大学重要文件夹\2026年论文"
                r"\Steam_Research\Paper_B_Attribute_Kano\data")
    df = prca.build_design(data / "labels_100k_v01" / "review_labels_42.csv",
                           data / "sample_label_100k_v01" / "sample_label_100k_meta.csv")
    lang = pd.read_csv(data / "sample_label_100k_v01" / "sample_label_100k_meta.csv",
                       dtype={"review_id": str})[["review_id", "language"]]
    df = df.merge(lang, on="review_id", how="left")

    rows = []
    for attr in prca.ATTRS:
        for group, sub in (("all", df), ("english", df[df.language == "english"]),
                           ("schinese", df[df.language == "schinese"])):
            pos = sub[sub[f"{attr}:POS"] == 1]
            neg = sub[sub[f"{attr}:NEG"] == 1]
            n_pos, n_neg = len(pos), len(neg)
            pos_rate = pos["recommend"].mean() if n_pos else float("nan")
            neg_rate = neg["recommend"].mean() if n_neg else float("nan")
            non_rec_pos = int((pos["recommend"] == 0).sum()) if n_pos else 0
            if n_pos < 30:
                flag = "正例不足，reward 不可估"
            elif non_rec_pos < 10 or (n_pos and pos_rate >= 0.985):
                flag = "正例拟分离，reward 不稳"
            else:
                flag = "可估"
            rows.append({"attribute": attr, "group": group,
                         "n_pos": n_pos, "pos_recommend_rate": round(pos_rate, 4) if n_pos else "",
                         "n_pos_nonrecommend": non_rec_pos,
                         "n_neg": n_neg,
                         "neg_recommend_rate": round(neg_rate, 4) if n_neg else "",
                         "identifiability": flag})
    out = pd.DataFrame(rows)
    out.to_csv(OUT / "identification_flags.csv", index=False, encoding="utf-8-sig")
    return out


def main():
    nc = build_noncomp()
    print(f"\nRQ3 稳健性矩阵：{len(nc)} 行")
    piv = nc.pivot_table(index=["语言组"], columns=["规格", "term"],
                         values="coef", aggfunc="first")
    print(piv.round(2).to_string())

    typ = build_typology()
    print("\n类型学跨规格对照：")
    print(typ[["attribute", "type_primary_无FE", "type_primary_有FE",
               "最低稳定性", "跨规格一致"]].to_string(index=False))

    ident = build_identification()
    print("\n可识别性诊断（合计组）：")
    print(ident[ident["group"] == "all"].to_string(index=False))


if __name__ == "__main__":
    main()