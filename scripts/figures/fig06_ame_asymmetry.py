import csv
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

plt.rcParams["font.family"] = "Times New Roman"
plt.rcParams["pdf.fonttype"] = 42
plt.rcParams["savefig.dpi"] = 400

BASE = Path(r"D:\BaiduSyncdisk\成都理工大学重要文件夹\2026年论文\Steam_Research\Paper_B_Attribute_Kano")
CSV = BASE / "analysis" / "ame_100k_v01" / "ame_model4.csv"
OUT = BASE / "manuscript" / "figures" / "Fig6_ame_asymmetry.png"

D = {}
with open(CSV, encoding="utf-8-sig") as f:
    for r in csv.DictReader(f):
        D[(r["group"], r["quantity"])] = (float(r["pct_value"]) * 1, float(r["pct_lo"]), float(r["pct_hi"]))

GROUPS = [("all", "All reviews"), ("english", "English"), ("schinese", "Simplified Chinese")]
DARK, LIGHT = "#2F4B5C", "#9DB6C0"

fig, axes = plt.subplots(1, 3, figsize=(6.9, 2.95), sharey=True,
                         gridspec_kw=dict(width_ratios=[1.25, 1.0, 0.95], wspace=0.10))
ys = [2, 1, 0]

# Panel A: praise effect at no-failure vs failure
ax = axes[0]
for y, (g, _) in zip(ys, GROUPS):
    x0, l0, h0 = D[(g, "ame_pos_other_no_fail")]
    x1, l1, h1 = D[(g, "ame_pos_other_fail")]
    ax.plot([l0, h0], [y + 0.09, y + 0.09], color=LIGHT, lw=1.6, solid_capstyle="butt", zorder=2)
    ax.plot([l1, h1], [y - 0.09, y - 0.09], color=DARK, lw=1.6, solid_capstyle="butt", zorder=2)
    ax.plot([x0, x1], [y + 0.09, y - 0.09], color="#8C8C8C", lw=0.7, ls=(0, (2, 2)), zorder=1)
    ax.plot(x0, y + 0.09, "o", ms=5.4, mfc="white", mec=LIGHT, mew=1.3, zorder=4)
    ax.plot(x1, y - 0.09, "o", ms=5.4, mfc=DARK, mec=DARK, zorder=4)
    ax.text(h1 + 1.0, y - 0.09, f"{x1:.1f}", fontsize=6.2, color=DARK, va="center")
ax.set_xlim(0, 38)
ax.axvline(0, color="#6E6E6E", lw=0.8, ls=(0, (4, 3)))
ax.set_title("Praise: the effect of a unit\nincrease in $\\beta^{P}$", fontsize=8.0, pad=6)
ax.set_xlabel("recommendation, percentage points", fontsize=7.2, labelpad=3)

# Panel B: criticism effect
ax = axes[1]
for y, (g, _) in zip(ys, GROUPS):
    x0, l0, h0 = D[(g, "ame_neg_other_no_fail")]
    x1, l1, h1 = D[(g, "ame_neg_other_fail")]
    ax.plot([l0, h0], [y + 0.09, y + 0.09], color=LIGHT, lw=1.6, solid_capstyle="butt", zorder=2)
    ax.plot([l1, h1], [y - 0.09, y - 0.09], color=DARK, lw=1.6, solid_capstyle="butt", zorder=2)
    ax.plot([x0, x1], [y + 0.09, y - 0.09], color="#8C8C8C", lw=0.7, ls=(0, (2, 2)), zorder=1)
    ax.plot(x0, y + 0.09, "o", ms=5.4, mfc="white", mec=LIGHT, mew=1.3, zorder=4)
    ax.plot(x1, y - 0.09, "o", ms=5.4, mfc=DARK, mec=DARK, zorder=4)
ax.set_xlim(-8.5, 0.9)
ax.axvline(0, color="#6E6E6E", lw=0.8, ls=(0, (4, 3)))
ax.set_title("Criticism: the effect of a unit\nincrease in $|\\beta^{C}|$", fontsize=8.0, pad=6)
ax.set_xlabel("recommendation, percentage points", fontsize=7.2, labelpad=3)

# Panel C: must-be failure
ax = axes[2]
for y, (g, _) in zip(ys, GROUPS):
    x, lo, hi = D[(g, "ame_mb_fail")]
    ax.plot([lo, hi], [y, y], color=DARK, lw=1.6, solid_capstyle="butt", zorder=2)
    ax.plot(x, y, "o", ms=5.4, mfc="white", mec=DARK, mew=1.4, zorder=4)
    ax.text(lo - 1.6, y, f"{x:.1f}", fontsize=6.2, color=DARK, va="center", ha="right")
ax.set_xlim(-44, 4)
ax.axvline(0, color="#6E6E6E", lw=0.8, ls=(0, (4, 3)))
ax.set_title("Must-be failure: main\nconditional effect", fontsize=8.0, pad=6)
ax.set_xlabel("recommendation, percentage points", fontsize=7.2, labelpad=3)

axes[0].set_yticks(ys)
axes[0].set_yticklabels([lbl for _, lbl in GROUPS], fontsize=7.6)
axes[0].set_ylim(-0.55, 2.55)
for ax in axes:
    ax.tick_params(labelsize=7.0, direction="out", length=2.5, color="#8C8C8C")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#8C8C8C")
        ax.spines[s].set_linewidth(0.7)
    ax.grid(axis="x", color="#E6E6E6", lw=0.6)
    ax.set_axisbelow(True)

handles = [
    Line2D([], [], linestyle="none", marker="o", ms=5.2, mfc="white", mec=LIGHT, mew=1.3,
           label="attribute has not failed"),
    Line2D([], [], linestyle="none", marker="o", ms=5.2, mfc=DARK, mec=DARK,
           label="attribute has already failed"),
]
axes[0].legend(handles=handles, loc="upper right", fontsize=6.4, frameon=False,
               handletextpad=0.5, borderaxespad=0.2)

fig.subplots_adjust(left=0.135, right=0.995, top=0.80, bottom=0.185)
fig.savefig(OUT, bbox_inches="tight", facecolor="white")
fig.savefig(OUT.with_suffix(".pdf"), bbox_inches="tight", facecolor="white")
print(OUT, {k: tuple(round(v, 2) for v in val) for k, val in D.items() if k[0] == "all"})
