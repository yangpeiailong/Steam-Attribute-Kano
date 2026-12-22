"""为 10 万条分层样本构造设计权重。

抽样设计（steam_sample_label_100k_v01.py）：
  在每个 (游戏, 季度, 语言) 格内，从成熟评论里抽 min(100, N) 条保底，
  剩余额度按成熟量成比例分配。因此小格被过度抽样，样本不是语料的
  自加权样本，格内纳入概率 p_h = n_h / N_h，设计权重 w_h = 1 / p_h。

输出
  analysis/robustness_v01/weights_100k.csv   每条评论的格、N、n、w、w_trimmed
  analysis/robustness_v01/weights_summary.json
      - 权重分布分位数（分语言）
      - 加权推荐率 vs 语料真实推荐率（用 panel 的 matured_up_rate 还原）
      - 加权前后推荐率差，用于判断"是否需要加权"这件事本身
"""
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(r"D:\BaiduSyncdisk\成都理工大学重要文件夹\2026年论文\Steam_Research"
            r"\Paper_B_Attribute_Kano")
PANEL = BASE / "analysis" / "panel_v01" / "panel_cells.csv"
SAMPLE = BASE / "data" / "sample_label_100k_v01" / "sample_label_100k.csv"
OUT = BASE / "analysis" / "robustness_v01"
OUT.mkdir(parents=True, exist_ok=True)

CASE_ONLY = {4115450}
TRIM_Q = 0.99


def main():
    panel = pd.read_csv(PANEL, encoding="utf-8-sig")
    panel = panel[(~panel["appid"].isin(CASE_ONLY)) & (panel["matured"] >= 30)].copy()
    panel["cell"] = (panel["appid"].astype(str) + "|" + panel["language"] + "|"
                     + panel["quarter"])

    sample = pd.read_csv(SAMPLE, encoding="utf-8-sig",
                         dtype={"review_id": str})
    sample["cell"] = (sample["app_id"].astype(str) + "|" + sample["language"] + "|"
                      + sample["period"])

    pop = dict(zip(panel["cell"], panel["matured"]))
    up_rate = dict(zip(panel["cell"], panel["matured_up_rate"]))
    n_samp = sample["cell"].value_counts().to_dict()

    missing = [c for c in n_samp if c not in pop]
    if missing:
        raise SystemExit(f"样本里有 {len(missing)} 个格不在面板: {missing[:3]}")

    sample["n_pop"] = sample["cell"].map(pop).astype(float)
    sample["n_samp"] = sample["cell"].map(n_samp).astype(float)
    sample["w"] = sample["n_pop"] / sample["n_samp"]

    # 语料真实推荐率必须在"格"层面算：Σ N_h * rate_h / Σ N_h。
    # 若在评论行上算 Σ (n_h*N_h*rate_h)/Σ(n_h*N_h)，等于用 n_h*N_h 双加权，
    # 会把大格算两遍，结果偏到 0.95 那种假高值。
    cell_rate = panel.set_index("cell")["matured_up_rate"]

    # 权重截尾：99 分位。小格（成熟量 100~200，抽 100 条）权重约 1~2，
    # 大格权重可到几十；截尾避免个别大格主导加权估计。
    report = {"cells_in_sample": int(sample["cell"].nunique()),
              "cells_in_panel": int(len(panel)),
              "rows": int(len(sample)), "trim_q": TRIM_Q, "by_language": {}}

    for lang in ("english", "schinese"):
        mask = sample["language"] == lang
        sub = sample[mask]
        cap = float(sub["w"].quantile(TRIM_Q))
        trimmed = sub["w"].clip(upper=cap)
        sample.loc[mask, "w_trimmed"] = trimmed

        y = sub["voted_up"].astype(int).to_numpy()
        w = sub["w"].to_numpy()
        wt = trimmed.to_numpy()
        corpus_rate = float(
            (sub.drop_duplicates("cell").set_index("cell")["n_pop"]
             * cell_rate).sum()
            / sub.drop_duplicates("cell")["n_pop"].sum())
        report["by_language"][lang] = {
            "rows": int(len(sub)),
            "cells": int(sub["cell"].nunique()),
            "w_min": float(w.min()), "w_med": float(np.median(w)),
            "w_p95": float(np.quantile(w, 0.95)), "w_max": float(w.max()),
            "w_trim_cap": cap,
            "unweighted_recommend_rate": float(y.mean()),
            "weighted_recommend_rate": float((w * y).sum() / w.sum()),
            "trimmed_recommend_rate": float((wt * y).sum() / wt.sum()),
            "corpus_recommend_rate": corpus_rate,
            "biased_pp_unweighted_vs_corpus": 100 * (float(y.mean()) - corpus_rate),
            "biased_pp_weighted_vs_corpus": 100
            * (float((w * y).sum() / w.sum()) - corpus_rate),
        }

    order = ["review_id", "app_id", "game", "language", "period", "voted_up",
             "cell", "n_samp", "n_pop", "w", "w_trimmed"]
    sample[order].to_csv(OUT / "weights_100k.csv", index=False, encoding="utf-8-sig")

    (OUT / "weights_summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()