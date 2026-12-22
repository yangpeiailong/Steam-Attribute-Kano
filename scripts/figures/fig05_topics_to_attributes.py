import csv, ast
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams["font.family"] = "Times New Roman"
plt.rcParams["pdf.fonttype"] = 42
plt.rcParams["savefig.dpi"] = 400

BASE = Path(r"D:\BaiduSyncdisk\成都理工大学重要文件夹\2026年论文\Steam_Research\Paper_B_Attribute_Kano")
REPO = Path(r"D:\BaiduSyncdisk\成都理工大学重要文件夹\2026年论文\Steam_Research\Steam-Attribute-Kano")
FIG = BASE / "manuscript" / "figures"
TINFO = REPO / "upstream" / "steam1_taxonomy" / "frozen_outputs" / "topic_info_v3.csv"

NAMES = {
    "A01": "Gameplay mechanics", "A02": "Content and exploration",
    "A03": "Narrative and characters", "A04": "Difficulty and progression",
    "A05": "Visuals and audio", "A06": "Technical defects",
    "A07": "Interface and onboarding", "A08": "Multiplayer and networking",
    "A09": "Price and value", "A10": "Performance",
    "A11": "Platform and device", "A12": "Mods and Workshop",
    "A13": "Privacy and accounts", "A14": "Community and moderation",
}

MAP = {
    0: "A12", 1: "A02", 2: "A09", 3: "A08", 4: "A03", 5: "A14", 6: "A04", 7: "A04",
    8: "A06", 9: "A01", 10: "A07", 11: "A06", 12: "A01", 13: "A01", 14: "A06", 15: "A02",
    16: "A01", 17: "A04", 18: "A11", 19: "A02", 20: "A07", 21: "A01", 22: "R", 23: "A11",
    24: "A11", 25: "A09", 26: "R", 27: "A05", 28: "R", 29: "A05", 30: "A09", 31: "A06",
    32: "A02", 33: "A11", 34: "A11", 35: "R", 36: "A10", 37: "A09", 38: "A02", 39: "A04",
    40: "A10", 41: "A02", 42: "A04", 43: "A04", 44: "A09", 45: "A10", 46: "A01", 47: "R",
    48: "R", 49: "R", 50: "A01", 51: "A06", 52: "R", 53: "R", 54: "A06", 55: "A02",
    56: "A10", 57: "A01", 58: "A07", 59: "R", 60: "A06", 61: "A05", 62: "A07", 63: "R",
    64: "R", 65: "A06", 66: "R", 67: "A02", 68: "A06", 69: "A04", 70: "A04", 71: "A13",
    72: "A04", 73: "A04", 74: "A14", 75: "A06", 76: "A10", 77: "A02", 78: "A02", 79: "A05",
    80: "R", 81: "A06", 82: "A01", 83: "A02", 84: "A06", 85: "A01", 86: "A09", 87: "R",
    88: "A09", 89: "A02", 90: "R", 91: "R", 92: "R", 93: "A11", 94: "A10", 95: "A06",
    96: "A02", 97: "A01", 98: "A07", 99: "A10", 100: "A11", 101: "A01",
}

rows = []
with open(TINFO, encoding="utf-8-sig") as f:
    for r in csv.DictReader(f):
        t = int(r["Topic"])
        if t < 0:
            continue
        try:
            terms = [x.strip() for x in ast.literal_eval(r["Representation"])]
        except Exception:
            terms = [x.strip() for x in r["Representation"].split(",")]
        rows.append(dict(topic_id=t, count=int(r["Count"]), terms=terms,
                         attribute=MAP.get(t, "R")))

print("topics", len(rows), "assigned", sum(1 for r in rows if r["attribute"] != "R"),
      "residual", sum(1 for r in rows if r["attribute"] == "R"))
tot = sum(r["count"] for r in rows)
for code in [f"A{i:02d}" for i in range(1, 15)] + ["R"]:
    rs = [r for r in rows if r["attribute"] == code]
    print(code, len(rs), sum(x["count"] for x in rs))

top = sorted(rows, key=lambda r: -r["count"])[:18]
COL = {"A01": "#2F4B5C", "A02": "#3F6478", "A03": "#4E7284", "A04": "#6E8B99",
       "A05": "#7FA0AC", "A06": "#8C3B36", "A07": "#9DB6C0", "A08": "#3E8E6E",
       "A09": "#C08A1E", "A10": "#A85B3C", "A11": "#7C8B57", "A12": "#8E7BA6",
       "A13": "#B0A08A", "A14": "#A66E86", "R": "#D2D2D2"}

fig = plt.figure(figsize=(6.9, 4.7))
gs = fig.add_gridspec(1, 2, width_ratios=[1.55, 1.0], wspace=0.60)
ax = fig.add_subplot(gs[0])
ypos = np.arange(len(top))[::-1]
for y, r in zip(ypos, top):
    ax.barh(y, r["count"], height=0.62, color=COL[r["attribute"]], edgecolor="none")
    ax.text(r["count"] + 14, y, ", ".join(r["terms"][:3]), va="center", fontsize=5.9,
            color="#3A3A3A")
ax.set_yticks(ypos)
ax.set_yticklabels([f"topic {r['topic_id']}" for r in top], fontsize=6.3)
ax.set_xlim(0, 2100)
ax.set_xlabel("reviews in the topic", fontsize=7.3, labelpad=3)
ax.set_title("(a) eighteen largest topics and their three leading terms",
             fontsize=7.5, pad=8, loc="left")
ax.tick_params(axis="x", labelsize=6.5, length=2.5, color="#8C8C8C")
ax.tick_params(axis="y", length=0)

ax2 = fig.add_subplot(gs[1])
codes = [f"A{i:02d}" for i in range(1, 15)] + ["R"]
mass = [sum(x["count"] for x in rows if x["attribute"] == c) for c in codes]
cnt = [sum(1 for x in rows if x["attribute"] == c) for c in codes]
yy = np.arange(len(codes))[::-1]
ax2.barh(yy, mass, height=0.6, color=[COL[c] for c in codes], edgecolor="none")
for y, m, c in zip(yy, mass, cnt):
    ax2.text(m + 25, y, str(c), va="center", fontsize=5.9, color="#3A3A3A")
ax2.set_yticks(yy)
ax2.set_yticklabels(["unassigned" if c == "R" else c for c in codes], fontsize=6.3)
ax2.set_xlim(0, 2300)
ax2.set_xlabel("reviews, all topics of the attribute", fontsize=7.3, labelpad=3)
ax2.set_title("(b) reviews per attribute; number of topics at right",
              fontsize=7.5, pad=8, loc="left")
ax2.tick_params(axis="x", labelsize=6.5, length=2.5, color="#8C8C8C")
ax2.tick_params(axis="y", length=0)

for a in (ax, ax2):
    for s in ("top", "right"):
        a.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        a.spines[s].set_color("#8C8C8C")
        a.spines[s].set_linewidth(0.7)
    a.grid(axis="x", color="#EFEFEF", lw=0.6)
    a.set_axisbelow(True)

fig.subplots_adjust(left=0.115, right=0.985, top=0.905, bottom=0.12)
out5 = FIG / "Fig5_topics_to_attributes.png"
fig.savefig(out5, bbox_inches="tight", facecolor="white")
fig.savefig(out5.with_suffix(".pdf"), bbox_inches="tight", facecolor="white")

with open(REPO / "results" / "figures" / "topic_attribute_map.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["topic_id", "count", "attribute", "attribute_name", "top_terms"])
    for r in sorted(rows, key=lambda r: -r["count"]):
        w.writerow([r["topic_id"], r["count"], r["attribute"],
                    NAMES.get(r["attribute"], "unassigned"), " | ".join(r["terms"][:8])])
print("saved", out5)
