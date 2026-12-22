"""中英差异的正式检验：language × 非补偿性项的交互模型。

现在的做法（分组分别估）只能看两组系数"看起来不一样"，但不能说差异显著——
组间系数差的标准误不是两个标准误的简单相加，尤其是两组共享同一批游戏时。
这里把两组放进一个模型：

    y ~ 属性块 + 控制 + 季度FE + 游戏FE
        + mb_fail + pos_other + neg_other + mb_fail:pos_other + mb_fail:neg_other
        + zh + zh:mb_fail + zh:pos_other + zh:neg_other
        + zh:mb_fail:pos_other + zh:mb_fail:neg_other

其中 zh = 1 表示简中评论。基准组是英文，交互项就是"简中减英文"的差，
区间按游戏聚类 bootstrap（与主模型同一重采样单元）。

这样能回答三个此前只能含糊表述的问题：
  1. 简中的失效惩罚是否显著大于英文（zh:mb_fail）；
  2. 失效后负向饱和的斜率差是否同号（zh:mb_fail:neg_other）；
  3. 失效后表扬的边际价值差异是否可辨（zh:mb_fail:pos_other）。
若 1 显著为负，才能写"简中对硬性失效的惩罚更重"；否则只能写"识别力差异"。

输出
    language_interaction_terms.csv   基准项 + 交互项 + 简中隐含系数
    language_interaction_boot.csv    逐轮抽样
    language_interaction_summary.json
"""
import argparse
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


prca = load("prca", "steam_prca_v01.py")
nc = load("nc", "steam_prca_noncomp_v01.py")
ncb = load("ncb", "steam_noncomp_boot_v01.py")

BASE_TERMS = ["mb_fail", "pos_other", "neg_other",
              "mb_fail_x_pos_other", "mb_fail_x_neg_other"]
ZH_TERMS = ["zh", "zh_x_mb_fail", "zh_x_pos_other", "zh_x_neg_other",
            "zh_x_mb_fail_x_pos_other", "zh_x_mb_fail_x_neg_other"]
ALL_TERMS = BASE_TERMS + ZH_TERMS


def build_matrix(df, min_positive):
    counts = df[prca.LABELS].sum()
    attr_cols = [c for c in prca.LABELS if counts[c] >= min_positive]
    constant = [c for c in prca.CONTROLS_NUM + prca.CONTROLS_BIN
                if df[c].nunique() <= 1]
    num_cols = [c for c in prca.CONTROLS_NUM if c not in constant]
    bin_cols = [c for c in prca.CONTROLS_BIN if c not in constant]

    X = prca.design_matrix(df, attr_cols, num_cols, bin_cols, game_fe=True)
    zh = (df["language"] == "schinese").astype(float)
    mb, po, no = df["mb_fail"], df["pos_other"], df["neg_other"]
    block = pd.DataFrame({
        "mb_fail": mb, "pos_other": po, "neg_other": no,
        "mb_fail_x_pos_other": df[nc.INTERACTIONS[0]],
        "mb_fail_x_neg_other": df[nc.INTERACTIONS[1]],
        "zh": zh,
        "zh_x_mb_fail": zh * mb,
        "zh_x_pos_other": zh * po,
        "zh_x_neg_other": zh * no,
        "zh_x_mb_fail_x_pos_other": zh * df[nc.INTERACTIONS[0]],
        "zh_x_mb_fail_x_neg_other": zh * df[nc.INTERACTIONS[1]],
    }, index=df.index).astype(float)
    X = pd.concat([X, block], axis=1)
    return X.to_numpy(float), list(X.columns), df["recommend"].to_numpy(float)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--labels", type=Path, required=True)
    ap.add_argument("--sample", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--boot", type=int, default=150)
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--min-positive", type=int, default=30)
    ap.add_argument("--must-be", default="A06,A12,A14")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    must_be = [a.strip() for a in args.must_be.split(",") if a.strip()]
    nc.MUST_BE = must_be
    nc.OTHERS = [a for a in prca.ATTRS if a not in must_be and a != "A13"]
    df = ncb.build(args.labels, args.sample)
    print(f"Rows {len(df):,} | zh share {df['language'].eq('schinese').mean():.1%}",
          flush=True)

    X, names, y = build_matrix(df, args.min_positive)
    beta, se = ncb.fit(X, y, names)
    print(f"features {X.shape[1]} | mb_fail {beta['mb_fail']:.3f} | "
          f"zh:mb_fail {beta['zh_x_mb_fail']:.3f}", flush=True)

    games = df["game"].to_numpy()
    uniq, codes = np.unique(games, return_inverse=True)
    game_idx = [np.flatnonzero(codes == g) for g in range(len(uniq))]
    cols = {t: names.index(t) for t in ALL_TERMS}

    def one(picked):
        idx = np.concatenate([game_idx[g] for g in picked])
        try:
            b, _ = ncb.fit(X[idx], y[idx], names)
            return {t: float(b[cols[t]]) for t in ALL_TERMS}
        except Exception:
            return None

    from concurrent.futures import ThreadPoolExecutor
    rng = np.random.default_rng(20261221)
    draws = [rng.choice(len(uniq), size=len(uniq), replace=True)
             for _ in range(args.boot)]
    recs = []
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for rec in pool.map(one, draws):
            if rec:
                recs.append(rec)
    boot = pd.DataFrame(recs)
    prca.safe_write_csv(boot, args.out / "language_interaction_boot.csv")
    print(f"bootstrap 有效轮数 {len(boot)}", flush=True)

    rows = []
    for t in ALL_TERMS:
        s = boot[t].dropna()
        rows.append({"term": t, "coef": float(beta[t]), "se": float(se[t]),
                     "boot_lo": float(s.quantile(0.025)) if len(s) else np.nan,
                     "boot_hi": float(s.quantile(0.975)) if len(s) else np.nan,
                     "share_neg": float((s < 0).mean()) if len(s) else np.nan,
                     "share_pos": float((s > 0).mean()) if len(s) else np.nan,
                     "reps": int(len(s))})

    # 简中隐含系数 = 基准 + 交互
    pairs = {"mb_fail": "zh_x_mb_fail",
             "mb_fail_x_pos_other": "zh_x_mb_fail_x_pos_other",
             "mb_fail_x_neg_other": "zh_x_mb_fail_x_neg_other"}
    for base, inter in pairs.items():
        implied = boot[base] + boot[inter]
        rows.append({"term": f"schinese_implied_{base}",
                     "coef": float(beta[base] + beta[inter]),
                     "se": np.nan,
                     "boot_lo": float(implied.quantile(0.025)),
                     "boot_hi": float(implied.quantile(0.975)),
                     "share_neg": float((implied < 0).mean()),
                     "share_pos": float((implied > 0).mean()),
                     "reps": int(implied.notna().sum())})

    out = pd.DataFrame(rows)
    prca.safe_write_csv(out, args.out / "language_interaction_terms.csv")
    print("\n" + out.to_string(index=False, float_format=lambda v: f"{v: .3f}"))

    summary = {
        "rows": int(len(df)), "must_be": must_be,
        "boot_reps": int(len(boot)),
        "english": {t: float(beta[t]) for t in BASE_TERMS},
        "difference_zh_minus_en": {
            t: {"coef": float(beta[t]), "lo": float(boot[t].quantile(0.025)),
                "hi": float(boot[t].quantile(0.975)),
                "share_same_sign_neg": float((boot[t] < 0).mean())}
            for t in ZH_TERMS},
    }
    (args.out / "language_interaction_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()