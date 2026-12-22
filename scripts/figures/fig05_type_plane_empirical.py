import csv
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Polygon

plt.rcParams["font.family"] = "Times New Roman"
plt.rcParams["pdf.fonttype"] = 42
plt.rcParams["savefig.dpi"] = 400

BASE = Path(r"D:\BaiduSyncdisk\成都理工大学重要文件夹\2026年论文\Steam_Research\Paper_B_Attribute_Kano")
CSV = BASE / "analysis" / "robustness_v01" / "typology_final.csv"
OUT = BASE / "manuscript" / "figures" / "Fig5_type_plane_empirical.png"

rows = {}
with open(CSV, encoding="utf-8-sig") as f:
    for r in csv.DictReader(f):
        if r["spec"] != "gameFE":
            continue
        rows[r["attribute"]] = r

FINAL = {
    "A01": "must_be", "A12": "must_be",
    "A06": "penalty_only", "A14": "penalty_only",
    "A02": "attractive", "A03": "attractive", "A04": "attractive",
    "A05": "performance", "A09": "performance",
    "A08": "reversal",
    "A07": "indeterminate", "A10": "indeterminate", "A11": "onesided",
    "A13": "insufficient",
}

STYLE = {
    "must_be":      dict(marker="o", mfc="#2F4B5C", mec="#2F4B5C", ms=7.0),
    "penalty_only": dict(marker="s", mfc="#9DB6C0", mec="#2F4B5C", ms=6.6),
    "attractive":   dict(marker="^", mfc="#3E8E6E", mec="#3E8E6E", ms=7.4),
    "performance":  dict(marker="D", mfc="#C08A1E", mec="#C08A1E", ms=6.4),
    "reversal":     dict(marker="D", mfc="#C08A1E", mec="#1A1A1A", ms=7.2, mew=1.4),
    "indeterminate":dict(marker="o", mfc="white", mec="#8C8C8C", ms=6.6, mew=1.0),
    "onesided":     dict(marker="s", mfc="white", mec="#8C8C8C", ms=6.2, mew=1.0),
    "insufficient": dict(marker="s", mfc="white", mec="#B0B0B0", ms=6.2, mew=1.0),
}

XMAX, YMAX = 4.85, 4.40
fig, ax = plt.subplots(figsize=(5.55, 5.10))
ax.set_xlim(0, XMAX)
ax.set_ylim(0, YMAX)

ax.add_patch(Polygon([[0, 0], [XMAX, 0], [XMAX, XMAX], [0, 0]], closed=True,
                     facecolor="#F2F5F7", edgecolor="none", zorder=0))
ax.add_patch(Polygon([[0, 0], [XMAX, XMAX], [0, YMAX], [0, 0]], closed=True,
                     facecolor="#F7F5EF", edgecolor="none", zorder=0))
ax.plot([0, min(XMAX, YMAX)], [0, min(XMAX, YMAX)], ls=(0, (5, 3)), lw=0.9,
        color="#6E6E6E", zorder=1)

p0 = ax.transData.transform((0, 0))
p1 = ax.transData.transform((1, 1))
ang = np.degrees(np.arctan2(p1[1] - p0[1], p1[0] - p0[0]))

ax.text(2.62, 3.12, "reward exceeds penalty", rotation=ang, rotation_mode="anchor",
        ha="left", va="bottom", fontsize=6.8, color="#5D5D5D", style="italic")
ax.text(0.30, 1.42, "penalty exceeds reward", rotation=ang, rotation_mode="anchor",
        ha="left", va="bottom", fontsize=6.8, color="#5D5D5D", style="italic")

placed = {}
for a, kind in FINAL.items():
    r = rows[a]
    st = STYLE[kind]
    x = float(r["penalty"])
    if a == "A13":
        ax.plot(4.36, 0.12, **st, zorder=5, clip_on=False)
        ax.text(4.44, 0.12, "A13", fontsize=8.0, color="#7A7A7A", va="center")
        continue
    y = float(r["reward"])
    if a == "A07":
        xl, xh = float(r["penalty_lo"]), float(r["penalty_hi"])
        ax.plot([xl, xh], [YMAX - 0.30, YMAX - 0.30], color="#BEBEBE", lw=0.7, zorder=2)
        ax.plot([x, x], [3.10, YMAX - 0.06], color="#9A9A9A", lw=0.8, zorder=2)
        ax.annotate("", xy=(x, YMAX - 0.02), xytext=(x, YMAX - 0.22),
                    arrowprops=dict(arrowstyle="-|>", color="#9A9A9A", lw=0.8))
        ax.plot(x, YMAX - 0.30, **st, zorder=5)
        ax.text(x + 0.10, YMAX - 0.26, "A07", fontsize=8.0, color="#6E6E6E")
        ax.text(x + 0.10, YMAX - 0.55, "5.39 [3.10, 7.64]", fontsize=6.2, color="#8C8C8C")
        continue
    ax.plot([float(r["penalty_lo"]), float(r["penalty_hi"])], [y, y], color="#BEBEBE",
            lw=0.7, zorder=2)
    ax.plot([x, x], [float(r["reward_lo"]), float(r["reward_hi"])], color="#BEBEBE",
            lw=0.7, zorder=2)
    ax.plot(x, y, **st, zorder=5)
    placed[a] = (x, y)

LBL = {
    "A01": (-0.09, 0.14, "right", "bottom"),
    "A12": (0.10, 0.01, "left", "bottom"),
    "A06": (0.10, -0.09, "left", "top"),
    "A14": (0.02, 0.14, "left", "bottom"),
    "A02": (-0.11, -0.03, "right", "center"),
    "A03": (0.03, 0.14, "left", "bottom"),
    "A04": (0.07, 0.08, "left", "bottom"),
    "A05": (0.12, 0.02, "left", "center"),
    "A09": (0.05, 0.14, "left", "bottom"),
    "A08": (0.02, -0.17, "left", "top"),
    "A10": (-0.09, -0.11, "right", "top"),
    "A11": (0.10, -0.02, "left", "center"),
}
for a, (x, y) in placed.items():
    dx, dy, ha, va = LBL[a]
    ax.text(x + dx, y + dy, a + ("*" if a == "A08" else ""), fontsize=8.2,
            color="#1A1A1A", ha=ha, va=va)

ax.set_xlabel("criticism slope  $|\\beta^{C}|$  (log-odds)", fontsize=9.0, labelpad=4)
ax.set_ylabel("praise slope  $\\beta^{P}$  (log-odds)", fontsize=9.0, labelpad=4)
ax.set_xticks([0, 1, 2, 3, 4])
ax.set_yticks([0, 1, 2, 3, 4])
ax.tick_params(labelsize=8.0, direction="out", length=3, color="#8C8C8C")
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
for s in ("left", "bottom"):
    ax.spines[s].set_color("#8C8C8C")
    ax.spines[s].set_linewidth(0.8)

handles = [
    Line2D([], [], linestyle="none", marker="o", ms=6.6, mfc="#2F4B5C", mec="#2F4B5C",
           label="must-be"),
    Line2D([], [], linestyle="none", marker="s", ms=6.4, mfc="#9DB6C0", mec="#2F4B5C",
           label="must-be, penalty only"),
    Line2D([], [], linestyle="none", marker="^", ms=7.0, mfc="#3E8E6E", mec="#3E8E6E",
           label="attractive"),
    Line2D([], [], linestyle="none", marker="D", ms=6.2, mfc="#C08A1E", mec="#C08A1E",
           label="performance"),
    Line2D([], [], linestyle="none", marker="D", ms=6.8, mfc="#C08A1E", mec="#1A1A1A",
           mew=1.3, label="performance, flips when game\n fixed effects are removed"),
    Line2D([], [], linestyle="none", marker="o", ms=6.2, mfc="white", mec="#8C8C8C",
           label="not identifiable"),
]
leg = fig.legend(handles=handles, loc="lower center", ncol=3, fontsize=6.4,
                 frameon=False, handletextpad=0.5, columnspacing=1.2,
                 labelspacing=0.9, bbox_to_anchor=(0.5, 0.012))
for t in leg.get_texts():
    t.set_color("#2F2F2F")

fig.subplots_adjust(left=0.115, right=0.985, top=0.985, bottom=0.215)
fig.savefig(OUT, bbox_inches="tight", facecolor="white")
fig.savefig(OUT.with_suffix(".pdf"), bbox_inches="tight", facecolor="white")
print(OUT)
