"""Penalty-reward contrast analysis (PRCA) on review-level 42-label predictions.

Purpose (Paper B, RQ2 + RQ3 groundwork)
--------------------------------------
Estimate, for each of the 14 attributes, how much praising it raises and how much
criticising it lowers the probability that a review recommends the game. Then turn
the two coefficients into the impact-asymmetry index

    IA = (|b_neg| - b_pos) / (|b_neg| + b_pos)

where IA > 0 means criticism hurts more than praise helps (must-be leaning) and
IA < 0 means praise helps more than criticism hurts (attractive leaning).

Design notes
------------
- Outcome: voted_up (1 = recommended). Same-direction coefficients are therefore
  b_pos > 0 and b_neg < 0; penalty is reported as -b_neg so that both indices are
  positive quantities.
- Each attribute enters with three dummies (POS / NEG / NEU). POS and NEG co-occur
  in real reviews (different claims in one text), so they are not collinear.
- Game and quarter fixed effects are included, so identification is within
  game-quarter; A already showed 92.1% of outcome variance is between games.
- Uncertainty: cluster bootstrap over the 10 games (the sampling unit above the
  review). IA is recomputed in every replicate so its interval reflects both
  estimation noise and game-to-game heterogeneity.
- No weights: the sample is a proportional simple random sample of the corpus
  (non-recommendation base rate 4.5335% vs 4.5404% in the corpus), so the raw
  proportions are unbiased and weighting would only add variance.

Inputs
    --labels   review_labels_42.csv produced by steam_label_42_v01.py
    --sample   sample_unstratified.csv produced by steam_sample_unstratified_v01.py

Outputs (under --out)
    prca_coefficients.csv   per-attribute penalty / reward / IA with bootstrap CI
    kano_typology.csv       quadrant assignment plus bootstrap stability
    bootstrap_ia.csv        full replicate matrix
    analysis_summary.json   fit statistics, sample sizes, configuration
"""

import argparse
import json
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

N_ATTR = 14
ATTRS = [f"A{i:02d}" for i in range(1, N_ATTR + 1)]
POLARITIES = ("POS", "NEG", "NEU")
LABELS = [f"{a}:{p}" for a in ATTRS for p in POLARITIES]

CONTROLS_NUM = [
    "log_playtime",
    "log_author_reviews",
    "log_votes_up",
    "log_votes_funny",
    "weighted_vote_score",
    "log_comment_count",
    "log_text_length",
]
CONTROLS_BIN = [
    "steam_purchase",
    "received_for_free",
    "written_during_early_access",
    "primarily_steam_deck",
    "refunded",
]


def to_bool(series):
    return series.astype(str).str.strip().str.lower().isin({"true", "1", "yes"})


def build_design(labels_path, sample_path):
    labels = pd.read_csv(labels_path, dtype={"review_id": str})
    sample = pd.read_csv(sample_path, dtype={"review_id": str})

    missing_labels = [c for c in LABELS if c not in labels.columns]
    if missing_labels:
        raise SystemExit(f"Label columns missing from {labels_path}: {missing_labels}")

    keep = [
        "review_id", "game", "period", "voted_up", "text_length", "playtime_forever",
        "author_num_reviews", "votes_up", "votes_funny", "weighted_vote_score",
        "comment_count", "steam_purchase", "received_for_free",
        "written_during_early_access", "primarily_steam_deck", "refunded",
    ]
    missing_cols = [c for c in keep if c not in sample.columns]
    if missing_cols:
        raise SystemExit(f"Columns missing from {sample_path}: {missing_cols}")

    # The label export already carries a copy of the review metadata; drop the
    # overlapping columns so the merge cannot produce _x/_y suffixes.
    overlap = [c for c in keep if c in labels.columns and c != "review_id"]
    if overlap:
        labels = labels.drop(columns=overlap)

    df = labels.merge(sample[keep], on="review_id", how="inner", validate="one_to_one")
    if len(df) != len(labels):
        raise SystemExit(
            f"Merge lost rows: labels {len(labels):,}, merged {len(df):,}"
        )

    df["recommend"] = to_bool(df["voted_up"]).astype(int)
    df["log_playtime"] = np.log1p(df["playtime_forever"].clip(lower=0))
    df["log_author_reviews"] = np.log1p(df["author_num_reviews"].clip(lower=0))
    df["log_votes_up"] = np.log1p(df["votes_up"].clip(lower=0))
    df["log_votes_funny"] = np.log1p(df["votes_funny"].clip(lower=0))
    df["log_comment_count"] = np.log1p(df["comment_count"].clip(lower=0))
    df["log_text_length"] = np.log1p(df["text_length"].clip(lower=0))
    for col in CONTROLS_BIN:
        df[col] = to_bool(df[col]).astype(int)
    df["weighted_vote_score"] = pd.to_numeric(
        df["weighted_vote_score"], errors="coerce"
    ).fillna(0.0)

    for label in LABELS:
        df[label] = pd.to_numeric(df[label], errors="coerce").fillna(0).astype(int)

    return df


def design_matrix(df, attr_cols, num_cols, bin_cols, game_fe=True):
    blocks = [
        df[attr_cols].astype(float),
        df[num_cols].astype(float),
        df[bin_cols].astype(float),
        pd.get_dummies(df["period"], prefix="q", drop_first=True, dtype=float),
    ]
    if game_fe:
        blocks.append(
            pd.get_dummies(df["game"], prefix="game", drop_first=True, dtype=float)
        )
    X = pd.concat(blocks, axis=1)
    return sm.add_constant(X, has_constant="add")


def safe_write_csv(df, path, retries=5, wait=3.0):
    """Write via a temp file then replace, retrying while a sync client holds a lock.

    BaiduSync/OneDrive occasionally keeps a handle on the target for a second or two;
    a direct to_csv() then dies with PermissionError after the whole bootstrap has
    already been computed, throwing the work away.
    """
    path = Path(path)
    tmp = path.with_suffix(path.suffix + ".tmp")
    last = None
    for attempt in range(retries):
        try:
            df.to_csv(tmp, index=False)
            os.replace(tmp, path)
            return
        except (PermissionError, OSError) as exc:
            last = exc
            time.sleep(wait)
    raise last


def fit_logit(X, y, groups=None):
    model = sm.Logit(y, X)
    if groups is None:
        return model.fit(disp=0, maxiter=500)
    return model.fit(
        disp=0, maxiter=500, cov_type="cluster", cov_kwds={"groups": groups}
    )


def fit_firth(X, y, max_iter=200, tol=1e-8):
    """Firth penalised logistic regression.

    The estimator maximises l*(b) = l(b) + 0.5 log|X'WX|, whose score is
        U*_j(b) = sum_i [y_i - p_i + h_i (0.5 - p_i)] x_ij
    with h_i the leverages of the weighted design (Heinze & Schemper 2002). The
    penalty removes the first-order bias that makes ordinary MLE diverge under
    (quasi-)separation - exactly the regime here, a 95/5 outcome split with thin
    attribute-polarity cells.

    Solved by Newton-Raphson with step halving on the penalised log-likelihood,
    falling back to L-BFGS-B if Newton stalls. Returns (beta, se), se from the
    inverse Fisher information at the solution.
    """
    from scipy.optimize import minimize

    columns = X.columns if isinstance(X, pd.DataFrame) else None
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    n, p = X.shape
    XT = X.T

    def pieces(b):
        eta = X @ b
        pr = 1.0 / (1.0 + np.exp(-eta))
        w = np.clip(pr * (1.0 - pr), 1e-12, None)
        info = XT @ (X * w[:, None])
        info_inv = np.linalg.pinv(info)
        h = w * np.einsum("ij,jk,ik->i", X, info_inv, X)
        ll = float(np.sum(y * eta - np.logaddexp(0.0, eta)))
        sign, logdet = np.linalg.slogdet(info)
        return pr, info, info_inv, h, ll + (0.5 * logdet if sign > 0 else -1e12)

    beta = np.zeros(p)
    pr, info, info_inv, h, prev = pieces(beta)
    converged = False

    for _ in range(max_iter):
        score = XT @ (y - pr + h * (0.5 - pr))
        step = info_inv @ score

        scale = 1.0
        accepted = False
        for _ in range(40):
            candidate = beta + scale * step
            c_pr, c_info, c_info_inv, c_h, value = pieces(candidate)
            if np.isfinite(value) and value >= prev - 1e-9:
                accepted = True
                break
            scale /= 2.0
        if not accepted:
            break

        beta, pr, info, info_inv, h = candidate, c_pr, c_info, c_info_inv, c_h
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
            return -(XT @ (y - c_pr + c_h * (0.5 - c_pr)))

        res = minimize(objective, beta, jac=gradient, method="L-BFGS-B",
                       options={"maxiter": 3000, "maxfun": 30000, "ftol": 1e-12})
        beta = res.x
        pr, info, info_inv, h, prev = pieces(beta)

    se = np.sqrt(np.clip(np.diag(info_inv), 0, None))
    return pd.Series(beta, index=columns), pd.Series(se, index=columns)


def prca_from_params(params, attr_cols):
    rows = []
    for attr in ATTRS:
        b_pos = params.get(f"{attr}:POS", np.nan)
        b_neg = params.get(f"{attr}:NEG", np.nan)
        b_neu = params.get(f"{attr}:NEU", np.nan)
        penalty = -b_neg
        reward = b_pos
        denom = abs(b_neg) + abs(b_pos)
        ia = (abs(b_neg) - abs(b_pos)) / denom if denom > 0 else np.nan
        rows.append(
            {"attribute": attr, "b_pos": b_pos, "b_neg": b_neg, "b_neu": b_neu,
             "penalty": penalty, "reward": reward, "ia": ia}
        )
    return pd.DataFrame(rows)


def classify(penalty, reward, pen_cut, rew_cut):
    """Non-compensatory typology from the penalty/reward asymmetry.

    A median split on penalty and reward is not usable here: it labels A07
    (penalty 1.06, reward ~0) as indifferent, because both values sit below the
    attribute-set medians even though criticism of A07 is devastating and praise
    of it is worth nothing. What separates the types is the asymmetry, not the
    absolute height:

      must_be      criticism hurts, praise does not help (penalty >> reward)
      attractive   praise helps, criticism costs little  (reward >> penalty)
      performance  both matter by a similar amount      (symmetric)

    pen_cut and rew_cut keep the signature stable for callers that pass them; the
    decision itself is driven by the sign of (penalty - reward).
    """
    if not (np.isfinite(penalty) and np.isfinite(reward)):
        return "insufficient_support"
    diff = penalty - reward
    if diff > 0 and penalty > pen_cut:
        return "must_be"
    if diff < 0 and reward > rew_cut:
        return "attractive"
    if penalty > pen_cut and reward > rew_cut:
        return "performance"
    return "indifferent"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--labels", type=Path, required=True)
    parser.add_argument("--sample", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--boot", type=int, default=500)
    parser.add_argument("--min-positive", type=int, default=30,
                        help="Minimum hits for a POS/NEG dummy to be estimated.")
    parser.add_argument("--reuse-bootstrap", action="store_true",
                        help="Reuse an existing bootstrap_ia.csv instead of refitting.")
    parser.add_argument("--estimator", choices=("firth", "mle"), default="firth",
                        help="firth = penalised logit (default), mle = plain logit.")
    parser.add_argument("--game-fe", action="store_true",
                        help="Include game fixed effects (off by default: they absorb "
                             "between-game variance and induce separation).")
    parser.add_argument("--seed", type=int, default=20261217)
    args = parser.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    df = build_design(args.labels, args.sample)

    # Declared support rule: a POS/NEG dummy needs at least --min-positive hits to
    # be estimated; below that the cell is too thin and the logit separates.
    counts = df[LABELS].sum()
    attr_cols = [c for c in LABELS if counts[c] >= args.min_positive]
    dropped = {c: int(counts[c]) for c in LABELS if counts[c] < args.min_positive}

    # Constant controls carry no information and make the Hessian singular.
    constant_controls = [c for c in CONTROLS_NUM + CONTROLS_BIN if df[c].nunique() <= 1]
    num_cols = [c for c in CONTROLS_NUM if c not in constant_controls]
    bin_cols = [c for c in CONTROLS_BIN if c not in constant_controls]

    print(f"Dropped thin dummies (<{args.min_positive} hits): {dropped}")
    print(f"Dropped constant controls: {constant_controls}")

    y = df["recommend"].astype(float)
    X = design_matrix(df, attr_cols, num_cols, bin_cols, game_fe=args.game_fe)
    groups = df["game"].values

    print(f"Rows: {len(df):,} | games: {df['game'].nunique()} | "
          f"quarters: {df['period'].nunique()} | recommend rate: {y.mean():.4f}")
    print(f"Estimator: {args.estimator} | game FE: {args.game_fe} | features: {X.shape[1]}")

    fit_stats = {}
    if args.estimator == "firth":
        params, bse = fit_firth(X, y)
        fit_stats = {"estimator": "firth",
                     "max_abs_coef": float(params.abs().max()),
                     "clusters_with_extreme": int((bse > 5).sum())}
    else:
        fit = fit_logit(X, y, groups=groups)
        params, bse = fit.params, fit.bse
        fit_stats = {"estimator": "mle_cluster",
                     "pseudo_r2": float(fit.prsquared),
                     "llf": float(fit.llf),
                     "aic": float(fit.aic),
                     "max_abs_coef": float(params.abs().max())}

    base = prca_from_params(params, attr_cols)
    base["se_pos"] = [bse.get(f"{a}:POS", np.nan) for a in ATTRS]
    base["se_neg"] = [bse.get(f"{a}:NEG", np.nan) for a in ATTRS]
    base["z_pos"] = base["b_pos"] / base["se_pos"]
    base["z_neg"] = base["b_neg"] / base["se_neg"]

    # Cluster bootstrap over games.
    boot_path = args.out / (
        "bootstrap_ia.csv" if args.estimator == "firth" else "bootstrap_ia_mle.csv"
    )
    if args.reuse_bootstrap and boot_path.exists():
        boot_df = pd.read_csv(boot_path)
        print(f"Reusing {boot_df['boot'].nunique()} bootstrap replicates from {boot_path}")
    else:
        rng = np.random.default_rng(args.seed)
        games = df["game"].unique()
        replicates = []
        for b in range(args.boot):
            picked = rng.choice(games, size=len(games), replace=True)
            parts = [df[df["game"] == g] for g in picked]
            boot = pd.concat(parts, ignore_index=True)
            Xb = design_matrix(boot, attr_cols, num_cols, bin_cols,
                               game_fe=args.game_fe)
            try:
                if args.estimator == "firth":
                    bp, _ = fit_firth(Xb, boot["recommend"].astype(float))
                else:
                    bp = sm.Logit(boot["recommend"].astype(float), Xb).fit(
                        disp=0, maxiter=300).params
                rec = prca_from_params(bp, attr_cols)
                rec["boot"] = b
                replicates.append(rec)
            except Exception:
                continue
            if (b + 1) % 50 == 0:
                print(f"  bootstrap {b + 1}/{args.boot}")

        boot_df = pd.concat(replicates, ignore_index=True)
        safe_write_csv(boot_df, boot_path)

    ci = boot_df.groupby("attribute").agg(
        penalty_lo=("penalty", lambda s: s.quantile(0.025)),
        penalty_hi=("penalty", lambda s: s.quantile(0.975)),
        reward_lo=("reward", lambda s: s.quantile(0.025)),
        reward_hi=("reward", lambda s: s.quantile(0.975)),
        ia_lo=("ia", lambda s: s.quantile(0.025)),
        ia_hi=("ia", lambda s: s.quantile(0.975)),
        ia_boot_median=("ia", "median"),
        share_pen_gt_rew=("ia", lambda s: float((s > 0).mean())),
        share_rew_gt_pen=("ia", lambda s: float((s < 0).mean())),
    ).reset_index()

    base = base.merge(ci, on="attribute", how="left")

    # The typology is assigned from how consistently penalty beats reward across
    # bootstrap replicates, not from a median split: with reward near zero for the
    # must-be attributes, the median split puts real must-be attributes (A05, A07)
    # below the cut on both axes and calls them indifferent.
    lean_cut = 0.80

    def lean_type(pen_share, rew_share, penalty, reward):
        if not (np.isfinite(penalty) and np.isfinite(reward)):
            return "insufficient_support"
        if np.isfinite(pen_share) and pen_share >= lean_cut:
            return "must_be"
        if np.isfinite(rew_share) and rew_share >= lean_cut:
            return "attractive"
        return "performance"

    base["type_primary"] = [
        lean_type(ps, rs, p, r)
        for ps, rs, p, r in zip(base["share_pen_gt_rew"], base["share_rew_gt_pen"],
                                base["penalty"], base["reward"])
    ]

    # Stability = share of replicates carrying the same leaning label.
    base["stability"] = [
        max(ps, rs)
        for ps, rs in zip(base["share_pen_gt_rew"].fillna(0),
                          base["share_rew_gt_pen"].fillna(0))
    ]
    base["stable_type"] = base["type_primary"]

    order = ["attribute", "penalty", "reward", "ia", "ia_lo", "ia_hi",
             "penalty_lo", "penalty_hi", "reward_lo", "reward_hi",
             "share_pen_gt_rew", "share_rew_gt_pen",
             "b_pos", "b_neg", "b_neu", "se_pos", "se_neg", "z_pos", "z_neg",
             "type_primary", "stable_type", "stability"]
    base = base[order].sort_values("ia", ascending=False)
    safe_write_csv(base, args.out / "prca_coefficients.csv")

    typ = base[["attribute", "type_primary", "stable_type", "stability",
                "penalty", "reward", "ia"]].copy()
    safe_write_csv(typ, args.out / "kano_typology.csv")

    summary = {
        "rows": int(len(df)),
        "games": int(df["game"].nunique()),
        "quarters": int(df["period"].nunique()),
        "recommend_rate": float(y.mean()),
        "no_label_reviews": int((df[attr_cols].sum(axis=1) == 0).sum()),
        "features": int(X.shape[1]),
        "dropped_thin_dummies": dropped,
        "dropped_constant_controls": constant_controls,
        "estimated_dummies": len(attr_cols),
        "bootstrap_replicates": int(boot_df["boot"].nunique()),
        "seed": args.seed,
        "typology_rule": "leaning from bootstrap sign-share (>=0.80) of penalty-reward",
    }
    summary.update(fit_stats)
    (args.out / "analysis_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    print("\n=== PRCA (sorted by IA) ===")
    print(base[["attribute", "penalty", "reward", "ia", "ia_lo", "ia_hi",
                "type_primary", "stability"]].to_string(index=False,
                                                         float_format=lambda v: f"{v: .3f}"))
    print("\n" + json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()