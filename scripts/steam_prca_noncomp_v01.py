"""RQ3: is the must-be failure non-compensatory?

The typology in steam_prca_v01.py says five attributes are must-be leaning
(A05 visuals/audio, A06 technical defects, A07 interface/onboarding,
A08 multiplayer, A11 platform support): criticism of them costs far more than
praise of them earns. Kano theory goes one step further and claims the damage
cannot be offset: once a must-be attribute breaks, strengths elsewhere stop
buying goodwill.

That claim is a claim about an interaction, and it is testable inside the same
model. Keep the full attribute-polarity block, then add

    mb_fail x pos_other      is a positive mention of a NON-must-be attribute
    mb_fail x neg_other      worth less once a must-be attribute has failed?

with mb_fail = 1 when at least one must-be attribute is mentioned negatively.
Non-compensation holds if the first interaction is negative and its cluster
bootstrap interval excludes zero: the reviewer who hit a broken must-be
attribute does not reward the good parts.

Usage:
    python steam_prca_noncomp_v01.py --labels ... --sample ... --out DIR [--boot 500]
"""

import argparse
import importlib.util
import json
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent

# Reuse the estimator, the design builder and the attribute list from the main
# script instead of copying them: a second copy of fit_firth() is how the two
# analyses drift apart.
spec = importlib.util.spec_from_file_location("prca", HERE / "steam_prca_v01.py")
prca = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prca)

MUST_BE = ["A05", "A06", "A07", "A08", "A11"]
# A13/A14 never clear the support threshold, so they stay out of the counts too.
OTHERS = [a for a in prca.ATTRS if a not in MUST_BE and a not in ("A13", "A14")]

INTERACTIONS = ["mb_fail_x_pos_other", "mb_fail_x_neg_other"]


def safe_write_csv(df, path, retries=5, wait=3.0):
    path = Path(path)
    tmp = path.with_suffix(path.suffix + ".tmp")
    last = None
    for _ in range(retries):
        try:
            df.to_csv(tmp, index=False)
            os.replace(tmp, path)
            return
        except (PermissionError, OSError) as exc:
            last = exc
            time.sleep(wait)
    raise last


def add_interaction_block(df):
    """Attach the must-be failure flag and the other-attribute mention counts."""
    mb_neg = df[[f"{a}:NEG" for a in MUST_BE]].sum(axis=1)
    df = df.copy()
    df["mb_fail"] = (mb_neg > 0).astype(float)
    df["mb_fail_count"] = mb_neg.astype(float)
    df["mb_ok"] = (df[[f"{a}:POS" for a in MUST_BE]].sum(axis=1) > 0).astype(float)
    df["pos_other"] = df[[f"{a}:POS" for a in OTHERS]].sum(axis=1).astype(float)
    df["neg_other"] = df[[f"{a}:NEG" for a in OTHERS]].sum(axis=1).astype(float)
    df[INTERACTIONS[0]] = df["mb_fail"] * df["pos_other"]
    df[INTERACTIONS[1]] = df["mb_fail"] * df["neg_other"]
    return df


def build_matrix(df, attr_cols, num_cols, bin_cols):
    """Full attribute block + controls + quarters + the interaction terms.

    pos_other / neg_other go in as main effects: an interaction without its main
    effect is not interpretable, and the whole point here is the difference between
    the slope with and without a must-be failure.
    """
    X = prca.design_matrix(df, attr_cols, num_cols, bin_cols, game_fe=False)
    extra = df[["mb_fail", "pos_other", "neg_other"] + INTERACTIONS].astype(float)
    return pd.concat([X, extra], axis=1)


def fit(df, attr_cols, num_cols, bin_cols):
    X = build_matrix(df, attr_cols, num_cols, bin_cols)
    beta, se = prca.fit_firth(X, df["recommend"].astype(float))
    return beta, se, X


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--labels", type=Path, required=True)
    parser.add_argument("--sample", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--boot", type=int, default=500)
    parser.add_argument("--min-positive", type=int, default=30)
    parser.add_argument("--seed", type=int, default=20261217)
    args = parser.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    df = add_interaction_block(prca.build_design(args.labels, args.sample))

    counts = df[prca.LABELS].sum()
    attr_cols = [c for c in prca.LABELS if counts[c] >= args.min_positive]
    constant_controls = [c for c in prca.CONTROLS_NUM + prca.CONTROLS_BIN
                         if df[c].nunique() <= 1]
    num_cols = [c for c in prca.CONTROLS_NUM if c not in constant_controls]
    bin_cols = [c for c in prca.CONTROLS_BIN if c not in constant_controls]

    print(f"Rows: {len(df):,} | mb_fail: {df['mb_fail'].mean():.3%} | "
          f"pos_other mean: {df['pos_other'].mean():.3f} | "
          f"recommend rate: {df['recommend'].mean():.4f}")

    beta, se, X = fit(df, attr_cols, num_cols, bin_cols)
    print(f"features: {X.shape[1]} | max|coef|: {beta.abs().max():.3f}")

    # Cluster bootstrap over games, same resampling unit as the main analysis.
    rng = np.random.default_rng(args.seed)
    games = df["game"].unique()
    reps = []
    for b in range(args.boot):
        picked = rng.choice(games, size=len(games), replace=True)
        boot = pd.concat([df[df["game"] == g] for g in picked], ignore_index=True)
        try:
            bp, _ = prca.fit_firth(
                build_matrix(boot, attr_cols, num_cols, bin_cols),
                boot["recommend"].astype(float),
            )
            rec = {"boot": b}
            rec.update({k: float(bp.get(k, np.nan)) for k in INTERACTIONS + ["mb_fail"]})
            reps.append(rec)
        except Exception:
            continue
        if (b + 1) % 50 == 0:
            print(f"  bootstrap {b + 1}/{args.boot}")

    boot_df = pd.DataFrame(reps)
    safe_write_csv(boot_df, args.out / "noncomp_bootstrap.csv")

    rows = []
    for term in INTERACTIONS + ["mb_fail"]:
        s = boot_df[term].dropna()
        rows.append({
            "term": term,
            "coef": float(beta.get(term, np.nan)),
            "se": float(se.get(term, np.nan)),
            "boot_median": float(s.median()),
            "boot_lo": float(s.quantile(0.025)),
            "boot_hi": float(s.quantile(0.975)),
            "share_negative": float((s < 0).mean()),
            "n_replicates": int(len(s)),
        })
    out = pd.DataFrame(rows)
    safe_write_csv(out, args.out / "noncomp_terms.csv")

    # Substantive reading: implied gain from one extra positive mention of a
    # non-must-be attribute, with and without a must-be failure in the same review.
    beta_series = beta
    io = INTERACTIONS[0]
    gain_ok = float(beta_series.get("pos_other", np.nan))
    interaction = float(beta_series.get(io, np.nan))
    summary = {
        "rows": int(len(df)),
        "must_be_attributes": MUST_BE,
        "other_attributes": OTHERS,
        "mb_fail_share": float(df["mb_fail"].mean()),
        "pos_other_mean": float(df["pos_other"].mean()),
        "neg_other_mean": float(df["neg_other"].mean()),
        "features": int(X.shape[1]),
        "bootstrap_replicates": int(boot_df["boot"].nunique()),
        "slope_pos_other_without_failure": gain_ok,
        "interaction_pos_other": interaction,
        "slope_pos_other_with_failure": gain_ok + interaction,
        "interaction_neg_other": float(beta_series.get(INTERACTIONS[1], np.nan)),
        "mb_fail_main": float(beta_series.get("mb_fail", np.nan)),
        "note": ("A negative interaction means one extra positive mention of a "
                 "non-must-be attribute is worth less when a must-be attribute has "
                 "failed in the same review; the slope columns give the two values."),
    }
    (args.out / "noncomp_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    print("\n=== Non-compensation terms (cluster bootstrap) ===")
    print(out.to_string(index=False, float_format=lambda v: f"{v: .4f}"))
    print("\n" + json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()