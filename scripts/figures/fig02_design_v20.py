# -*- coding: utf-8 -*-
"""Figure 2 v20: band titles aligned with the renamed Section 3 headings."""
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import (FancyBboxPatch, Rectangle, Circle, Polygon,
                                Ellipse, PathPatch)
from matplotlib.path import Path as MPath

plt.rcParams["font.family"] = "Times New Roman"
plt.rcParams["pdf.fonttype"] = 42

OUT = Path(r"D:\BaiduSyncdisk\成都理工大学重要文件夹\2026年论文\Steam_Research\Paper_B_Attribute_Kano\manuscript\figures")
LOGO = plt.imread(OUT / "deepseek_logo.png")

INK, SOFT, FADE = "#1A1A1A", "#4D4D4D", "#8C8C8C"
BLUE, GREEN, AMBER = "#2E5E8C", "#3E8E6E", "#C08A1E"
B_TINT, G_TINT, A_TINT = "#E8F0F7", "#E4F0E9", "#FAF0D8"
EDGE = "#9A9A9A"

W = 11.20
BAND_H, GAP = 1.62, 0.16
TOP_M, BOT_M = 0.24, 0.24
H = TOP_M + BOT_M + 6 * BAND_H + 5 * GAP
FW = 6.40
fig, ax = plt.subplots(figsize=(FW, FW * H / W))
ax.set_xlim(0, W)
ax.set_ylim(0, H)
ax.axis("off")

F_STAGE, F_CAP, F_SUB, F_ARR, F_NOTE, F_EQ = 7.9, 6.1, 5.5, 5.3, 5.2, 6.5


def band(y0, y1, title):
    ax.add_patch(FancyBboxPatch((0.15, y0), 10.00, y1 - y0,
                                boxstyle="round,pad=0.0,rounding_size=0.06",
                                facecolor="white", edgecolor=INK, lw=0.9,
                                linestyle=(0, (4.5, 2.4))))
    tw = len(title) * 0.085 + 0.32
    ax.add_patch(Rectangle((0.52, y1 - 0.093), tw, 0.186, facecolor="white",
                           edgecolor="none", zorder=3))
    ax.text(0.52 + tw / 2, y1, title, ha="center", va="center",
            fontsize=F_STAGE, fontweight="bold", color=INK, zorder=4)


def cap(x, y, l1, l2=None, l3=None, dy=0.155):
    ax.text(x, y, l1, ha="center", va="top", fontsize=F_CAP,
            fontweight="bold", color=INK)
    yy = y - dy
    if l2:
        ax.text(x, yy, l2, ha="center", va="top", fontsize=F_SUB, color=SOFT)
        yy -= dy
    if l3:
        ax.text(x, yy, l3, ha="center", va="top", fontsize=F_NOTE, color=FADE,
                style="italic")


def arrow(x0, x1, y, label=None, color=INK, lw=0.9, dy=0.08):
    ax.annotate("", xy=(x1, y), xytext=(x0, y),
                arrowprops=dict(arrowstyle="-|>", color=color, lw=lw,
                                mutation_scale=9, shrinkA=0, shrinkB=0))
    if label:
        ax.text((x0 + x1) / 2, y + dy, label, ha="center", va="bottom",
                fontsize=F_ARR, color=SOFT, style="italic", linespacing=1.25)


def side(y0, y1, top, bottom, color=GREEN, tint=G_TINT):
    ax.add_patch(FancyBboxPatch((10.22, y0 + 0.16), 0.80, y1 - y0 - 0.32,
                                boxstyle="round,pad=0.0,rounding_size=0.05",
                                facecolor=tint, edgecolor=color, lw=0.8,
                                linestyle=(0, (2.5, 2))))
    ym = (y0 + y1) / 2
    ax.text(10.62, ym + 0.09, top, ha="center", va="center", fontsize=F_NOTE, color=SOFT)
    ax.text(10.62, ym - 0.09, bottom, ha="center", va="center", fontsize=F_CAP,
            fontweight="bold", color=INK, linespacing=1.15)


# ------------------------------------------------------------------ icons
def ic_bubble(x, y, s=1.0, c=BLUE):
    ax.add_patch(FancyBboxPatch((x - 0.30 * s, y - 0.17 * s), 0.60 * s, 0.40 * s,
                                boxstyle="round,pad=0.0,rounding_size=0.06",
                                facecolor=B_TINT, edgecolor=c, lw=1.1))
    ax.add_patch(Polygon([[x - 0.13 * s, y - 0.175 * s], [x - 0.01 * s, y - 0.175 * s],
                          [x - 0.15 * s, y - 0.31 * s]], closed=True,
                         facecolor=B_TINT, edgecolor=c, lw=1.1))
    ax.add_patch(Polygon([[x - 0.135 * s, y - 0.155 * s], [x - 0.03 * s, y - 0.155 * s],
                          [x - 0.13 * s, y - 0.27 * s]], closed=True,
                         facecolor=B_TINT, edgecolor="none"))
    for k in range(3):
        yy = y + 0.14 * s - k * 0.09 * s
        ax.plot([x - 0.21 * s, x + (0.20 if k < 2 else 0.02) * s], [yy, yy],
                color=c, lw=0.8)


def ic_grid(x, y, s=1.0, c=BLUE):
    dx, dy = 0.185 * s, 0.185 * s
    for r in range(2):
        for k in range(3):
            xx = x - dx + k * dx
            yy = y + 0.09 * s - r * dy
            ax.add_patch(FancyBboxPatch((xx - 0.062 * s, yy - 0.062 * s),
                                        0.124 * s, 0.124 * s,
                                        boxstyle="round,pad=0.0,rounding_size=0.015",
                                        facecolor=B_TINT if (r + k) % 2 else "white",
                                        edgecolor=c, lw=0.85))


def ic_layers(x, y, s=1.0, c=BLUE):
    for k in range(3):
        off = k * 0.05 * s
        ax.add_patch(FancyBboxPatch((x - 0.28 * s + off, y - 0.20 * s + off),
                                    0.46 * s, 0.26 * s,
                                    boxstyle="round,pad=0.0,rounding_size=0.03",
                                    facecolor="white" if k else B_TINT,
                                    edgecolor=c, lw=0.9))


def ic_sheets(x, y, s=1.0, c=GREEN):
    for k in range(2):
        off = k * 0.06 * s
        ax.add_patch(Rectangle((x - 0.16 * s + off, y - 0.22 * s + off),
                               0.30 * s, 0.40 * s, facecolor="white",
                               edgecolor=c, lw=0.9))
    for k in range(3):
        yy = y + 0.04 * s - k * 0.08 * s
        ax.plot([x - 0.04 * s, x + 0.13 * s], [yy, yy], color=c, lw=0.55)


def ic_cluster(x, y, s=1.0, c=BLUE):
    rng = np.random.default_rng(3)
    centers = [(-0.17, 0.10), (0.05, 0.16), (0.18, -0.08), (-0.06, -0.14)]
    cols = [BLUE, GREEN, AMBER, BLUE]
    for (cx, cy), cc in zip(centers, cols):
        for _ in range(5):
            px = x + (cx + rng.uniform(-0.07, 0.07)) * s
            py = y + (cy + rng.uniform(-0.07, 0.07)) * s
            ax.add_patch(Circle((px, py), 0.017 * s, facecolor=cc, edgecolor="none"))
    ax.add_patch(Circle((x + 0.05 * s, y + 0.02 * s), 0.30 * s, facecolor="none",
                        edgecolor=c, lw=0.6, ls=(0, (2, 2))))


def ic_people(x, y, s=1.0, c=GREEN):
    for dx in (-0.115, 0.115):
        ax.add_patch(Circle((x + dx * s, y + 0.13 * s), 0.072 * s,
                            facecolor=G_TINT, edgecolor=c, lw=0.9))
        ax.add_patch(FancyBboxPatch((x + dx * s - 0.085 * s, y - 0.24 * s),
                                    0.17 * s, 0.26 * s,
                                    boxstyle="round,pad=0.0,rounding_size=0.06",
                                    facecolor=G_TINT, edgecolor=c, lw=0.9))


def ic_flag(x, y, s=1.0, c=AMBER):
    ax.plot([x - 0.12 * s, x - 0.12 * s], [y - 0.26 * s, y + 0.26 * s], color=c, lw=1.3)
    ax.add_patch(Polygon([[x - 0.12 * s, y + 0.26 * s], [x + 0.27 * s, y + 0.15 * s],
                          [x - 0.12 * s, y + 0.04 * s]], closed=True,
                         facecolor=A_TINT, edgecolor=c, lw=1.0))


def ic_shield(x, y, s=1.0, c=GREEN):
    ax.add_patch(Polygon([[x, y + 0.26 * s], [x + 0.21 * s, y + 0.16 * s],
                          [x + 0.21 * s, y - 0.06 * s], [x, y - 0.28 * s],
                          [x - 0.21 * s, y - 0.06 * s], [x - 0.21 * s, y + 0.16 * s]],
                         closed=True, facecolor=G_TINT, edgecolor=c, lw=1.0))
    ax.plot([x - 0.09 * s, x - 0.02 * s, x + 0.10 * s],
            [y + 0.02 * s, y - 0.08 * s, y + 0.09 * s], color=c, lw=1.4,
            solid_capstyle="round")


def ic_scatter(x, y, s=1.0, c=BLUE):
    ax.plot([x - 0.30 * s, x + 0.32 * s], [y - 0.16 * s, y - 0.16 * s], color=INK, lw=0.7)
    ax.plot([x - 0.30 * s, x - 0.30 * s], [y - 0.16 * s, y + 0.24 * s], color=INK, lw=0.7)
    ax.plot([x - 0.26 * s, x + 0.26 * s], [y - 0.13 * s, y + 0.16 * s],
            color=FADE, lw=0.7, ls=(0, (2.5, 2)))
    rng = np.random.default_rng(11)
    for _ in range(7):
        px = x + rng.uniform(-0.20, 0.22) * s
        base = y - 0.13 * s + (px - (x - 0.26 * s)) / (0.52 * s) * 0.29 * s
        ax.add_patch(Circle((px, base + rng.uniform(-0.08, 0.08) * s), 0.017 * s,
                            facecolor=c, edgecolor="none"))
    ax.text(x - 0.30 * s, y - 0.24 * s, "cost", fontsize=5.0, color=SOFT,
            style="italic", ha="left", va="top")
    ax.text(x + 0.32 * s, y - 0.24 * s, "reward", fontsize=5.0, color=SOFT,
            style="italic", ha="right", va="top")


def ic_tfidf(x, y, s=1.0, c=BLUE):
    ax.add_patch(Rectangle((x - 0.17 * s, y - 0.22 * s), 0.34 * s, 0.44 * s,
                           facecolor="white", edgecolor=c, lw=0.9))
    for k, hh in enumerate((0.10, 0.22, 0.15)):
        ax.add_patch(Rectangle((x - 0.11 * s + k * 0.08 * s, y - 0.16 * s),
                               0.045 * s, hh * s, facecolor=B_TINT, edgecolor=c, lw=0.6))


def ic_nn(x, y, s=1.0, c=BLUE):
    """miniature encoder: three layers of nodes with dense connections."""
    layers = [(x - 0.22 * s, 3), (x, 4), (x + 0.22 * s, 3)]
    pos = []
    for lx, n in layers:
        col = [(lx, y + (i - (n - 1) / 2) * 0.085 * s) for i in range(n)]
        pos.append(col)
    for a, b in zip(pos[:-1], pos[1:]):
        for (xa, ya) in a:
            for (xb, yb) in b:
                ax.plot([xa, xb], [ya, yb], color=c, lw=0.22, alpha=0.55)
    for col in pos:
        for (px, py) in col:
            ax.add_patch(Circle((px, py), 0.024 * s, facecolor="white",
                                edgecolor=c, lw=0.8, zorder=3))


def ic_whale(x, y, s=1.0, c="#1B4F8A"):
    """whale silhouette: body with a curved back, fluke, eye and spout."""
    verts = [(x - 0.26 * s, y - 0.06 * s),
             (x - 0.30 * s, y + 0.06 * s), (x - 0.16 * s, y + 0.14 * s),
             (x - 0.02 * s, y + 0.15 * s),
             (x + 0.06 * s, y + 0.15 * s), (x + 0.14 * s, y + 0.10 * s),
             (x + 0.18 * s, y + 0.05 * s),
             (x + 0.20 * s, y - 0.02 * s), (x + 0.12 * s, y - 0.09 * s),
             (x + 0.02 * s, y - 0.13 * s),
             (x - 0.10 * s, y - 0.14 * s), (x - 0.22 * s, y - 0.12 * s),
             (x - 0.26 * s, y - 0.06 * s)]
    codes = [MPath.MOVETO] + [MPath.CURVE3] * (len(verts) - 1)
    ax.add_patch(PathPatch(MPath(verts, codes), facecolor=B_TINT,
                           edgecolor=c, lw=1.1, joinstyle="round"))
    ax.add_patch(Polygon([[x + 0.17 * s, y + 0.06 * s], [x + 0.31 * s, y + 0.14 * s],
                          [x + 0.28 * s, y + 0.01 * s]], closed=True,
                         facecolor=B_TINT, edgecolor=c, lw=1.0))
    ax.add_patch(Polygon([[x + 0.17 * s, y - 0.02 * s], [x + 0.29 * s, y - 0.12 * s],
                          [x + 0.25 * s, y - 0.00 * s]], closed=True,
                         facecolor=B_TINT, edgecolor=c, lw=1.0))
    ax.add_patch(Circle((x - 0.16 * s, y + 0.03 * s), 0.016 * s, facecolor=c, edgecolor="none"))
    ax.plot([x - 0.22 * s, x - 0.26 * s], [y + 0.16 * s, y + 0.26 * s], color=c, lw=0.9)
    ax.plot([x - 0.16 * s, x - 0.15 * s], [y + 0.16 * s, y + 0.27 * s], color=c, lw=0.9)


def ic_medal(x, y, s=1.0, c=AMBER):
    ax.add_patch(Polygon([[x - 0.13 * s, y + 0.30 * s], [x - 0.03 * s, y + 0.30 * s],
                          [x + 0.01 * s, y + 0.06 * s], [x - 0.09 * s, y + 0.06 * s]],
                         closed=True, facecolor=A_TINT, edgecolor=c, lw=0.7))
    ax.add_patch(Polygon([[x + 0.13 * s, y + 0.30 * s], [x + 0.03 * s, y + 0.30 * s],
                          [x - 0.01 * s, y + 0.06 * s], [x + 0.09 * s, y + 0.06 * s]],
                         closed=True, facecolor=A_TINT, edgecolor=c, lw=0.7))
    ax.add_patch(Circle((x, y - 0.06 * s), 0.17 * s, facecolor="white", edgecolor=c, lw=1.1))
    star = []
    for k in range(10):
        ang = np.pi / 2 + k * np.pi / 5
        r = 0.095 if k % 2 == 0 else 0.042
        star.append((x + r * s * np.cos(ang), y - 0.06 * s + r * s * np.sin(ang)))
    ax.add_patch(Polygon(star, closed=True, facecolor=c, edgecolor="none"))


def ic_table(x, y, s=1.0, c=BLUE, rows=2, cols=5):
    x0, y0 = x - 0.34 * s, y - 0.20 * s
    w, h = 0.68 * s, 0.40 * s
    ax.add_patch(Rectangle((x0, y0), w, h, facecolor="white", edgecolor=c, lw=0.8))
    ax.add_patch(Rectangle((x0, y0 + h / 2), w, h / 2, facecolor=B_TINT, edgecolor=c, lw=0.6))
    for k in range(1, cols):
        ax.plot([x0 + k * w / cols] * 2, [y0, y0 + h], color=c, lw=0.45)
    ax.plot([x0, x0 + w], [y0 + h / 2] * 2, color=c, lw=0.45)


# ===================================================== 1 data
Y1 = H - TOP_M
Y0 = Y1 - BAND_H
band(Y0, Y1, "Data and the unit of analysis")
ym = Y0 + 0.88
ic_bubble(0.80, ym + 0.06)
cap(0.80, ym - 0.36, "Steam reviews", "two languages, one vote")
arrow(1.22, 2.14, ym, "one row\nper review")
ic_grid(2.56, ym + 0.08)
cap(2.56, ym - 0.36, "Cells", "game × quarter × language")
arrow(2.96, 3.88, ym, "draw\nwithin cell")
ic_layers(4.30, ym + 0.04)
cap(4.30, ym - 0.36, "Sample", "same share as the cell")
arrow(4.70, 5.42, ym, "weighted")
ax.add_patch(FancyBboxPatch((5.46, ym - 0.56), 4.44, 1.14,
                            boxstyle="round,pad=0.0,rounding_size=0.05",
                            facecolor=B_TINT, edgecolor=BLUE, lw=0.9))
ax.text(5.58, ym + 0.42, "one row of the analysis file", ha="left", va="center",
        fontsize=F_NOTE, color=SOFT, style="italic")
ax.text(5.58, ym + 0.16, "text · vote · game · quarter · language", ha="left",
        va="center", fontsize=F_SUB, color=INK)
ax.text(5.58, ym - 0.10, "plus a weight: cell reviews ÷ reviews drawn", ha="left",
        va="center", fontsize=F_SUB, color=INK)
ax.text(5.58, ym - 0.36, "kept for every re-run, never dropped", ha="left",
        va="center", fontsize=F_NOTE, color=FADE, style="italic")
ic_table(9.28, ym + 0.02, s=0.92)
side(Y0, Y1, "unit", "the review")

# ===================================================== 2 attributes from text
Y1 = Y0 - GAP
Y0 = Y1 - BAND_H
band(Y0, Y1, "Reading attributes from review text")
ym = Y0 + 0.86
ic_sheets(0.78, ym + 0.04)
cap(0.78, ym - 0.38, "Sentences", "issue-bearing only")
arrow(1.20, 2.06, ym, "cluster")
ic_cluster(2.48, ym + 0.04)
cap(2.48, ym - 0.38, "BERTopic", "no names imposed")
arrow(2.90, 3.66, ym, "read each\ncluster")
ax.add_patch(FancyBboxPatch((3.70, ym - 0.58), 2.30, 1.18,
                            boxstyle="round,pad=0.0,rounding_size=0.05",
                            facecolor=A_TINT, edgecolor=AMBER, lw=0.9))
ax.text(3.82, ym + 0.46, "one word, two meanings", ha="left", va="center",
        fontsize=F_NOTE, color=SOFT, style="italic")
ax.text(3.82, ym + 0.20, "“bugs” = software faults", ha="left", va="center",
        fontsize=F_SUB, color=INK)
ax.text(3.82, ym - 0.04, "        → coded as A06", ha="left", va="center",
        fontsize=F_SUB, color=INK)
ax.text(3.82, ym - 0.28, "“bugs” = creatures in play", ha="left", va="center",
        fontsize=F_SUB, color=INK)
ax.text(3.82, ym - 0.50, "        → coded as A01", ha="left", va="center",
        fontsize=F_NOTE, color=SOFT)
arrow(6.06, 6.70, ym, "merge\nor split")
ax.add_patch(FancyBboxPatch((6.74, ym - 0.58), 3.16, 1.18,
                            boxstyle="round,pad=0.0,rounding_size=0.05",
                            facecolor="white", edgecolor=EDGE, lw=0.9))
ax.text(6.88, ym + 0.44, "named attributes", ha="left", va="center",
        fontsize=F_CAP, fontweight="bold", color=INK)
for i, name in enumerate(["world", "combat", "story", "bugs"]):
    cx = 6.88 + i * 0.76
    ax.add_patch(FancyBboxPatch((cx, ym + 0.10), 0.68, 0.20,
                                boxstyle="round,pad=0.0,rounding_size=0.03",
                                facecolor=B_TINT, edgecolor=BLUE, lw=0.6))
    ax.text(cx + 0.34, ym + 0.20, name, ha="center", va="center",
            fontsize=5.0, color=INK)
ax.text(6.88, ym - 0.14, "each with an inclusion rule", ha="left", va="center",
        fontsize=F_SUB, color=SOFT)
ax.text(6.88, ym - 0.34, "and a boundary against its", ha="left", va="center",
        fontsize=F_SUB, color=SOFT)
ax.text(6.88, ym - 0.52, "nearest neighbour", ha="left", va="center",
        fontsize=F_SUB, color=SOFT)
side(Y0, Y1, "output", "codebook")

# ===================================================== 3 choosing the labeller
Y1 = Y0 - GAP
Y0 = Y1 - BAND_H
band(Y0, Y1, "Labeller selection")
ym = Y0 + 0.80

ax.add_patch(FancyBboxPatch((0.40, ym - 0.44), 5.10, 0.88,
                            boxstyle="round,pad=0.0,rounding_size=0.04",
                            facecolor=B_TINT, edgecolor=BLUE, lw=0.7,
                            linestyle=(0, (3, 2))))
ax.text(0.50, ym + 0.54, "small models, trained on our human labels", ha="left",
        va="bottom", fontsize=F_NOTE, color=SOFT, style="italic")
for i, (name, kind, fs) in enumerate([("TF–IDF + LR", "tfidf", 5.6),
                                      ("BERT", "nn", 6.2),
                                      ("DeBERTa", "nn", 6.2)]):
    x = 0.52 + i * 1.66
    ax.add_patch(FancyBboxPatch((x, ym - 0.36), 1.56, 0.72,
                                boxstyle="round,pad=0.0,rounding_size=0.03",
                                facecolor="white", edgecolor=EDGE, lw=0.6))
    tw = 0.0126 * fs * len(name)
    g0 = x + max(0.10, (1.56 - (0.34 + tw)) / 2.0)
    if kind == "tfidf":
        ic_tfidf(g0, ym + 0.02, s=0.92)
    else:
        ic_nn(g0, ym + 0.02, s=0.98, c=BLUE if i == 1 else "#4A6FA5")
    ax.text(g0 + 0.34, ym + 0.01, name, ha="left", va="center", fontsize=fs, color=INK)

ax.add_patch(FancyBboxPatch((5.62, ym - 0.44), 1.92, 0.88,
                            boxstyle="round,pad=0.0,rounding_size=0.04",
                            facecolor=A_TINT, edgecolor=AMBER, lw=0.8,
                            linestyle=(0, (3, 2))))
ax.text(5.72, ym + 0.54, "large language model (LLM), prompted only", ha="left",
        va="bottom", fontsize=4.65, color=SOFT, style="italic")
ax.imshow(LOGO, extent=(5.76, 6.22, ym + 0.04, ym + 0.37), zorder=6,
          interpolation="lanczos", aspect="auto")
ax.text(6.32, ym + 0.18, "DeepSeek", ha="left", va="center", fontsize=5.9, color=INK)
for i, (tag, filled) in enumerate([("base", False), ("fs1", False), ("fs2", True)]):
    cx = 5.72 + i * 0.60
    ax.add_patch(FancyBboxPatch((cx, ym - 0.32), 0.54, 0.19,
                                boxstyle="round,pad=0.0,rounding_size=0.03",
                                facecolor=AMBER if filled else "white",
                                edgecolor=AMBER, lw=0.6))
    ax.text(cx + 0.27, ym - 0.225, tag, ha="center", va="center", fontsize=4.8,
            color="white" if filled else INK)
ax.text(5.72, ym - 0.58, "three prompt versions tried, best kept", ha="left", va="center",
        fontsize=F_NOTE, color=FADE, style="italic")

arrow(7.70, 8.06, ym, "scored", dy=0.10)
ic_medal(8.26, ym + 0.04, s=0.94)
ax.text(8.26, ym - 0.56, "one is kept", ha="center", va="center",
        fontsize=F_NOTE, color=FADE, style="italic")
arrow(8.58, 9.00, ym, "then every\nreview", dy=0.10)
ic_people(9.44, ym + 0.04, s=0.95)
cap(9.44, ym - 0.42, "Two coders", "1 in 10 re-read")
side(Y0, Y1, "output", "labels")

# ===================================================== 4 two numbers
Y1 = Y0 - GAP
Y0 = Y1 - BAND_H
band(Y0, Y1, "Praise and criticism slopes")
ym = Y0 + 0.86
ax.add_patch(FancyBboxPatch((0.38, ym - 0.54), 3.44, 1.10,
                            boxstyle="round,pad=0.0,rounding_size=0.05",
                            facecolor="white", edgecolor=BLUE, lw=1.0))
ax.text(2.10, ym + 0.32, "logit P(recommend) =", ha="center", va="center",
        fontsize=F_EQ, style="italic")
ax.text(2.10, ym - 0.01, "f(praise, complaint) + game + quarter",
        ha="center", va="center", fontsize=F_EQ, style="italic")
ax.text(2.10, ym - 0.36, "fitted once, every attribute read together",
        ha="center", va="center", fontsize=F_NOTE, color=SOFT, style="italic")
arrow(3.88, 4.94, ym, "two slopes")
ax.add_patch(FancyBboxPatch((4.98, ym - 0.42), 1.46, 0.92,
                            boxstyle="round,pad=0.0,rounding_size=0.05",
                            facecolor=B_TINT, edgecolor=BLUE, lw=0.9))
ax.plot([5.34, 5.34], [ym - 0.14, ym + 0.16], color=BLUE, lw=1.4)
ax.add_patch(Polygon([[5.27, ym + 0.18], [5.41, ym + 0.18], [5.34, ym + 0.30]],
                     closed=True, facecolor=BLUE, edgecolor="none"))
ax.text(5.52, ym + 0.14, "reward", ha="left", va="center", fontsize=F_SUB, color=INK)
ax.plot([5.34, 5.34], [ym - 0.12, ym - 0.26], color=AMBER, lw=1.4)
ax.add_patch(Polygon([[5.27, ym - 0.12], [5.41, ym - 0.12], [5.34, ym - 0.26]],
                     closed=True, facecolor=AMBER, edgecolor="none"))
ax.text(5.52, ym - 0.22, "penalty", ha="left", va="center", fontsize=F_SUB, color=INK)
arrow(6.50, 7.86, ym, "place")
ic_scatter(8.40, ym + 0.10, s=1.05)
cap(8.40, ym - 0.40, "Type read off, not imposed",
    "corner must-be, diagonal one-dimensional", "no type assigned by hand")
side(Y0, Y1, "output", "a type")

# ===================================================== 5 compensation
Y1 = Y0 - GAP
Y0 = Y1 - BAND_H
band(Y0, Y1, "Tests of non-compensation")
ym = Y0 + 0.86
ic_flag(0.74, ym + 0.04)
cap(0.74, ym - 0.38, "Failure flag", "1 when a must-be fails")
arrow(1.08, 1.58, ym, "into the\nmodel")
ax.add_patch(FancyBboxPatch((1.62, ym - 0.50), 3.46, 1.02,
                            boxstyle="round,pad=0.0,rounding_size=0.05",
                            facecolor="white", edgecolor=BLUE, lw=1.0))
ax.text(1.86, ym + 0.26, "adds", ha="left", va="center", fontsize=F_NOTE,
        color=SOFT, style="italic")
ax.text(2.24, ym + 0.26, "λ F + δ₁ F·praise + δ₂ F·complaint",
        ha="left", va="center", fontsize=F_EQ, style="italic")
ax.text(3.16, ym - 0.04, "λ what a failure costs", ha="center", va="center",
        fontsize=F_NOTE, color=SOFT)
ax.text(3.16, ym - 0.28, "δ how each slope moves once it fails", ha="center",
        va="center", fontsize=F_NOTE, color=SOFT)
arrow(5.12, 5.56, ym, "three", dy=0.10)
tx, tw = 5.62, 2.02
rows = [("", "reads"), ("H1", "λ < 0"), ("H2", "δ₁ = 0"), ("H3", "δ₂ > 0")]
rh, ty = 0.17, ym - 0.40
xs = [tx, tx + 0.46, tx + tw]
ax.text(tx + tw / 2, ym + 0.46, "what the tests read", ha="center", va="center",
        fontsize=F_CAP, fontweight="bold", color=INK)
for r, row in enumerate(rows):
    yy = ty + (len(rows) - r) * rh
    for c, cell in enumerate(row):
        ax.text((xs[c] + xs[c + 1]) / 2, yy - rh / 2, cell, ha="center", va="center",
                fontsize=F_SUB if r else F_NOTE, color=INK,
                style="italic" if r == 0 else "normal")
    ax.plot([tx, tx + tw], [yy, yy], color=EDGE, lw=0.5)
ax.plot([tx, tx + tw], [ty, ty], color=EDGE, lw=0.5)
for xv in xs[1:]:
    ax.plot([xv, xv], [ty, ty + len(rows) * rh], color=EDGE, lw=0.4)
ax.text(tx, ym - 0.58, "H1–H3 restated from Section 2", ha="left", va="top",
        fontsize=F_NOTE, color=FADE, style="italic")
ax.add_patch(FancyBboxPatch((7.86, ym - 0.60), 2.04, 1.20,
                            boxstyle="round,pad=0.0,rounding_size=0.05",
                            facecolor=A_TINT, edgecolor=AMBER, lw=0.9))
ax.text(7.98, ym + 0.44, "a must-be, in plain words", ha="left", va="center",
        fontsize=F_NOTE, color=SOFT, style="italic")
ax.text(7.98, ym + 0.18, "a complaint costs more", ha="left", va="center",
        fontsize=F_SUB, color=INK)
ax.text(7.98, ym - 0.04, "than the same amount", ha="left", va="center",
        fontsize=F_SUB, color=INK)
ax.text(7.98, ym - 0.26, "of praise buys", ha="left", va="center",
        fontsize=F_SUB, color=INK)
ax.text(7.98, ym - 0.48, "so the two do not cancel", ha="left", va="center",
        fontsize=F_NOTE, color=FADE, style="italic")
side(Y0, Y1, "output", "three tests")

# ===================================================== 6 checks
Y1 = Y0 - GAP
Y0 = Y1 - BAND_H
band(Y0, Y1, "Pre-specified robustness checks")
ym = Y0 + 0.86
ic_shield(0.76, ym + 0.04)
cap(0.76, ym - 0.38, "Pre-set", "written down first")
for i, (t1, t2) in enumerate([("design weights", "kept in every re-run"),
                              ("length floor", "very short reviews cut"),
                              ("quarters", "each one re-estimated"),
                              ("four genres", "each one re-estimated")]):
    x = 1.56 + i * 1.72
    ax.add_patch(FancyBboxPatch((x, ym - 0.40), 1.54, 0.86,
                                boxstyle="round,pad=0.0,rounding_size=0.04",
                                facecolor="white", edgecolor=EDGE, lw=0.7))
    ax.text(x + 0.77, ym + 0.16, t1, ha="center", va="center",
            fontsize=F_SUB, fontweight="bold", color=INK)
    ax.text(x + 0.77, ym - 0.14, t2, ha="center", va="center",
            fontsize=F_NOTE, color=SOFT)
ax.add_patch(FancyBboxPatch((8.42, ym - 0.58), 1.48, 1.16,
                            boxstyle="round,pad=0.0,rounding_size=0.05",
                            facecolor="white", edgecolor=INK, lw=0.8,
                            linestyle=(0, (3, 2))))
ax.text(8.52, ym + 0.44, "not claimed", ha="left", va="center", fontsize=F_NOTE,
        color=SOFT, style="italic")
ax.text(8.52, ym + 0.20, "no cell-level rate", ha="left", va="center",
        fontsize=F_NOTE, color=INK)
ax.text(8.52, ym - 0.02, "no reward where", ha="left", va="center",
        fontsize=F_NOTE, color=INK)
ax.text(8.52, ym - 0.22, "unreadable", ha="left", va="center",
        fontsize=F_NOTE, color=INK)
ax.text(8.52, ym - 0.44, "no ranking across languages", ha="left", va="center",
        fontsize=4.7, color=FADE, style="italic")
side(Y0, Y1, "output", "credible\nranges")

fig.subplots_adjust(left=0.004, right=0.996, top=0.996, bottom=0.004)
png = OUT / "Fig2_design_v20.png"
pdf = OUT / "Fig2_design_v20.pdf"
fig.savefig(png, dpi=600, facecolor="white", bbox_inches="tight", pad_inches=0.02)
fig.savefig(pdf, facecolor="white", bbox_inches="tight", pad_inches=0.02)
print("saved", png)









