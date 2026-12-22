import csv, json, re, ast
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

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

KW = [
    ("A06", ["bug", "crash", "glitch", "broken", "error", "corrupt", "freeze", "softlock", "save", "fix"]),
    ("A10", ["fps", "stutter", "lag", "load", "loading", "optimiz", "frame", "ram", "gpu", "cpu", "memory"]),
    ("A08", ["multiplayer", "coop", "co-op", "online", "server", "matchmaking", "pvp", "lobby",
             "connection", "friends", "solo", "single player", "co-op"]),
    ("A12", ["mod", "workshop", "modding"]),
    ("A13", ["privacy", "account", "eula", "drm", "policy", "login", "launcher", "third party", "kernel"]),
    ("A14", ["community", "toxic", "ban", "report", "moderat", "harass", "cheater", "hacker"]),
    ("A09", ["price", "dlc", "monetiz", "microtransaction", "value", "money", "buy", "paid",
             "cost", "refund", "expensive", "worth"]),
    ("A07", ["interface", "ui", "control", "tutorial", "menu", "keybind", "camera", "hud",
             "navigat", "instruction", "explain", "onboard"]),
    ("A11", ["platform", "steam deck", "deck", "controller", "linux", "mac", "windows",
             "resolution", "ultrawide", "vr", "keyboard"]),
    ("A03", ["story", "narrative", "character", "dialogue", "plot", "writing", "voice",
             "lore", "ending", "protagonist", "npc"]),
    ("A04", ["difficult", "difficulty", "hard", "easy", "grind", "progress", "balance",
             "challeng", "pacing", "leveling", "xp", "death"]),
    ("A05", ["graphic", "visual", "art", "music", "sound", "soundtrack", "audio",
             "animation", "texture", "style", "aesthetic", "beautiful"]),
    ("A02", ["content", "map", "level", "quest", "explor", "world", "area", "dungeon",
             "collect", "discover", "loot", "mission"]),
    ("A01", ["combat", "fight", "boss", "weapon", "skill", "build", "craft", "gameplay",
             "mechanic", "stealth", "puzzle", "enemy", "class", "magic", "spell", "shoot"]),
]

def terms_of(rep):
    try:
        return [t.lower() for t in ast.literal_eval(rep)]
    except Exception:
        return [t.strip(" '[]\"").lower() for t in rep.split(",")]

rows = []
with open(TINFO, encoding="utf-8-sig") as f:
    for r in csv.DictReader(f):
        tid = int(r["Topic"])
        if tid < 0:
            continue
        terms = terms_of(r["Representation"])
        joined = " | ".join(terms)
        hits = {}
        for code, kws in KW:
            h = sum(1 for k in kws if k in joined)
            if h:
                hits[code] = h
        code = max(hits, key=hits.get) if hits else "residual"
        rows.append(dict(topic_id=tid, count=int(r["Count"]), terms=terms,
                         attribute=code, hits=hits.get(code, 0) if hits else 0))

tot = sum(r["count"] for r in rows)
by_attr = {}
for r in rows:
    by_attr.setdefault(r["attribute"], []).append(r)

print("topics", len(rows), "reviews", tot)
for code in [f"A{i:02d}" for i in range(1, 15)] + ["residual"]:
    rs = by_attr.get(code, [])
    print(code, NAMES.get(code, "residual"), "topics", len(rs), "reviews", sum(x["count"] for x in rs))

# ---------------- Fig 5 ----------------
top = sorted(rows, key=lambda r: -r["count"])[:18]
COL = {"A01": "#2F4B5C", "A02": "#3F6478", "A03": "#4E7284", "A04": "#6E8B99",
       "A05": "#7FA0AC", "A06": "#8C3B36", "A07": "#9DB6C0", "A08": "#3E8E6E",
       "A09": "#C08A1E", "A10": "#A85B3C", "A11": "#7C8B57", "A12": "#8E7BA6",
       "A13": "#B0A08A", "A14": "#A66E86", "residual": "#C9C9C9"}

fig = plt.figure(figsize=(6.9, 4.9))
gs = fig.add_gridspec(1, 2, width_ratios=[1.55, 1.0], wspace=0.62)
ax = fig.add_subplot(gs[0])
ypos = np.arange(len(top))[::-1]
for y, r in zip(ypos, top):
    ax.barh(y, r["count"], height=0.62, color=COL[r["attribute"]],
            edgecolor="none", alpha=0.92)
    ax.text(r["count"] + 12, y, ", ".join(r["terms"][:3]), va="center", fontsize=5.9,
            color="#3A3A3A")
ax.set_yticks(ypos)
ax.set_yticklabels([f"topic {r['topic_id']}" for r in top], fontsize=6.4)
ax.set_xlim(0, 2050)
ax.set_xlabel("reviews in the topic", fontsize=7.4, labelpad=3)
ax.set_title("(a) eighteen largest topics, with their three leading terms",
             fontsize=7.6, pad=8, loc="left")
ax.tick_params(axis="x", labelsize=6.6, length=2.5, color="#8C8C8C")
ax.tick_params(axis="y", length=0)

ax2 = fig.add_subplot(gs[1])
codes = [f"A{i:02d}" for i in range(1, 15)] + ["residual"]
mass = [sum(x["count"] for x in by_attr.get(c, [])) for c in codes]
cnt = [len(by_attr.get(c, [])) for c in codes]
yy = np.arange(len(codes))[::-1]
ax2.barh(yy, mass, height=0.6, color=[COL[c] for c in codes], edgecolor="none", alpha=0.92)
for y, m, c in zip(yy, mass, cnt):
    ax2.text(m + 25, y, f"{c}", va="center", fontsize=6.0, color="#3A3A3A")
ax2.set_yticks(yy)
ax2.set_yticklabels([c for c in codes], fontsize=6.4)
ax2.set_xlim(0, 3050)
ax2.set_xlabel("reviews, all topics of the attribute", fontsize=7.4, labelpad=3)
ax2.set_title("(b) reviews per attribute, count of topics at right",
              fontsize=7.6, pad=8, loc="left")
ax2.tick_params(axis="x", labelsize=6.6, length=2.5, color="#8C8C8C")
ax2.tick_params(axis="y", length=0)

for a in (ax, ax2):
    for s in ("top", "right"):
        a.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        a.spines[s].set_color("#8C8C8C")
        a.spines[s].set_linewidth(0.7)
    a.grid(axis="x", color="#EDEDED", lw=0.6)
    a.set_axisbelow(True)

fig.subplots_adjust(left=0.115, right=0.985, top=0.905, bottom=0.115)
out5 = FIG / "Fig5_topics_to_attributes.png"
fig.savefig(out5, bbox_inches="tight", facecolor="white")
fig.savefig(out5.with_suffix(".pdf"), bbox_inches="tight", facecolor="white")
print("saved", out5)

with open(REPO / "results" / "figures" / "topic_attribute_map.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["topic_id", "count", "attribute", "attribute_name", "keyword_hits", "top_terms"])
    for r in sorted(rows, key=lambda r: r["topic_id"]):
        w.writerow([r["topic_id"], r["count"], r["attribute"],
                    NAMES.get(r["attribute"], "residual"), r["hits"], " | ".join(r["terms"][:8])])

# ---------------- Fig 6 ----------------
V = json.loads((BASE / "analysis" / "label_validate_v01" / "validate_summary.json").read_text(encoding="utf-8"))
fig, axes = plt.subplots(1, 2, figsize=(6.9, 3.3), gridspec_kw=dict(width_ratios=[1.5, 1.0], wspace=0.32))
ax = axes[0]
codes_short = [f"A{i:02d}" for i in range(1, 15)]
en = [V["english"]["attribute_mention_rate"][c] * 100 for c in codes_short]
zh = [V["schinese"]["attribute_mention_rate"][c] * 100 for c in codes_short]
x = np.arange(len(codes_short))
ax.bar(x - 0.2, en, width=0.38, color="#2F4B5C", edgecolor="none", label="English")
ax.bar(x + 0.2, zh, width=0.38, color="#9DB6C0", edgecolor="none", label="Simplified Chinese")
ax.set_xticks(x)
ax.set_xticklabels([c[1:] for c in codes_short], fontsize=6.4)
ax.set_xlabel("attribute", fontsize=7.2)
ax.set_ylabel("reviews mentioning it (%)", fontsize=7.2)
ax.legend(fontsize=6.4, frameon=False, loc="upper right", handletextpad=0.5)
ax.set_title("(a) how often each attribute is mentioned", fontsize=7.6, pad=7, loc="left")

ax = axes[1]
buckets = ["<10", "10-29", "30-99", "100+"]
keys = ["<10字符", "10-29", "30-99", "100+"]
enr = [V["english"]["by_length"][k]["informative_rate"] * 100 for k in keys]
zhr = [V["schinese"]["by_length"][k]["informative_rate"] * 100 for k in keys]
x = np.arange(len(buckets))
ax.plot(x, enr, "o-", color="#2F4B5C", ms=4.6, lw=1.3, label="English")
ax.plot(x, zhr, "s--", color="#9DB6C0", ms=4.2, lw=1.3, label="Simplified Chinese")
ax.set_xticks(x)
ax.set_xticklabels(buckets, fontsize=6.6)
ax.set_xlabel("review length (characters)", fontsize=7.2)
ax.set_ylabel("reviews with at least one label (%)", fontsize=7.2)
ax.set_ylim(0, 90)
ax.legend(fontsize=6.4, frameon=False, loc="upper left", handletextpad=0.5)
ax.set_title("(b) informativeness by length", fontsize=7.6, pad=7, loc="left")

for a in axes:
    for s in ("top", "right"):
        a.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        a.spines[s].set_color("#8C8C8C")
        a.spines[s].set_linewidth(0.7)
    a.tick_params(labelsize=6.6, length=2.5, color="#8C8C8C")
    a.grid(axis="y", color="#EDEDED", lw=0.6)
    a.set_axisbelow(True)
fig.subplots_adjust(left=0.085, right=0.99, top=0.90, bottom=0.155)
out6 = FIG / "Fig6_labels_descriptive.png"
fig.savefig(out6, bbox_inches="tight", facecolor="white")
fig.savefig(out6.with_suffix(".pdf"), bbox_inches="tight", facecolor="white")
print("saved", out6)