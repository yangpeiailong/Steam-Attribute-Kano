"""诊断：逐游戏重估 PRCA，看 A05/A07/A11 掉出 must-be 是被哪些游戏拉下来的。

对 21 款游戏各跑一次与主模型相同的 Firth 设定（属性哑变量 + 控制 + 季度固定效
应），输出每款的 penalty / reward / IA。样本量小的游戏结果仅供看方向。
"""
import importlib.util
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

BASE = Path(r"D:\BaiduSyncdisk\成都理工大学重要文件夹\2026年论文"
            r"\Steam_Research\Paper_B_Attribute_Kano")
LABELS = BASE / "data" / "labels_100k_v01" / "review_labels_42.csv"
SAMPLE = BASE / "data" / "sample_label_100k_v01" / "sample_label_100k_meta.csv"
OUT = BASE / "analysis" / "prca_100k_v01" / "prca_by_game.csv"

FOCUS = ["A05", "A07", "A11", "A06", "A12", "A14"]


def one(game, df):
    sub = df[df["game"] == game]
    counts = sub[prca.LABELS].sum()
    attrs = [c for c in prca.LABELS if counts[c] >= 20]
    constant = [c for c in prca.CONTROLS_NUM + prca.CONTROLS_BIN if sub[c].nunique() <= 1]
    num = [c for c in prca.CONTROLS_NUM if c not in constant]
    bins = [c for c in prca.CONTROLS_BIN if c not in constant]
    X = prca.design_matrix(sub, attrs, num, bins, game_fe=False).to_numpy(float)
    y = sub["recommend"].to_numpy(float)
    beta, _ = prca.fit_firth(X, y)
    names = list(sub[prca.LABELS].columns)
    idx = {c: i for i, c in enumerate(prca.design_matrix(sub, attrs, num, bins,
                                                        game_fe=False).columns)}
    rows = []
    for attr in prca.ATTRS:
        b_pos = beta[idx[f"{attr}:POS"]] if f"{attr}:POS" in idx else np.nan
        b_neg = beta[idx[f"{attr}:NEG"]] if f"{attr}:NEG" in idx else np.nan
        pen = -b_neg if np.isfinite(b_neg) else np.nan
        rew = b_pos if np.isfinite(b_pos) else np.nan
        denom = abs(b_neg) + abs(b_pos) if np.isfinite(b_pos) and np.isfinite(b_neg) else np.nan
        ia = (abs(b_neg) - abs(b_pos)) / denom if denom and denom > 0 else np.nan
        rows.append({"game": game, "attribute": attr, "n": len(sub),
                     "n_pos": int(counts.get(f"{attr}:POS", 0)),
                     "n_neg": int(counts.get(f"{attr}:NEG", 0)),
                     "penalty": pen, "reward": rew, "ia": ia})
    return pd.DataFrame(rows)


def main():
    df = prca.build_design(LABELS, SAMPLE)
    games = sorted(df["game"].unique())
    print(f"{len(games)} 款游戏 | 总 {len(df):,} 条", flush=True)
    started = time.time()
    frames = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for i, frame in enumerate(pool.map(lambda g: one(g, df), games), 1):
            frames.append(frame)
            print(f"  {i}/{len(games)} {frame['game'].iloc[0]} "
                  f"n={frame['n'].iloc[0]:,} | {time.time() - started:.0f}s", flush=True)
    out = pd.concat(frames, ignore_index=True)
    prca.safe_write_csv(out, OUT)

    print("\n关注属性的逐游戏 IA（负=偏 attractive，正=偏 must-be）:")
    piv = out[out["attribute"].isin(FOCUS)].pivot(index="game", columns="attribute", values="ia")
    print(piv.round(2).to_string())
    print("\n各游戏样本量:")
    print(out.groupby("game")["n"].first().sort_values(ascending=False).to_string())


if __name__ == "__main__":
    main()