"""RQ3 非补偿性：10 万条评论级池化模型 + 多线程聚类 bootstrap。

慢的原因：每一轮 bootstrap 都要重建设计矩阵（pd.concat + get_dummies + 69 列
DataFrame），在 10 万行上比拟合本身还贵。这里把设计矩阵固定成 numpy 数组，
bootstrap 只做行重采样（按游戏整块取样），并用线程并行——numpy 的大矩阵乘法
会释放 GIL，实测比单线程快数倍。

用法：
    python steam_noncomp_boot_v01.py --labels ... --sample ... --out DIR \
        --groups all,english,schinese --boot 150 --jobs 8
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


def build(labels, sample):
    df = nc.add_interaction_block(prca.build_design(labels, sample))
    lang = pd.read_csv(sample, dtype={"review_id": str})[["review_id", "language"]]
    return df.merge(lang, on="review_id", how="left", validate="one_to_one")


def build_matrix(df, attr_cols, num_cols, bin_cols, game_fe):
    """属性块 + 控制 + 季度 FE（可选游戏 FE）+ 交互项。"""
    X = prca.design_matrix(df, attr_cols, num_cols, bin_cols, game_fe=game_fe)
    extra = df[["mb_fail", "pos_other", "neg_other"] + nc.INTERACTIONS].astype(float)
    return pd.concat([X, extra], axis=1)


def matrices(df, min_positive, game_fe=False):
    counts = df[prca.LABELS].sum()
    attr_cols = [c for c in prca.LABELS if counts[c] >= min_positive]
    constant = [c for c in prca.CONTROLS_NUM + prca.CONTROLS_BIN if df[c].nunique() <= 1]
    num_cols = [c for c in prca.CONTROLS_NUM if c not in constant]
    bin_cols = [c for c in prca.CONTROLS_BIN if c not in constant]
    X = build_matrix(df, attr_cols, num_cols, bin_cols, game_fe)
    names = list(X.columns)
    return X.to_numpy(float), df["recommend"].to_numpy(float), names


def fit(X, y, names):
    beta, se = prca.fit_firth(X, y)
    beta.index = names
    se.index = names
    return beta, se


def bootstrap(X, y, names, game_idx, n_games, reps, seed, jobs):
    rng = np.random.default_rng(seed)
    draws = [rng.choice(n_games, size=n_games, replace=True) for _ in range(reps)]
    cols = {t: names.index(t) for t in TERMS}

    def one(picked):
        idx = np.concatenate([game_idx[g] for g in picked])
        try:
            beta, _ = prca.fit_firth(X[idx], y[idx])
            return {t: float(beta[cols[t]]) for t in TERMS}
        except Exception:
            return None

    out, started = [], time.time()
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for i, rec in enumerate(pool.map(one, draws), 1):
            if rec:
                out.append(rec)
            if i % 25 == 0:
                rate = i / (time.time() - started)
                print(f"  bootstrap {i}/{reps} | {rate:.2f}/s", flush=True)
    return pd.DataFrame(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--labels", type=Path, required=True)
    parser.add_argument("--sample", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--boot", type=int, default=150)
    parser.add_argument("--jobs", type=int, default=8)
    parser.add_argument("--min-positive", type=int, default=30)
    parser.add_argument("--seed", type=int, default=20261221)
    parser.add_argument("--groups", default="all,english,schinese")
    parser.add_argument("--game-fe", action="store_true",
                        help="加入游戏固定效应（主规格），吸收跨游戏基线差异。")
    parser.add_argument("--must-be", default="",
                        help="逗号分隔的 must-be 属性；留空则用脚本里的默认集合。")
    parser.add_argument("--min-length", type=int, default=0,
                        help="只保留 text_length >= 该值的评论（长度稳健性用）。"
                             "注意：字符数在中英之间不可比（30 汉字约等于 60~90 "
                             "英文词），单一门槛会系统性多留中文长评。")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    if args.must_be.strip():
        # 10 万条重估 PRCA 后 must-be 集合变了：A06/A08/A12/A14 稳定 >=0.97，
        # A05/A07/A11 不再是 must-be。集合必须可传参，否则 RQ3 永远绑在旧结果上。
        mb = [a.strip() for a in args.must_be.split(",") if a.strip()]
        unknown = [a for a in mb if a not in prca.ATTRS]
        if unknown:
            raise SystemExit(f"未知属性: {unknown}")
        nc.MUST_BE = mb
        nc.OTHERS = [a for a in prca.ATTRS if a not in mb and a != "A13"]
        print(f"must_be = {mb} | others = {nc.OTHERS}", flush=True)

    df = build(args.labels, args.sample)
    if args.min_length:
        before = len(df)
        df = df[df["text_length"] >= args.min_length].reset_index(drop=True)
        print(f"长度筛选 >= {args.min_length}: {before:,} -> {len(df):,} "
              f"({len(df)/before:.1%})", flush=True)
    print(f"Rows: {len(df):,} | games: {df['game'].nunique()} | "
          f"recommend {df['recommend'].mean():.3%} | mb_fail {df['mb_fail'].mean():.2%}",
          flush=True)

    rows, summaries = [], {}
    for tag in [t.strip() for t in args.groups.split(",") if t.strip()]:
        subset = df if tag == "all" else df[df["language"] == tag]
        if subset.empty:
            continue
        X, y, names = matrices(subset, args.min_positive, args.game_fe)
        beta, se = fit(X, y, names)
        print(f"[{tag}] rows {len(subset):,} | features {X.shape[1]} | "
              f"mb_fail {beta['mb_fail']:.3f} | x_pos_other "
              f"{beta[nc.INTERACTIONS[0]]:.3f} | x_neg_other "
              f"{beta[nc.INTERACTIONS[1]]:.3f}", flush=True)

        games = subset["game"].to_numpy()
        uniq, codes = np.unique(games, return_inverse=True)
        game_idx = [np.flatnonzero(codes == g) for g in range(len(uniq))]
        boot_df = bootstrap(X, y, names, game_idx, len(uniq), args.boot,
                            args.seed + len(tag), args.jobs)
        if len(boot_df):
            nc.safe_write_csv(boot_df, args.out / f"noncomp_bootstrap_{tag}.csv")

        for term in TERMS:
            s = boot_df[term].dropna() if term in boot_df else pd.Series(dtype=float)
            rows.append({
                "group": tag, "term": term, "coef": float(beta[term]), "se": float(se[term]),
                "boot_lo": float(s.quantile(0.025)) if len(s) else np.nan,
                "boot_hi": float(s.quantile(0.975)) if len(s) else np.nan,
                "share_negative": float((s < 0).mean()) if len(s) else np.nan,
                "n_replicates": int(len(s)), "rows": int(len(subset)),
                "mb_fail_share": float(subset["mb_fail"].mean()),
                "recommend_rate": float(subset["recommend"].mean()),
            })
        base = float(beta["pos_other"])
        inter = float(beta[nc.INTERACTIONS[0]])
        summaries[tag] = {
            "rows": int(len(subset)), "features": int(X.shape[1]),
            "slope_pos_other_without_failure": base,
            "slope_pos_other_with_failure": base + inter,
            "interaction_pos_other": inter,
            "interaction_neg_other": float(beta[nc.INTERACTIONS[1]]),
            "mb_fail_main": float(beta["mb_fail"]),
        }

    terms = pd.DataFrame(rows)
    nc.safe_write_csv(terms, args.out / "noncomp_terms_100k.csv")
    (args.out / "noncomp_summary_100k.json").write_text(
        json.dumps(summaries, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n" + terms.to_string(index=False, float_format=lambda v: f"{v: .4f}"))
    print("\n" + json.dumps(summaries, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
