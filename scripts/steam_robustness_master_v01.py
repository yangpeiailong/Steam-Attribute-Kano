"""把所有稳健性结果并成一张附录总表。

数据来源（全部已跑完，不再重估）
    noncomp_100k_{v01,v02,oldfe,main}   2x2 规格（无/有游戏FE x 旧/新 must-be 集合）
    weighted_100k_v01                   设计权重加权版（四规格）
    len10_100k_v01                      长度 >= 10 字符子样本（S4）
    rq4_100k_v01                        逐季度（14）与分品类（4）
    lang_interaction_100k_v01           中英交互模型

输出
    robustness_master.csv        长表：一行一个指标，便于复核与重算
    robustness_master_wide.csv   宽表：一行一个分析块，便于直接进附录
    robustness_notes.md          口径说明（面板格、长度阈值、拟分离、语言表述红线）
"""
import json
from pathlib import Path

import pandas as pd

BASE = Path(r"D:\BaiduSyncdisk\成都理工大学重要文件夹\2026年论文\Steam_Research"
            r"\Paper_B_Attribute_Kano\analysis")
OUT = BASE / "robustness_v01"

SPEC_LABEL = {
    "S1": "无FE/旧集合{A05,A06,A07,A08,A11}",
    "S2": "无FE/新集合{A06,A08,A12,A14}",
    "S3": "有FE/旧集合{A05,A06,A07,A08,A11}",
    "S4": "有FE/最终集合{A06,A12,A14}（主规格）",
}
TERMS = ["mb_fail", "mb_fail_x_pos_other", "mb_fail_x_neg_other",
         "pos_other", "neg_other"]


def long_rows(block, subset, group, rows_n, src, coefs):
    recs = []
    for term, (coef, lo, hi) in coefs.items():
        recs.append({"block": block, "subset": subset, "language_group": group,
                     "term": term, "coef": coef, "lo": lo, "hi": hi,
                     "rows": rows_n, "source": src})
    return recs


def main():
    recs = []

    # 1. 2x2 规格（未加权）
    for spec, d in (("S1", "noncomp_100k_v01"), ("S2", "noncomp_100k_v02"),
                    ("S3", "noncomp_100k_oldfe"), ("S4", "noncomp_100k_main")):
        t = pd.read_csv(BASE / d / "noncomp_terms_100k.csv")
        for grp, g in t.groupby("group"):
            idx = g.set_index("term")
            coefs = {term: (idx.loc[term, "coef"], idx.loc[term, "boot_lo"],
                            idx.loc[term, "boot_hi"])
                     for term in TERMS if term in idx.index}
            recs += long_rows(f"规格 {spec}", SPEC_LABEL[spec], grp,
                              int(g["rows"].iloc[0]), d, coefs)

    # 2. 加权重估
    w = pd.read_csv(BASE / "weighted_100k_v01" / "weighted_noncomp_terms.csv")
    for _, r in w.iterrows():
        coefs = {term: (r.get(f"{term}_coef"),
                        r.get(f"{term}_lo", float("nan")),
                        r.get(f"{term}_hi", float("nan")))
                 for term in TERMS}
        recs += long_rows(f"加权 {r['spec']}", f"{SPEC_LABEL[r['spec']]}｜设计权重",
                          r["group"], int(r["rows"]), "weighted_100k_v01", coefs)

    # 3. 长度稳健性
    t = pd.read_csv(BASE / "len10_100k_v01" / "noncomp_terms_100k.csv")
    for grp, g in t.groupby("group"):
        idx = g.set_index("term")
        coefs = {term: (idx.loc[term, "coef"], idx.loc[term, "boot_lo"],
                        idx.loc[term, "boot_hi"])
                 for term in TERMS if term in idx.index}
        recs += long_rows("长度≥10字符", f"{SPEC_LABEL['S4']}｜text_length>=10",
                          grp, int(g["rows"].iloc[0]), "len10_100k_v01", coefs)

    # 4. 季度与品类
    for path, dim, label in (("rq4_quarter_stability.csv", "period", "季度"),
                             ("rq4_genre_stability.csv", "genre", "品类")):
        t = pd.read_csv(BASE / "rq4_100k_v01" / path)
        for _, r in t.iterrows():
            coefs = {term: (r.get(term), r.get(f"{term}_lo"), r.get(f"{term}_hi"))
                     for term in TERMS}
            recs += long_rows(f"RQ4 {label}", f"S4｜{r[dim]}", "all",
                              int(r["rows"]), f"rq4_100k_v01/{path}", coefs)

    # 5. 中英交互
    t = pd.read_csv(BASE / "lang_interaction_100k_v01" / "language_interaction_terms.csv")
    for _, r in t.iterrows():
        recs += long_rows("中英交互检验", "S4｜单模型 zh×项", "all", 100000,
                          "lang_interaction_100k_v01",
                          {r["term"]: (r["coef"], r["boot_lo"], r["boot_hi"])})

    long = pd.DataFrame(recs)
    long.to_csv(OUT / "robustness_master.csv", index=False, encoding="utf-8-sig")

    # 宽表：一个 (block, subset, group) 一行
    wide = long.pivot_table(
        index=["block", "subset", "language_group", "rows", "source"],
        columns="term", values=["coef", "lo", "hi"], aggfunc="first")
    wide.columns = [f"{term}_{stat}" for stat, term in wide.columns]
    order = []
    for term in TERMS:
        order += [f"{term}_coef", f"{term}_lo", f"{term}_hi"]
    wide = wide[[c for c in order if c in wide.columns]].reset_index()
    wide.to_csv(OUT / "robustness_master_wide.csv", index=False,
                encoding="utf-8-sig")

    print(f"长表 {len(long)} 行，宽表 {len(wide)} 行")
    print(wide.groupby("block").size().to_string())

    notes = """# 稳健性附录口径说明（v01）

生成时间：2026-12-21。全部数字由 `steam_robustness_master_v01.py` 从已跑完的结果目录汇总，
不改动任何原始估计。脚本目录：`D:\\BaiduSyncdisk\\pythonwork\\paper2026\\Steam_Attribute_Kano_Code\\`。

## 1. 分析单元与面板格口径（已定）

- 分析单元是**单条评论**，不是 game-quarter 格。B 篇不承担面板任务，A 篇已经做过 panel fsQCA。
- 面板 550 个可用格（成熟评论 >= 30）**保留为抽样框**，但**不做格级估计**。
  理由：按"属性提及 >= 100"收紧后只剩 2 个格可用，格级分析在数据上不成立；
  与其报一个只剩 2 格的可用性子集，不如明确声明"结论全部在评论级池化模型上成立"。
- 因此正文不出现 cell-level consistency/coverage 一类指标，也不与 A 篇的 40 个 game-quarter 对照。

## 2. 抽样与权重

- 10 万条为分层样本：每格保底 100 条 + 按成熟量成比例。
- 设计权重 w = N_h / n_h，在分析组内归一化到均值 1；99 分位截尾（实际未触发，最大权重即 99 分位）。
- 简中样本推荐率 90.78% vs 语料 91.85%（低 1.07pp），加权后 91.58%（差 -0.27pp）；
  英文 92.81% vs 92.70%，加权后 92.43%（差 -0.27pp）。两组加权后残差同向同量。
- 结论：加权不改变任何核心结论，mb_fail 点估计整体收窄约 0.25，正文以未加权为主规格、
  加权为稳健性（表 B1）。

## 3. 长度阈值

- 主模型不加长度门槛（保留全部 10 万条，含无标签评论作为"无属性提及"）。
- 稳健性用 text_length >= 10，保留 64,883 条（英文 40,544 / 简中 24,339）。
- **注意：字符数在中英之间不可比**（30 汉字约等于 60~90 个英文词），
  统一门槛会系统性多留中文长评。因此该门槛只作为稳健性，不作为主模型筛选条件；
  若审稿人要求，需分语言设不同门槛（建议英文 >= 20 字符、简中 >= 10 字符）。

## 4. 拟分离与类型学判定（已定）

规则见 `steam_typology_rule_v01.py`，两级：

1. **可识别性**：正例 >= 100 且正例中非推荐 >= 30 才报 reward 点估计与区间。
2. **分类**：reward 可估时沿用 bootstrap 符号一致率（>= 0.80）；
   reward 不可估时，只有 share(penalty > reward) >= 0.80 才判 `must_be(penalty_only)`，
   `attractive` 与 `performance` 一律不判（它们都要求 reward 可信），否则判 indeterminate。

结果（`typology_final_crossspec.csv`）：
must_be = A01、A12；must_be(penalty_only) = A06、A14；attractive = A02、A03、A04；
performance = A05、A09；翻转 = A08；不可判 = A07、A10、A11；支撑不足 = A13。

**必须遵守的连带约束**：主规格 must-be 集合 {A06, A12, A14} 中 A14 属"仅惩罚侧可判"，
正文不得报告 A14 的 reward 数值；A06 同理（非推荐仅 28 条）。

## 5. 语言结论的表述红线

由 `lang_interaction_100k_v01` 的交互模型（单模型，英文为基准）：

| 项 | 系数 | 区间 | 可否写 |
|---|---|---|---|
| zh × mb_fail | -0.20 | [-0.82, +0.08] | **不可写"简中惩罚更重"** |
| zh × pos_other | +0.46 | [0.02, 0.83] | 可写"中文正面属性边际价值更高" |
| zh × neg_other | +0.17 | [-0.21, +0.44] | 不可写 |

- 英文组 mb_fail 在多数规格下跨零 → 只能写"英文侧对硬性失效的识别力不足"，
  不能写"英文用户更宽容"。
- 跨文化差异的落点放在**奖励侧**与提及率结构，不放在惩罚大小上。

## 6. 未做/不建议做

- 格级 PRCA：550 格中"至少一个属性 >= 100 提及"只有 2 格，不可行。
- 跨期滞后：4 季度滞后后只剩 30 个观测，太薄。
- 分格封顶 1000 条：已废弃，全量采集。
"""
    (OUT / "robustness_notes.md").write_text(notes, encoding="utf-8")
    print("已写 robustness_notes.md")


if __name__ == "__main__":
    main()