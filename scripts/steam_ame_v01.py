"""把 Model 4 的 log-odds 换算成可读的平均边际效应（百分点）。

社科刊主表需要"失效使推荐概率下降约 X 个百分点"这种表述，log-odds 放附录。
这里不重新设计模型，直接复用主规格（游戏固定效应 + must-be {A06,A12,A14}），
在拟合后对每条评论做个体预测，按定义计算 AME：

    AME(虚拟变量 d)   = mean[ p(x_d=1) - p(x_d=0) ]
    AME(连续项 z | 条件) = mean[ p·(1-p)·∂η/∂z ]，按 mb_fail 分组算

区间用按游戏整群重抽样（与主表同一套做法，seed 相同），每次重抽样重估全部系数。

用法：
    python steam_ame_v01.py --labels ... --sample ... --out DIR --boot 150 --jobs 8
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


boot = load("boot", "steam_noncomp_boot_v01.py")
prca = boot.prca
nc = boot.nc


def ame(X, beta, names):
    """返回一组平均边际效应（概率单位，乘 100 即百分点）。"""
    col = {n: i for i, n in enumerate(names)}
    eta = X @ beta
    p = 1.0 / (1.0 + np.exp(-eta))
    w = p * (1.0 - p)                      # logistic 的斜率权重

    out = {}
    # 1) 硬性失效（0/1）：反事实重算
    i = col["mb_fail"]
    eta1, eta0 = eta.copy(), eta.copy()
    eta1 += (1.0 - X[:, i]) * beta[i]
    eta0 -= X[:, i] * beta[i]
    p1 = 1.0 / (1.0 + np.exp(-eta1))
    p0 = 1.0 / (1.0 + np.exp(-eta0))
    out["ame_mb_fail"] = float(np.mean(p1 - p0))

    # 2) 表扬 / 负面提及的边际效应，按失效与否分组
    fail = X[:, i] > 0.5
    for term, inter in (("pos_other", nc.INTERACTIONS[0]),
                        ("neg_other", nc.INTERACTIONS[1])):
        j = col[term]
        slope = beta[j] + beta[col[inter]] * fail   # 组内实际斜率
        d = w * slope
        out[f"ame_{term}_no_fail"] = float(d[~fail].mean())
        out[f"ame_{term}_fail"] = float(d[fail].mean())
        out[f"slope_{term}_no_fail"] = float(slope[~fail].mean())
        out[f"slope_{term}_fail"] = float(slope[fail].mean())
    return out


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
    parser.add_argument("--must-be", default="A06,A12,A14")
    parser.add_argument("--game-fe", action="store_true", default=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    mb = [a.strip() for a in args.must_be.split(",") if a.strip()]
    nc.MUST_BE = mb
    nc.OTHERS = [a for a in prca.ATTRS if a not in mb and a != "A13"]
    print(f"must_be = {mb}", flush=True)

    df = boot.build(args.labels, args.sample)
    print(f"Rows: {len(df):,} | games: {df['game'].nunique()} | "
          f"recommend {df['recommend'].mean():.3%} | mb_fail {df['mb_fail'].mean():.2%}",
          flush=True)

    rows = []
    for tag in [t.strip() for t in args.groups.split(",") if t.strip()]:
        sub = df if tag == "all" else df[df["language"] == tag]
        if sub.empty:
            continue
        X, y, names = boot.matrices(sub, args.min_positive, args.game_fe)
        beta, se = boot.fit(X, y, names)
        point = ame(X, beta.to_numpy(float), names)

        games = sub["game"].to_numpy()
        uniq, codes = np.unique(games, return_inverse=True)
        idx_by_game = [np.flatnonzero(codes == g) for g in range(len(uniq))]
        rng = np.random.default_rng(args.seed + len(tag))
        draws = [rng.choice(len(uniq), size=len(uniq), replace=True) for _ in range(args.boot)]

        def one(picked):
            idx = np.concatenate([idx_by_game[g] for g in picked])
            try:
                b, _ = prca.fit_firth(X[idx], y[idx])
                return ame(X[idx], np.asarray(b, dtype=float), names)
            except Exception:
                return None

        reps, started = [], time.time()
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            for k, rec in enumerate(pool.map(one, draws), 1):
                if rec:
                    reps.append(rec)
                if k % 25 == 0:
                    print(f"  [{tag}] {k}/{args.boot} | {k/(time.time()-started):.2f}/s",
                          flush=True)
        rep = pd.DataFrame(reps)
        for key, val in point.items():
            s = rep[key].dropna() if key in rep else pd.Series(dtype=float)
            rows.append({
                "group": tag, "quantity": key, "value": val,
                "boot_lo": float(s.quantile(0.025)) if len(s) else np.nan,
                "boot_hi": float(s.quantile(0.975)) if len(s) else np.nan,
                "pct_value": val * 100,
                "pct_lo": (float(s.quantile(0.025)) * 100) if len(s) else np.nan,
                "pct_hi": (float(s.quantile(0.975)) * 100) if len(s) else np.nan,
                "n_replicates": int(len(s)), "rows": int(len(sub)),
            })
        print(f"[{tag}] " + " | ".join(f"{k}={v*100:+.2f}pp" for k, v in point.items()),
              flush=True)

    out = pd.DataFrame(rows)
    nc.safe_write_csv(out, args.out / "ame_model4.csv")
    print("\n" + out.to_string(index=False, float_format=lambda v: f"{v: .4f}"))


if __name__ == "__main__":
    main()