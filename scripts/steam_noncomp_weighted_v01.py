"""加权版 RQ3 / PRCA：检验"分格等额抽样"的权重是否改变结论。

为什么需要
----------
10 万条样本是分层抽样（每格保底 100 条 + 按成熟量成比例），格内纳入概率
p_h = n_h / N_h 差异很大（简中格权重 1.3~51，英文格 7.7~86）。因此样本的
边际分布不是语料的自加权样本：简中样本推荐率 90.78%，语料真实 91.85%
（低 1.07pp）；加权后 91.58%（差 -0.27pp）。英文几乎无偏（+0.11pp → -0.27pp）。
条件效应（logit 系数）在抽样设计下通常仍近似无偏，但审稿人会问，所以这里
把设计权重加进去重估一遍。

估计量
------
Firth 惩罚似然的加权版本（权重按 case weight 处理）：
    l*(b) = Σ_i w_i [y_i η_i - log(1+e^η_i)] + 0.5 log|X'W_f X|
    score_j = Σ_i w_i [y_i - p_i + h_i (0.5 - p_i)] x_ij
    h_i = w_i p_i(1-p_i) x_i' (X'W_f X)^{-1} x_i
权重在每个分析组内归一化到均值 1，使惩罚项的量级与未加权版本可比。

输出（--out 目录）
    weighted_noncomp_terms.csv     四规格 × 三语言组的 mb_fail / 交互项
    weighted_noncomp_boot_<group>.csv   S4 的 bootstrap 抽样
    weighted_prca_coefficients.csv 加权 PRCA 点估计（惩罚/奖励/IA）
    weighted_summary.json
"""
import argparse
import importlib.util
import json
import time
from concurrent.futures import ThreadPoolExecutor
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

TERMS = nc.INTERACTIONS + ["mb_fail", "pos_other", "neg_other"]

SPECS = [
    # (标签, must-be 集合, 是否游戏固定效应)
    ("S1", ["A05", "A06", "A07", "A08", "A11"], False),
    ("S2", ["A06", "A08", "A12", "A14"], False),
    ("S3", ["A05", "A06", "A07", "A08", "A11"], True),
    ("S4", ["A06", "A12", "A14"], True),
]


def fit_firth_weighted(X, y, w, max_iter=200, tol=1e-8):
    """加权 Firth 惩罚 logit。w=None 时退化到未加权版本。"""
    from scipy.optimize import minimize

    columns = X.columns if isinstance(X, pd.DataFrame) else None
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    w = np.ones(len(y)) if w is None else np.asarray(w, dtype=float)
    XT = X.T
    Xw = X * w[:, None]

    def pieces(b):
        eta = X @ b
        pr = 1.0 / (1.0 + np.exp(-eta))
        v = np.clip(pr * (1.0 - pr), 1e-12, None)
        info = XT @ (X * (w * v)[:, None])
        info_inv = np.linalg.pinv(info)
        h = (w * v) * np.einsum("ij,jk,ik->i", X, info_inv, X)
        ll = float(np.sum(w * (y * eta - np.logaddexp(0.0, eta))))
        sign, logdet = np.linalg.slogdet(info)
        return pr, info, info_inv, h, ll + (0.5 * logdet if sign > 0 else -1e12)

    beta = np.zeros(X.shape[1])
    pr, info, info_inv, h, prev = pieces(beta)
    converged = False
    for _ in range(max_iter):
        score = Xw.T @ (y - pr + h * (0.5 - pr))
        step = info_inv @ score
        scale, accepted = 1.0, False
        for _ in range(40):
            cand = beta + scale * step
            c_pr, c_info, c_info_inv, c_h, value = pieces(cand)
            if np.isfinite(value) and value >= prev - 1e-9:
                accepted = True
                break
            scale /= 2.0
        if not accepted:
            break
        beta, pr, info, info_inv, h = cand, c_pr, c_info, c_info_inv, c_h
        gain = value - prev
        prev = value
        if np.max(np.abs(scale * step)) < 1e-7 or abs(gain) < tol:
            converged = True
            break

    if not converged:
        def objective(b):
            return -pieces(b)[4]

        def gradient(b):
            c_pr, _, _, c_h, _ = pieces(b)
            return -(Xw.T @ (y - c_pr + c_h * (0.5 - c_pr)))

        res = minimize(objective, beta, jac=gradient, method="L-BFGS-B",
                       options={"maxiter": 3000, "maxfun": 30000, "ftol": 1e-12})
        beta = res.x
        pr, info, info_inv, h, prev = pieces(beta)

    se = np.sqrt(np.clip(np.diag(info_inv), 0, None))
    return pd.Series(beta, index=columns), pd.Series(se, index=columns)


def add_weights(df, weights_path):
    wdf = pd.read_csv(weights_path, dtype={"review_id": str})
    df = df.merge(wdf[["review_id", "w", "w_trimmed", "n_pop", "n_samp"]],
                  on="review_id", how="left", validate="one_to_one")
    if df["w"].isna().any():
        raise SystemExit(f"权重缺失 {int(df['w'].isna().sum())} 条")
    return df


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--labels", type=Path, required=True)
    ap.add_argument("--sample", type=Path, required=True)
    ap.add_argument("--weights", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--boot", type=int, default=150)
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--min-positive", type=int, default=30)
    ap.add_argument("--groups", default="all,english,schinese")
    ap.add_argument("--weight-column", default="w",
                    help="w = 原始设计权重，w_trimmed = 99 分位截尾权重")
    ap.add_argument("--skip-prca", action="store_true")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    base = nc.add_interaction_block(prca.build_design(args.labels, args.sample))
    lang = pd.read_csv(args.sample, dtype={"review_id": str})[["review_id", "language"]]
    base = base.merge(lang, on="review_id", how="left", validate="one_to_one")
    base = add_weights(base, args.weights)
    print(f"Rows {len(base):,} | games {base['game'].nunique()} | "
          f"weight mean {base[args.weight_column].mean():.2f}", flush=True)

    groups = [g.strip() for g in args.groups.split(",") if g.strip()]

    def matrices(df, game_fe):
        counts = df[prca.LABELS].sum()
        attr_cols = [c for c in prca.LABELS if counts[c] >= args.min_positive]
        constant = [c for c in prca.CONTROLS_NUM + prca.CONTROLS_BIN
                    if df[c].nunique() <= 1]
        num_cols = [c for c in prca.CONTROLS_NUM if c not in constant]
        bin_cols = [c for c in prca.CONTROLS_BIN if c not in constant]
        X = prca.design_matrix(df, attr_cols, num_cols, bin_cols, game_fe=game_fe)
        extra = df[["mb_fail", "pos_other", "neg_other"] + nc.INTERACTIONS].astype(float)
        X = pd.concat([X, extra], axis=1)
        return X.to_numpy(float), list(X.columns)

    def bootstrap(X, y, w, names, game_idx, n_games, reps, seed, jobs):
        rng = np.random.default_rng(seed)
        draws = [rng.choice(n_games, size=n_games, replace=True) for _ in range(reps)]
        cols = {t: names.index(t) for t in TERMS}

        def one(picked):
            idx = np.concatenate([game_idx[g] for g in picked])
            try:
                beta, _ = fit_firth_weighted(X[idx], y[idx], w[idx])
                return {t: float(beta[cols[t]]) for t in TERMS}
            except Exception:
                return None

        out, started = [], time.time()
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            for i, rec in enumerate(pool.map(one, draws), 1):
                if rec:
                    out.append(rec)
                if i % 25 == 0:
                    print(f"  boot {i}/{reps} | {i/(time.time()-started):.2f}/s",
                          flush=True)
        return pd.DataFrame(out)

    rows, summaries = [], {}
    for tag in groups:
        subset = base if tag == "all" else base[base["language"] == tag]
        if subset.empty:
            continue
        w = subset[args.weight_column].to_numpy(float)
        w = w / w.mean()
        y = subset["recommend"].to_numpy(float)
        games = subset["game"].to_numpy()
        uniq, codes = np.unique(games, return_inverse=True)
        game_idx = [np.flatnonzero(codes == g) for g in range(len(uniq))]

        for spec, mb, game_fe in SPECS:
            saved = (nc.MUST_BE, nc.OTHERS)
            nc.MUST_BE = mb
            nc.OTHERS = [a for a in prca.ATTRS if a not in mb and a != "A13"]
            # add_interaction_block 已在 base 上做过：交互块只依赖 mb_fail /
            # pos_other / neg_other，因此换 must-be 集合必须重算这三列。
            df = nc.add_interaction_block(
                subset.drop(columns=["mb_fail", "pos_other", "neg_other"]
                            + nc.INTERACTIONS))
            nc.MUST_BE, nc.OTHERS = saved

            X, names = matrices(df, game_fe)
            beta, se = fit_firth_weighted(X, y, w)
            # matrices() 交出的是 numpy，估出来的 beta 是 RangeIndex，
            # 必须贴回列名才能按项名取系数。
            beta.index = names
            se.index = names
            row = {"group": tag, "spec": spec, "game_fe": game_fe,
                   "must_be": "+".join(mb), "rows": int(len(df)),
                   "features": int(X.shape[1])}
            for t in TERMS:
                row[f"{t}_coef"] = float(beta[t])
                row[f"{t}_se"] = float(se[t])
            rows.append(row)
            print(f"[{tag}/{spec}] mb_fail {beta['mb_fail']:.3f} | "
                  f"x_pos {beta[nc.INTERACTIONS[0]]:.3f} | "
                  f"x_neg {beta[nc.INTERACTIONS[1]]:.3f}", flush=True)

            if spec == "S4":
                boot = bootstrap(X, y, w, names, game_idx, len(uniq), args.boot,
                                 seed=20261221 + len(tag), jobs=args.jobs)
                if len(boot):
                    prca.safe_write_csv(
                        boot, args.out / f"weighted_noncomp_boot_{tag}.csv")
                    for t in TERMS:
                        s = boot[t].dropna()
                        rows[-1][f"{t}_lo"] = float(s.quantile(0.025))
                        rows[-1][f"{t}_hi"] = float(s.quantile(0.975))

        summaries[tag] = {
            "rows": int(len(subset)),
            "weight_sum": float(w.sum()),
            "weighted_recommend_rate": float((w * y).sum() / w.sum()),
            "unweighted_recommend_rate": float(y.mean()),
        }

    terms = pd.DataFrame(rows)
    prca.safe_write_csv(terms, args.out / "weighted_noncomp_terms.csv")
    print("\n" + terms.to_string(index=False, float_format=lambda v: f"{v: .3f}"))

    if not args.skip_prca:
        prows = []
        for tag in groups:
            subset = base if tag == "all" else base[base["language"] == tag]
            if subset.empty:
                continue
            w = subset[args.weight_column].to_numpy(float)
            w = w / w.mean()
            y = subset["recommend"].to_numpy(float)
            counts = subset[prca.LABELS].sum()
            attr_cols = [c for c in prca.LABELS if counts[c] >= args.min_positive]
            constant = [c for c in prca.CONTROLS_NUM + prca.CONTROLS_BIN
                        if subset[c].nunique() <= 1]
            num_cols = [c for c in prca.CONTROLS_NUM if c not in constant]
            bin_cols = [c for c in prca.CONTROLS_BIN if c not in constant]
            for game_fe, fe_tag in ((False, "noFE"), (True, "gameFE")):
                X = prca.design_matrix(subset, attr_cols, num_cols, bin_cols,
                                       game_fe=game_fe)
                beta, bse = fit_firth_weighted(X, y, w)
                rec = prca.prca_from_params(beta, attr_cols)
                rec["se_pos"] = [bse.get(f"{a}:POS", np.nan) for a in prca.ATTRS]
                rec["se_neg"] = [bse.get(f"{a}:NEG", np.nan) for a in prca.ATTRS]
                rec["group"] = tag
                rec["fe"] = fe_tag
                prows.append(rec)
                print(f"[prca {tag}/{fe_tag}] done", flush=True)
        coefs = pd.concat(prows, ignore_index=True)
        prca.safe_write_csv(coefs, args.out / "weighted_prca_coefficients.csv")

    (args.out / "weighted_summary.json").write_text(
        json.dumps(summaries, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n" + json.dumps(summaries, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()