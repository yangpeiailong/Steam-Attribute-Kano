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
CSV = BASE / "analysis" / "robustness_v01" / "robustness_master_wide.csv"
OUT = BASE / "manuscript" / "figures" / "Fig7_specification_curve.png"

specs = []
with open(CSV, encoding="utf-8-sig") as f:
    for r in csv.DictReader(f):
        block = r["block"]
        sub = r["subset"]
        if "品类" in block:
            sample = "genre"
        elif "季度" in block:
            sample = "quarter"
        elif "长度" in block:
            sample = "length"
        elif "加权" in block:
            sample = "weighted"
        else:
            sample = "main"
        fe = "FE" if "有FE" in sub else "noFE"
        if "旧集合" in sub:
            aset = "old"
        elif "新集合" in sub:
            aset = "new"
        elif "最终集合" in sub:
            aset = "final"
        else:
            aset = "final"
        lang = r["language_group"]
        specs.append(dict(coef=float(r["mb_fail_coef"]),
                          lo=(float(r["mb_fail_lo"]) if r["mb_fail_lo"] else None),
                          hi=(float(r["mb_fail_hi"]) if r["mb_fail_hi"] else None),
                          sample=sample, fe=fe,
                          aset=aset, lang=lang, block=block, sub=sub,
                          main=(block == "规格 S4" and sub.startswith("有FE/最终集合")
                                and lang == "all")))

# order: main sample first? standard = sort by estimate
specs.sort(key=lambda d: d["coef"])
n = len(specs)
xs = list(range(n))

ROWS = [
    ("Sample", [("main", "main 100k"), ("weighted", "design-weighted"),
                ("genre", "genre subset"), ("quarter", "quarter subset"),
                ("length", "reviews $\\geq$ 10 characters")]),
    ("Fixed effects", [("FE", "game fixed effects"), ("noFE", "none")]),
    ("Must-be set", [("old", "old set {A05, A06, A07, A08, A11}"),
                     ("new", "new set {A06, A08, A12, A14}"),
                     ("final", "final set {A06, A12, A14}")]),
    ("Language", [("all", "pooled"), ("english", "English"),
                  ("schinese", "Simplified Chinese")]),
]

row_y = []
y = 0
row_of = {}
for name, levels in ROWS:
    y -= 0.9  # group gap
    for key, lbl in levels:
        y -= 0.85
        row_y.append((y, lbl, key, name))
        row_of[(name, key)] = y

fig = plt.figure(figsize=(6.9, 5.3))
gs = fig.add_gridspec(2, 1, height_ratios=[1.0, 1.45], hspace=0.02)
ax = fig.add_subplot(gs[0])
ax2 = fig.add_subplot(gs[1], sharex=ax)

main_idx = [i for i, d in enumerate(specs) if d["main"]][0]
ax.axhline(0, color="#9A9A9A", lw=0.7)
for i, d in enumerate(specs):
    if d["lo"] is None:
        ax.plot(i, d["coef"], "s", ms=2.4, mfc="white", mec="#8C8C8C", mew=0.6, zorder=3)
        continue
    sig = not (d["lo"] <= 0 <= d["hi"])
    col = "#2F4B5C" if sig else "#B9B9B9"
    ax.plot([i, i], [d["lo"], d["hi"]], color=col, lw=1.1, solid_capstyle="butt", zorder=2)
    ax.plot(i, d["coef"], "o", ms=2.6, mfc=col, mec=col, zorder=3)
ax.plot([main_idx, main_idx], [specs[main_idx]["lo"], specs[main_idx]["hi"]],
        color="#C08A1E", lw=2.0, solid_capstyle="butt", zorder=4)
ax.plot(main_idx, specs[main_idx]["coef"], "o", ms=5.2, mfc="#C08A1E", mec="#1A1A1A",
        mew=0.8, zorder=5)
ax.annotate("main specification\n$\\hat{\\beta}^{C}$ = %.2f" % specs[main_idx]["coef"],
            xy=(main_idx, specs[main_idx]["coef"]),
            xytext=(main_idx - 15.0, specs[main_idx]["coef"] + 2.95),
            fontsize=6.4, color="#8A6412", ha="left", va="center",
            arrowprops=dict(arrowstyle="-", color="#8A6412", lw=0.6,
                            shrinkA=0, shrinkB=3))
ax.set_ylabel("must-be failure\n$\\hat{\\beta}$ (log-odds)", fontsize=7.6)
ax.tick_params(axis="x", labelbottom=False, length=0)
ax.tick_params(axis="y", labelsize=7.0, length=2.5, color="#8C8C8C")
ax.set_xlim(-1.2, n + 0.2)

# descriptor matrix
for i, d in enumerate(specs):
    for name, _ in ROWS:
        yy = row_of[(name, d[{"Sample": "sample", "Fixed effects": "fe",
                              "Must-be set": "aset", "Language": "lang"}[name]])]
        ax2.plot(i, yy, "o", ms=2.2, mfc="#5C7180", mec="none", zorder=3)
ax2.axvline(main_idx, color="#C08A1E", lw=0.9, ls=(0, (3, 2)), zorder=1)

ax2.set_yticks([r[0] for r in row_y])
ax2.set_yticklabels([r[1] for r in row_y], fontsize=6.4)
ax2.set_ylim(min(r[0] for r in row_y) - 0.9, max(r[0] for r in row_y) + 0.7)
ax2.set_xlim(-1.2, n + 0.2)
ax2.set_xticks([])
for s in ("top", "right", "bottom"):
    ax2.spines[s].set_visible(False)
ax2.spines["left"].set_color("#8C8C8C")
ax2.spines["left"].set_linewidth(0.7)
ax2.tick_params(axis="y", length=0)
ax2.set_xlabel("specifications, ordered by the estimated must-be failure coefficient",
               fontsize=7.2, labelpad=6)


for a in (ax, ax2):
    for s in ("top", "right"):
        a.spines[s].set_visible(False)
    for s in ("left",):
        a.spines[s].set_color("#8C8C8C")
        a.spines[s].set_linewidth(0.7)
ax.spines["bottom"].set_visible(False)

handles = [
    Line2D([], [], linestyle="none", marker="o", ms=5.0, mfc="#C08A1E", mec="#1A1A1A",
           mew=0.8, label="main specification"),
    Line2D([], [], color="#2F4B5C", lw=1.2, label="95% interval excludes zero"),
    Line2D([], [], color="#B9B9B9", lw=1.2, label="95% interval includes zero"),
    Line2D([], [], linestyle="none", marker="s", ms=4.2, mfc="white", mec="#8C8C8C",
           mew=0.7, label="design-weighted, point estimate only"),
]
ax.legend(handles=handles, loc="lower right", fontsize=6.3, frameon=False,
          handletextpad=0.6, borderaxespad=0.2, labelspacing=0.35)

fig.subplots_adjust(left=0.235, right=0.99, top=0.985, bottom=0.075)
fig.savefig(OUT, bbox_inches="tight", facecolor="white")
fig.savefig(OUT.with_suffix(".pdf"), bbox_inches="tight", facecolor="white")
print(OUT, "n =", n, "main idx", main_idx,
      "range", round(min(d["coef"] for d in specs), 2), round(max(d["coef"] for d in specs), 2))


