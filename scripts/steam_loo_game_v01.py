# -*- coding: utf-8 -*-
"""留一法：逐个去掉一款游戏重估主规格，回答"结论是不是某一款游戏撑起来的"。

为什么这样做
------------
主规格 S4 = game FE + must-be 集合 {A06, A12, A14}，池化 100k 条。审稿人会问：
这个 must-be 失效系数是不是由某一款（评论量特别大的）游戏驱动的？这一检查
连做 21 次，每次去掉一款游戏及其全部评论，其余设计（含游戏固定效应）不动。

判读标准不是"每一次都恰好等于全样本"，而是：
(1) 点估计是否始终同号、且离零足够远；
(2) 与批评斜率的交互是否始终大于 1（失败后批评变钝）；
(3) 与赞美斜率的交互是否始终很小（全样本本来就不可识别）。

实现要点
--------
nc.MUST_BE 是模块级常量，导入时即被求值，因此覆盖后必须同步重算 nc.OTHERS，
否则 pos_other / neg_other 会按旧集合归集、系数对不上。仓库里
steam_noncomp_boot_v01.py 的 build() 就是这个顺序，这里照做。

注意
----
--sample 必须用带元数据的那一份（sample_label_100k_meta.csv）：Firth 设计矩阵
需要 language 与若干控制列，纯索引文件不够用。

用法
----
    python steam_loo_game_v01.py \
        --labels data/labels_100k_v01/review_labels_42.csv \
        --sample data/sample_label_100k_v01/sample_label_100k_meta.csv \
        --out results/analysis/loo_game_v01

输出
    loo_game_terms.csv   每个"被去掉的游戏"一行：系数、标准误、剩余行数
    loo_summary.json     全样本基准、极值、中位数、符号计数
"""
import argparse
import importlib.util
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent

TERMS = ["mb_fail", "mb_fail_x_pos_other", "mb_fail_x_neg_other",
         "pos_other", "neg_other"]


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


prca = load("prca", "steam_prca_v01.py")
nc = load("nc", "steam_prca_noncomp_v01.py")


def set_must_be(must_be):
    nc.MUST_BE = list(must_be)
    # OTHERS 在导入时按旧集合求值，覆盖 MUST_BE 后必须重算
    nc.OTHERS = [a for a in prca.ATTRS if a not in nc.MUST_BE and a != "A13"]


def prepare(labels, sample):
    df = nc.add_interaction_block(prca.build_design(labels, sample))
    lang = pd.read_csv(sample, dtype={"review_id": str})[["review_id", "language"]]
    return df.merge(lang, on="review_id", how="left", validate="one_to_one")


def design(df, attr_cols, num_cols, bin_cols):
    X = prca.design_matrix(df, attr_cols, num_cols, bin_cols, game_fe=True)
    extra = df[["mb_fail", "pos_other", "neg_other"] + nc.INTERACTIONS].astype(float)
    return pd.concat([X, extra], axis=1)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--labels", type=Path, required=True)
    ap.add_argument("--sample", type=Path, required=True,
                    help="带元数据的样本文件（sample_label_100k_meta.csv）")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--must-be", default="A06,A12,A14")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    set_must_be([a.strip() for a in args.must_be.split(",") if a.strip()])
    t0 = time.time()

    df = prepare(args.labels, args.sample)
    print(f"rows {len(df):,} games {df['game'].nunique()} "
          f"mb_fail {df['mb_fail'].mean():.4f}", flush=True)

    counts = df[prca.LABELS].sum()
    attr_cols = [c for c in prca.LABELS if counts[c] >= 30]
    constant = [c for c in prca.CONTROLS_NUM + prca.CONTROLS_BIN
                if df[c].nunique() <= 1]
    num_cols = [c for c in prca.CONTROLS_NUM if c not in constant]
    bin_cols = [c for c in prca.CONTROLS_BIN if c not in constant]

    X = design(df, attr_cols, num_cols, bin_cols)
    print(f"features {X.shape[1]}", flush=True)

    beta, se = prca.fit_firth(X, df["recommend"].astype(float))
    print("full sample mb_fail %.4f  x_pos %.4f  x_neg %.4f  [%.0fs]"
          % (beta["mb_fail"], beta["mb_fail_x_pos_other"],
             beta["mb_fail_x_neg_other"], time.time() - t0), flush=True)

    rows = []
    games = sorted(df["game"].unique())
    for k, g in enumerate(games, 1):
        sub = df[df["game"] != g]
        Xs = design(sub, attr_cols, num_cols, bin_cols)
        try:
            b, s = prca.fit_firth(Xs, sub["recommend"].astype(float))
            rec = {"dropped_game": g, "rows": len(sub)}
            rec.update({t: float(b.get(t, np.nan)) for t in TERMS})
            rec.update({f"se_{t}": float(s.get(t, np.nan)) for t in TERMS})
        except Exception as exc:                     # 单次拟和失败不应中断整轮
            rec = {"dropped_game": g, "rows": len(sub), "error": repr(exc)}
        rows.append(rec)
        print(f"[{k}/{len(games)}] drop {g} "
              f"mb_fail {rec.get('mb_fail', np.nan):.4f}  "
              f"[{time.time() - t0:.0f}s]", flush=True)

    out = pd.DataFrame(rows)
    prca.safe_write_csv(out, args.out / "loo_game_terms.csv")

    summary = {
        "spec": "S4 game FE + must-be {A06,A12,A14}",
        "full_sample": {t: float(beta[t]) for t in TERMS},
        "n_games": len(games),
        "mb_fail_min": float(out["mb_fail"].min()),
        "mb_fail_max": float(out["mb_fail"].max()),
        "mb_fail_median": float(out["mb_fail"].median()),
        "x_pos_min": float(out["mb_fail_x_pos_other"].min()),
        "x_pos_max": float(out["mb_fail_x_pos_other"].max()),
        "x_neg_min": float(out["mb_fail_x_neg_other"].min()),
        "x_neg_max": float(out["mb_fail_x_neg_other"].max()),
        "n_mb_fail_negative": int((out["mb_fail"] < 0).sum()),
        "n_x_pos_above_zero": int((out["mb_fail_x_pos_other"] > 0).sum()),
        "n_x_neg_below_one": int((out["mb_fail_x_neg_other"] < 1).sum()),
    }
    (args.out / "loo_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8")
    print("\n" + json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()