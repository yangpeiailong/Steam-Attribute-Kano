"""RQ4：非补偿性结论在"季度"与"品类"两个切面上是否稳定。

为什么这样切
------------
主模型把 100k 条池化，只留季度和游戏固定效应。审稿人会问两件事：
(1) 这个效应是不是某几个季度（比如某次大版本灾难）撑起来的；
(2) 是不是只在某类游戏里成立（比如只在高口碑 3A 里成立）。
所以这里按季度（14 个）和品类（4 类，手工映射，映射表可替换）分别重估
同一规格 S4（game FE + must-be = A06/A12/A14），并各自按游戏做 100 轮
聚类 bootstrap。

注意：分组后样本变小，mb_fail 的正例（失效评论）在个别季度可能只有几百条，
区间会明显变宽。判断标准不是"每个子样本都显著"，而是"点估计是否始终同号、
区间是否覆盖主模型的值"。

输出
    rq4_quarter_stability.csv
    rq4_genre_stability.csv
    rq4_summary.json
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

TERMS = nc.INTERACTIONS + ["mb_fail", "pos_other", "neg_other"]


def prepare(labels, sample, must_be):
    nc.MUST_BE = must_be
    nc.OTHERS = [a for a in prca.ATTRS if a not in must_be and a != "A13"]
    df = ncb.build(labels, sample)
    return df


def one_group(df, boot, jobs, min_positive, seed):
    X, y, names = ncb.matrices(df, min_positive, game_fe=True)
    beta, se = ncb.fit(X, y, names)

    games = df["game"].to_numpy()
    uniq, codes = np.unique(games, return_inverse=True)
    game_idx = [np.flatnonzero(codes == g) for g in range(len(uniq))]
    boot_df = ncb.bootstrap(X, y, names, game_idx, len(uniq), boot, seed, jobs)

    row = {"rows": int(len(df)), "games": int(len(uniq)),
           "mb_fail_share": float(df["mb_fail"].mean()),
           "recommend_rate": float(df["recommend"].mean())}
    for t in TERMS:
        row[f"{t}"] = float(beta[t])
        s = boot_df[t].dropna() if (len(boot_df) and t in boot_df) else pd.Series(dtype=float)
        row[f"{t}_lo"] = float(s.quantile(0.025)) if len(s) else np.nan
        row[f"{t}_hi"] = float(s.quantile(0.975)) if len(s) else np.nan
        row[f"{t}_share_neg"] = float((s < 0).mean()) if len(s) else np.nan
        row[f"{t}_reps"] = int(len(s))
    return row


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--labels", type=Path, required=True)
    ap.add_argument("--sample", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--genre-map", type=Path, required=True)
    ap.add_argument("--boot", type=int, default=100)
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--min-positive", type=int, default=30)
    ap.add_argument("--must-be", default="A06,A12,A14")
    ap.add_argument("--min-rows", type=int, default=2000,
                    help="子样本小于该行数不出结果（估不稳，只浪费算力）")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    must_be = [a.strip() for a in args.must_be.split(",") if a.strip()]
    df = prepare(args.labels, args.sample, must_be)

    genre = pd.read_csv(args.genre_map)
    df = df.merge(genre[["game", "genre"]], on="game", how="left")
    if df["genre"].isna().any():
        raise SystemExit(f"有游戏未映射品类: {sorted(df.loc[df['genre'].isna(),'game'].unique())}")

    summary = {"must_be": must_be, "boot": args.boot, "quarter": {}, "genre": {}}

    for dim, out_name in (("period", "rq4_quarter_stability.csv"),
                          ("genre", "rq4_genre_stability.csv")):
        rows = []
        for key, sub in df.groupby(dim):
            if len(sub) < args.min_rows:
                print(f"[{dim}={key}] 跳过（{len(sub)} 行 < {args.min_rows}）", flush=True)
                continue
            row = one_group(sub, args.boot, args.jobs, args.min_positive,
                            seed=abs(hash(str(key))) % 10_000)
            row[dim] = key
            rows.append(row)
            print(f"[{dim}={key}] rows {row['rows']:,} | mb_fail {row['mb_fail']:.3f} "
                  f"[{row['mb_fail_lo']:.2f},{row['mb_fail_hi']:.2f}] | "
                  f"x_pos {row['mb_fail_x_pos_other']:.3f} | "
                  f"x_neg {row['mb_fail_x_neg_other']:.3f}", flush=True)
            summary["quarter" if dim == "period" else "genre"][str(key)] = {
                "rows": row["rows"], "mb_fail": row["mb_fail"],
                "mb_fail_lo": row["mb_fail_lo"], "mb_fail_hi": row["mb_fail_hi"],
                "x_pos": row["mb_fail_x_pos_other"],
                "x_neg": row["mb_fail_x_neg_other"],
            }

        table = pd.DataFrame(rows)
        cols = [dim, "rows", "games", "mb_fail_share", "recommend_rate"]
        cols += [c for t in TERMS for c in (t, f"{t}_lo", f"{t}_hi", f"{t}_share_neg")]
        table = table[[c for c in cols if c in table.columns]]
        prca.safe_write_csv(table, args.out / out_name)

    (args.out / "rq4_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n" + json.dumps(summary, ensure_ascii=False, indent=2)[:2000])


if __name__ == "__main__":
    main()