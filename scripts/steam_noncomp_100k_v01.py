"""RQ3 非补偿性：10 万条上的评论级池化重估（含中英分组）。

与 3 万样本版（steam_prca_noncomp_v01.py）保持同一设定：
- 因变量 recommend = voted_up
- 自变量 = 42 个属性-极性哑变量 + 7 个数值控制 + 5 个二元控制 + 季度固定效应
- 关键项 mb_fail、pos_other、neg_other 及两个交互
差别只在样本规模，以及这里额外输出英文/简中两组结果。

用法：
    python steam_noncomp_100k_v01.py --labels ... --sample ... --out DIR --boot 200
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


def prepare(labels, sample):
    df = nc.add_interaction_block(prca.build_design(labels, sample))
    lang = pd.read_csv(sample, dtype={"review_id": str})[["review_id", "language"]]
    df = df.merge(lang, on="review_id", how="left", validate="one_to_one")
    return df


def fit_block(df, min_positive):
    counts = df[prca.LABELS].sum()
    attr_cols = [c for c in prca.LABELS if counts[c] >= min_positive]
    constant = [c for c in prca.CONTROLS_NUM + prca.CONTROLS_BIN if df[c].nunique() <= 1]
    num_cols = [c for c in prca.CONTROLS_NUM if c not in constant]
    bin_cols = [c for c in prca.CONTROLS_BIN if c not in constant]
    X = nc.build_matrix(df, attr_cols, num_cols, bin_cols)
    beta, se = prca.fit_firth(X, df["recommend"].astype(float))
    return beta, se, X, attr_cols, num_cols, bin_cols


def bootstrap(df, attr_cols, num_cols, bin_cols, reps, seed, tag):
    rng = np.random.default_rng(seed)
    games = df["game"].unique()
    out = []
    for b in range(reps):
        picked = rng.choice(games, size=len(games), replace=True)
        boot = pd.concat([df[df["game"] == g] for g in picked], ignore_index=True)
        try:
            bp, _ = prca.fit_firth(nc.build_matrix(boot, attr_cols, num_cols, bin_cols),
                                   boot["recommend"].astype(float))
            rec = {"boot": b}
            rec.update({k: float(bp.get(k, np.nan))
                        for k in nc.INTERACTIONS + ["mb_fail", "pos_other"]})
            out.append(rec)
        except Exception:
            continue
        if (b + 1) % 25 == 0:
            print(f"  [{tag}] bootstrap {b + 1}/{reps}", flush=True)
    return pd.DataFrame(out)


def report(df, beta, se, boot_df, tag):
    rows = []
    for term in nc.INTERACTIONS + ["mb_fail", "pos_other", "neg_other"]:
        s = boot_df[term].dropna() if term in boot_df else pd.Series(dtype=float)
        rows.append({
            "group": tag, "term": term,
            "coef": float(beta.get(term, np.nan)), "se": float(se.get(term, np.nan)),
            "boot_lo": float(s.quantile(0.025)) if len(s) else np.nan,
            "boot_hi": float(s.quantile(0.975)) if len(s) else np.nan,
            "share_negative": float((s < 0).mean()) if len(s) else np.nan,
            "n_replicates": int(len(s)),
            "rows": int(len(df)),
            "mb_fail_share": float(df["mb_fail"].mean()),
            "recommend_rate": float(df["recommend"].mean()),
        })
    return pd.DataFrame(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--labels", type=Path, required=True)
    parser.add_argument("--sample", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--boot", type=int, default=200)
    parser.add_argument("--min-positive", type=int, default=30)
    parser.add_argument("--seed", type=int, default=20261221)
    parser.add_argument("--groups", default="all,english,schinese")
    args = parser.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    df = prepare(args.labels, args.sample)
    print(f"Rows: {len(df):,} | games: {df['game'].nunique()} | "
          f"recommend rate: {df['recommend'].mean():.3%} | "
          f"mb_fail share: {df['mb_fail'].mean():.2%}")

    frames, summaries = [], {}
    for tag in [t.strip() for t in args.groups.split(",") if t.strip()]:
        subset = df if tag == "all" else df[df["language"] == tag]
        if subset.empty:
            continue
        beta, se, X, attr_cols, num_cols, bin_cols = fit_block(subset, args.min_positive)
        print(f"[{tag}] rows {len(subset):,} | features {X.shape[1]} | "
              f"mb_fail {beta.get('mb_fail', float('nan')):.3f} | "
              f"x_pos_other {beta.get('mb_fail_x_pos_other', float('nan')):.3f} | "
              f"x_neg_other {beta.get('mb_fail_x_neg_other', float('nan')):.3f}", flush=True)
        boot_df = bootstrap(subset, attr_cols, num_cols, bin_cols, args.boot, args.seed, tag)
        if len(boot_df):
            nc.safe_write_csv(boot_df, args.out / f"noncomp_bootstrap_{tag}.csv")
        frames.append(report(subset, beta, se, boot_df, tag))
        base = float(beta.get("pos_other", np.nan))
        inter = float(beta.get("mb_fail_x_pos_other", np.nan))
        summaries[tag] = {
            "rows": int(len(subset)), "features": int(X.shape[1]),
            "attr_terms": len(attr_cols),
            "slope_pos_other_without_failure": base,
            "slope_pos_other_with_failure": base + inter,
            "interaction_pos_other": inter,
            "interaction_neg_other": float(beta.get("mb_fail_x_neg_other", np.nan)),
            "mb_fail_main": float(beta.get("mb_fail", np.nan)),
        }

    terms = pd.concat(frames, ignore_index=True)
    nc.safe_write_csv(terms, args.out / "noncomp_terms_100k.csv")
    (args.out / "noncomp_summary_100k.json").write_text(
        json.dumps(summaries, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n" + terms.to_string(index=False, float_format=lambda v: f"{v: .4f}"))
    print("\n" + json.dumps(summaries, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()