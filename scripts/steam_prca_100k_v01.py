"""RQ1：10 万条上的 PRCA 重估与三因素类型化（含中英分组）。

沿用 steam_prca_v01.py 的估计量与分类规则（Firth 惩罚似然 + 按游戏聚类 bootstrap，
以惩罚-奖励符号一致率 ≥ 0.80 判 must_be / attractive / performance），只把
bootstrap 改成"设计矩阵只建一次 + 多线程行重采样"以适配 10 万行。

用法：
    python steam_prca_100k_v01.py --labels ... --sample ... --out DIR \
        --boot 120 --jobs 10 --groups all,english,schinese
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


def matrices(df, min_positive, game_fe=False):
    counts = df[prca.LABELS].sum()
    attr_cols = [c for c in prca.LABELS if counts[c] >= min_positive]
    dropped = {c: int(counts[c]) for c in prca.LABELS if counts[c] < min_positive}
    constant = [c for c in prca.CONTROLS_NUM + prca.CONTROLS_BIN if df[c].nunique() <= 1]
    num_cols = [c for c in prca.CONTROLS_NUM if c not in constant]
    bin_cols = [c for c in prca.CONTROLS_BIN if c not in constant]
    X = prca.design_matrix(df, attr_cols, num_cols, bin_cols, game_fe=game_fe)
    return X.to_numpy(float), df["recommend"].to_numpy(float), list(X.columns), dropped


def derive(beta, names):
    """把 42 个哑变量的系数换成 penalty / reward / IA。"""
    idx = {n: i for i, n in enumerate(names)}
    rows = []
    for attr in prca.ATTRS:
        b_pos = beta[idx[f"{attr}:POS"]] if f"{attr}:POS" in idx else np.nan
        b_neg = beta[idx[f"{attr}:NEG"]] if f"{attr}:NEG" in idx else np.nan
        penalty = -b_neg if np.isfinite(b_neg) else np.nan
        reward = b_pos if np.isfinite(b_pos) else np.nan
        denom = abs(b_neg) + abs(b_pos) if (
            np.isfinite(b_pos) and np.isfinite(b_neg)) else np.nan
        ia = (abs(b_neg) - abs(b_pos)) / denom if denom and denom > 0 else np.nan
        rows.append({"attribute": attr, "b_pos": b_pos, "b_neg": b_neg,
                     "penalty": penalty, "reward": reward, "ia": ia})
    return pd.DataFrame(rows)


def bootstrap(X, y, names, game_idx, n_games, reps, seed, jobs, tag):
    rng = np.random.default_rng(seed)
    draws = [rng.choice(n_games, size=n_games, replace=True) for _ in range(reps)]

    def one(picked):
        idx = np.concatenate([game_idx[g] for g in picked])
        try:
            beta, _ = prca.fit_firth(X[idx], y[idx])
            rec = derive(np.asarray(beta), names)
            return rec
        except Exception:
            return None

    out, started = [], time.time()
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for i, rec in enumerate(pool.map(one, draws), 1):
            if rec is not None:
                rec["boot"] = i
                out.append(rec)
            if i % 25 == 0:
                print(f"  [{tag}] bootstrap {i}/{reps} | "
                      f"{i / (time.time() - started):.2f}/s", flush=True)
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--labels", type=Path, required=True)
    parser.add_argument("--sample", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--boot", type=int, default=120)
    parser.add_argument("--jobs", type=int, default=10)
    parser.add_argument("--min-positive", type=int, default=30)
    parser.add_argument("--seed", type=int, default=20261221)
    parser.add_argument("--groups", default="all,english,schinese")
    parser.add_argument("--game-fe", action="store_true",
                        help="加入游戏固定效应，吸收跨游戏基线差异。")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    df = prca.build_design(args.labels, args.sample)
    lang = pd.read_csv(args.sample, dtype={"review_id": str})[["review_id", "language"]]
    df = df.merge(lang, on="review_id", how="left", validate="one_to_one")

    all_terms, summaries = [], {}
    for tag in [t.strip() for t in args.groups.split(",") if t.strip()]:
        subset = df if tag == "all" else df[df["language"] == tag]
        if subset.empty:
            continue
        X, y, names, dropped = matrices(subset, args.min_positive, args.game_fe)
        beta, se = prca.fit_firth(X, y)
        base = derive(np.asarray(beta), names)
        se_map = dict(zip(names, np.asarray(se)))
        base["se_pos"] = [se_map.get(f"{a}:POS", np.nan) for a in prca.ATTRS]
        base["se_neg"] = [se_map.get(f"{a}:NEG", np.nan) for a in prca.ATTRS]
        print(f"[{tag}] rows {len(subset):,} | features {X.shape[1]} | "
              f"dropped {len(dropped)} | game_fe={args.game_fe} | recommend {y.mean():.3f}", flush=True)

        games = subset["game"].to_numpy()
        uniq, codes = np.unique(games, return_inverse=True)
        game_idx = [np.flatnonzero(codes == g) for g in range(len(uniq))]
        boot_df = bootstrap(X, y, names, game_idx, len(uniq), args.boot,
                            args.seed + len(tag), args.jobs, tag)
        if len(boot_df):
            prca.safe_write_csv(boot_df, args.out / f"prca_bootstrap_{tag}.csv")
            ci = boot_df.groupby("attribute").agg(
                penalty_lo=("penalty", lambda s: s.quantile(0.025)),
                penalty_hi=("penalty", lambda s: s.quantile(0.975)),
                reward_lo=("reward", lambda s: s.quantile(0.025)),
                reward_hi=("reward", lambda s: s.quantile(0.975)),
                ia_lo=("ia", lambda s: s.quantile(0.025)),
                ia_hi=("ia", lambda s: s.quantile(0.975)),
                share_pen_gt_rew=("ia", lambda s: float((s > 0).mean())),
                share_rew_gt_pen=("ia", lambda s: float((s < 0).mean())),
            ).reset_index()
            base = base.merge(ci, on="attribute", how="left")
        else:
            for col in ("penalty_lo", "penalty_hi", "reward_lo", "reward_hi",
                        "ia_lo", "ia_hi", "share_pen_gt_rew", "share_rew_gt_pen"):
                base[col] = np.nan

        lean_cut = 0.80

        def lean(ps, rs, penalty, reward):
            if not (np.isfinite(penalty) or np.isfinite(reward)):
                return "insufficient_support"
            if np.isfinite(ps) and ps >= lean_cut:
                return "must_be"
            if np.isfinite(rs) and rs >= lean_cut:
                return "attractive"
            if not (np.isfinite(penalty) and np.isfinite(reward)):
                return "insufficient_support"
            return "performance"

        base["type_primary"] = [lean(ps, rs, p, r) for ps, rs, p, r in zip(
            base["share_pen_gt_rew"], base["share_rew_gt_pen"],
            base["penalty"], base["reward"])]
        base["stability"] = [max(ps if np.isfinite(ps) else 0,
                                 rs if np.isfinite(rs) else 0)
                             for ps, rs in zip(base["share_pen_gt_rew"],
                                               base["share_rew_gt_pen"])]
        base["group"] = tag
        prca.safe_write_csv(base, args.out / f"prca_coefficients_{tag}.csv")
        prca.safe_write_csv(base[["attribute", "type_primary", "stability",
                                  "penalty", "reward", "ia"]],
                            args.out / f"kano_typology_{tag}.csv")
        all_terms.append(base)
        summaries[tag] = {
            "rows": int(len(subset)), "features": int(X.shape[1]),
            "recommend_rate": float(y.mean()),
            "dropped_thin_dummies": dropped,
            "typology": {r.attribute: r.type_primary for r in base.itertuples()},
        }
        print(base[["attribute", "penalty", "reward", "ia", "type_primary",
                    "stability"]].to_string(index=False,
                                            float_format=lambda v: f"{v: .3f}"), flush=True)

    if all_terms:
        prca.safe_write_csv(pd.concat(all_terms, ignore_index=True),
                            args.out / "prca_coefficients_all_groups.csv")
    (args.out / "prca_summary_100k.json").write_text(
        json.dumps(summaries, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n" + json.dumps(summaries, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
