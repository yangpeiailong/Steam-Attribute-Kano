import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import rcParams
import numpy as np

rcParams["font.family"] = "Times New Roman"
rcParams["mathtext.fontset"] = "stix"
rcParams["axes.unicode_minus"] = False
rcParams["pdf.fonttype"] = 42
rcParams["savefig.dpi"] = 400

OUT = r"D:\BaiduSyncdisk\成都理工大学重要文件夹\2026年论文\Steam_Research\Paper_B_Attribute_Kano\manuscript\figures\Fig4_sample_cascade.png"

stages = [
    ("Reviews collected", 6044790, "566 cells, 44 directories", 1.00),
    ("Inside the 90-day maturity window", 3717597, "550 of 564 panel cells usable", 0.615),
    ("Annotated for the 42 labels", 100000, "275 cells, 50,000 per language", 0.0165),
]

w = np.sqrt([s[1] for s in stages])
w = w / w.max()

fig, ax = plt.subplots(figsize=(7.0, 3.55))
ax.set_xlim(-0.02, 1.30)
ax.set_ylim(0.10, 3.20)

colors = ["#2F4B5C", "#4E7284", "#8FAAB5"]
ytop = 2.55
gap = 0.98
h = 0.60

for i, ((name, n, note, share), ww) in enumerate(zip(stages, w)):
    y = ytop - i * gap
    ax.barh(y, ww, height=h, color=colors[i], edgecolor="none", zorder=3)
    ax.text(-0.035, y + 0.02, name, ha="right", va="center", fontsize=8.6, color="#111111")
    ax.text(-0.035, y - 0.24, note, ha="right", va="center", fontsize=7.4, color="#5A5A5A")
    lab = f"{n:,}"
    if ww > 0.35:
        ax.text(ww - 0.012, y, lab, ha="right", va="center", fontsize=9.2,
                color="white", fontweight="bold", zorder=4)
    else:
        ax.text(ww + 0.014, y, lab, ha="left", va="center", fontsize=9.2,
                color="#111111", fontweight="bold", zorder=4)
    if i < len(stages) - 1:
        ax.plot([ww, ww], [y - h / 2, y - gap + h / 2], ls=(0, (2, 2)),
                lw=0.8, color="#9A9A9A", zorder=2)

y3 = ytop - 2 * gap

ax.text(w[2] + 0.195, y3 + 0.02,
        "one review in 37 of the matured corpus,\ndrawn at random inside each cell",
        ha="left", va="center", fontsize=7.4, color="#3B3B3B", linespacing=1.45)

ax.text(1.29, 3.02, "share of the crawl", ha="right", va="center",
        fontsize=7.2, color="#5A5A5A", style="italic")
for i, s in enumerate([1.00, 0.615, 0.0165]):
    y = ytop - i * gap
    txt = "100%" if i == 0 else (f"{s*100:.1f}%")
    ax.text(1.29, y, txt, ha="right", va="center", fontsize=8.0, color="#2F2F2F")

ax.axis("off")
fig.subplots_adjust(left=0.335, right=0.995, top=0.99, bottom=0.02)
fig.savefig(OUT, bbox_inches="tight", facecolor="white")
fig.savefig(OUT.replace(".png", ".pdf"), bbox_inches="tight", facecolor="white")
print(OUT)

