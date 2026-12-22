# -*- coding: utf-8 -*-
"""Fig. 3 - the type plane (square geometry, no in-figure footnote)."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, Wedge

plt.rcParams["font.family"] = "serif"
plt.rcParams["font.serif"] = ["Times New Roman"]
plt.rcParams["mathtext.fontset"] = "stix"

INK  = "#1a1a1a"
GREY = "#6b6b6b"
FADE = "#8f8f8f"
NAVY = "#2f5d8a"
ZONE = "#E8E5DD"
EDGE = "#B7B1A3"

F_LAB  = 12.0
F_CUE  = 9.2
F_NOTE = 8.8

R = 0.185

fig = plt.figure(figsize=(5.3, 4.95), dpi=400)
ax = fig.add_axes([0.075, 0.045, 0.90, 0.94])
ax.set_xlim(-0.075, 1.035)
ax.set_ylim(-0.085, 1.030)
ax.set_aspect("equal", adjustable="box")
ax.axis("off")

ax.add_patch(Wedge((0, 0), R, 0, 90, width=R, facecolor=ZONE, edgecolor=EDGE,
                   lw=0.9, ls=(0, (3, 2)), zorder=1))
ax.add_patch(FancyArrowPatch((0, 0), (1.02, 0), arrowstyle="-|>", mutation_scale=12,
                             lw=1.3, color=INK, zorder=4, shrinkA=0, shrinkB=0))
ax.add_patch(FancyArrowPatch((0, 0), (0, 1.02), arrowstyle="-|>", mutation_scale=12,
                             lw=1.3, color=INK, zorder=4, shrinkA=0, shrinkB=0))

ax.plot([0, 0.995], [0, 0.995], ls=(0, (5, 3)), lw=1.1, color=GREY, zorder=3)
ax.text(0.845, 0.800, "equal in size", rotation=45, rotation_mode="anchor",
        ha="center", va="center", fontsize=F_NOTE, color=GREY, style="italic")

ax.text(0.585, -0.058, "praise slope  $\\beta_P$", ha="center", va="center",
        fontsize=F_CUE + 0.4, color=INK)
ax.text(-0.055, 0.585, "penalty slope  $|\\beta_C|$", ha="center", va="center",
        fontsize=F_CUE + 0.4, color=INK, rotation=90)
ax.text(-0.026, -0.030, "0", ha="center", va="center", fontsize=F_NOTE, color=GREY)

def reading(x, y, name, cue):
    ax.text(x, y, name, ha="center", va="center", fontsize=F_LAB, color=INK)
    ax.text(x, y - 0.072, cue, ha="center", va="center", fontsize=F_CUE, color="#3d3d3d")

ax.plot([0.128], [0.058], marker="o", ms=3.8, mfc="white", mec=NAVY, mew=1.1, zorder=6)
ax.annotate("indifferent", xy=(0.146, 0.072), xytext=(0.330, 0.118),
            ha="center", va="center", fontsize=F_LAB, color=INK,
            arrowprops=dict(arrowstyle="-", lw=0.7, color=FADE, shrinkA=6, shrinkB=3))
ax.text(0.330, 0.044, "neither slope separates", ha="center", va="center",
        fontsize=F_CUE, color="#3d3d3d")

reading(0.320, 0.800, "must-be", "a failure costs, praise does not pay")
reading(0.640, 0.300, "attractive", "praise pays, a failure barely costs")

ax.plot([0.660], [0.660], marker="o", ms=4.2, color=NAVY, zorder=6)
ax.plot([0.660, 0.660], [0.643, 0.560], lw=0.7, color=NAVY, zorder=5)
ax.text(0.660, 0.528, "performance", ha="center", va="center", fontsize=F_LAB, color=INK)
ax.text(0.660, 0.452, "praise and penalty, equal in size", ha="center", va="center",
        fontsize=F_CUE, color="#3d3d3d")

base = r"D:\BaiduSyncdisk\成都理工大学重要文件夹\2026年论文\Steam_Research\Paper_B_Attribute_Kano\manuscript\figures\Fig3_type_plane"
fig.savefig(base + ".png", dpi=400, facecolor="white", bbox_inches="tight", pad_inches=0.05)
fig.savefig(base + ".pdf", facecolor="white", bbox_inches="tight", pad_inches=0.05)
print("saved")