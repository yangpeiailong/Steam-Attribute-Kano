# -*- coding: utf-8 -*-
"""Figure 1 for Paper B: four progressive levels of attribute-based review analysis (plain wording)."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle

plt.rcParams["font.family"] = "Times New Roman"
plt.rcParams["pdf.fonttype"] = 42

OUT = Path(r"D:\BaiduSyncdisk\成都理工大学重要文件夹\2026年论文\Steam_Research\Paper_B_Attribute_Kano\manuscript\figures")
OUT.mkdir(parents=True, exist_ok=True)

INK = "#1A1A1A"
LINE = "#5A5A5A"
DASH = "#9A9A9A"
ACCENT = "#2E5A6B"
LIGHT = "#F4F4F4"
WARM = "#FBF7EE"

W, Hh = 9.95, 6.05
fig, ax = plt.subplots(figsize=(W, Hh))
ax.set_xlim(0, W)
ax.set_ylim(1.57, 7.62)
ax.axis("off")

X_LAB0 = 0.16
X_ARROW0, X_ARROW1 = 2.26, 2.84
COL = [(2.94, 5.30), (5.30, 7.70), (7.70, 9.72)]
c1, c2, c3 = COL
Y_TOP, Y_BOT = 6.52, 2.32
N = 4
HROW = (Y_TOP - Y_BOT) / N
yc = [Y_TOP - HROW * (i + 0.5) for i in range(N)]

# ---------------- review quotation ----------------
ax.add_patch(FancyBboxPatch((0.16, 6.92), 6.16, 0.56,
                            boxstyle="round,pad=0.015,rounding_size=0.04",
                            linewidth=0.9, edgecolor=LINE, facecolor=WARM))
ax.text(0.32, 7.26, "“Such a beautiful and fun game, amazing combat, and relatable characters.",
        fontsize=11.6, color=INK, va="center")
ax.text(0.32, 7.02, "Only issue is the game seems to freeze up my PC if I have been playing for a while.”",
        fontsize=11.6, color=INK, va="center")

# ---------------- header ----------------
for (x0, x1), h in zip(COL, ["Which attribute?", "Can praise compensate?", "Why does it hurt?"]):
    ax.text((x0 + x1) / 2, 6.70, h, ha="center", va="center", fontsize=14.5, color=INK)

for x in [c1[0], c2[0], c3[0], c3[1]]:
    ax.plot([x, x], [Y_TOP, Y_BOT], ls=(0, (4, 3)), lw=0.8, color=DASH)
for i in range(N + 1):
    y = Y_TOP - HROW * i
    ax.plot([c1[0], c3[1]], [y, y], ls=(0, (4, 3)), lw=0.8, color=DASH)

# ---------------- level labels + arrows ----------------
levels = [
    ("Level 1", "Overall rating only"),
    ("Level 2", "Sentiment and\ntopic mining"),
    ("Level 3", "Configurational\nanalysis"),
    ("Level 4", "Attribute typology and\nnoncompensation (this study)"),
]
for (lab, desc), y in zip(levels, yc):
    ax.text(X_LAB0, y + 0.22, lab, fontsize=15.5, fontweight="bold", color=INK, va="center")
    ax.text(X_LAB0, y - 0.21, desc, fontsize=11.4, color=INK, va="center", linespacing=1.28)
    ax.annotate("", xy=(X_ARROW1, y), xytext=(X_ARROW0, y),
                arrowprops=dict(arrowstyle="-|>", color=ACCENT, lw=2.4,
                                mutation_scale=17, shrinkA=0, shrinkB=0))

# ---------------- cells ----------------
def cell(col, y, main, sub=None, italic=False):
    x0, x1 = col
    ax.text((x0 + x1) / 2, y + (0.18 if sub else 0), main, ha="center", va="center",
            fontsize=12.4, color=INK, style="italic" if italic else "normal", linespacing=1.2)
    if sub:
        ax.text((x0 + x1) / 2, y - 0.22, sub, ha="center", va="center",
                fontsize=10.6, color="#3A3A3A", linespacing=1.25)

def bullets(col, y, items, gap=0.36, size=11.2):
    x0, _ = col
    top = y + gap * (len(items) - 1) / 2
    for k, it in enumerate(items):
        yy = top - gap * k
        ax.plot([x0 + 0.14], [yy], marker="s", ms=4.0, color=INK)
        ax.text(x0 + 0.30, yy, it, fontsize=size, color=INK, va="center", linespacing=1.2)

cell(c1, yc[0], "None", "one overall verdict", italic=True)
cell(c2, yc[0], "Assumed", "praise cancels blame\none-for-one", italic=True)
cell(c3, yc[0], "None", italic=True)

cell(c1, yc[1], "Praise or blame,\nper mention", "what was liked or disliked")
cell(c2, yc[1], "Assumed", "every mention counts alike", italic=True)
cell(c3, yc[1], "None", italic=True)

cell(c1, yc[2], "Attributes that\nappear together", "which ones go together")
cell(c2, yc[2], "Not identified", "a pattern, not a price", italic=True)
cell(c3, yc[2], "None", italic=True)

# highlight row 4
ax.add_patch(Rectangle((c1[0], Y_BOT), c3[1] - c1[0], HROW,
                       facecolor=LIGHT, edgecolor="none", zorder=0))
ax.add_patch(Rectangle((c1[0], Y_BOT + HROW - 0.04), c3[1] - c1[0], 0.04,
                       facecolor=ACCENT, edgecolor="none", zorder=1))

bullets(c1, yc[3], ["Penalty vs. reward,\none model", "Types from asymmetry,\nnot priors"],
        gap=0.38, size=11.0)
xmid = (c2[0] + c2[1]) / 2
ax.text(xmid, yc[3] + 0.24, "Estimated", ha="center", va="center", fontsize=12.4, color=INK)
ax.text(xmid, yc[3] - 0.04, "failing costs ≈ 15 pp", ha="center", va="center",
        fontsize=10.6, color="#3A3A3A")
ax.text(xmid, yc[3] - 0.32, "praise works as before", ha="center", va="center",
        fontsize=10.6, color=ACCENT, style="italic")
bullets(c3, yc[3], ["Fixed-level drop", "Extra negatives\nadd less"], gap=0.40, size=11.0)

# ---------------- bottom questions ----------------
YQ = 1.93
qs = ["How was\nit rated?", "What was praised\nor blamed?",
      "Which attributes\ngo together?", "Can praise buy\nback a failure?"]
xs = [3.30, 5.30, 7.30, 9.05]
for q, x in zip(qs, xs):
    ax.text(x, YQ, q, ha="center", va="center", fontsize=10.8, color=INK, linespacing=1.25)
for x in [4.32, 6.32, 8.20]:
    ax.annotate("", xy=(x + 0.16, YQ), xytext=(x - 0.16, YQ),
                arrowprops=dict(arrowstyle="-|>", color="#4A4A4A", lw=1.5,
                                mutation_scale=11, shrinkA=0, shrinkB=0))

fig.subplots_adjust(left=0.004, right=0.996, top=0.994, bottom=0.006)
png = OUT / "Fig1_four_levels.png"
pdf = OUT / "Fig1_four_levels.pdf"
fig.savefig(png, dpi=400, facecolor="white", bbox_inches="tight", pad_inches=0.03)
fig.savefig(pdf, facecolor="white", bbox_inches="tight", pad_inches=0.03)
print("saved", png)