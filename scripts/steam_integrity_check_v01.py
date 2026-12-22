"""核对全量采集的完整性：季度缺失、行数、重复、total_matching 差额。

口径: total_matching 是 Steam 的计数，包含接口不返回的评论(判为跑题/重复/
已删除/语言边界)，所以 行数 <= total_matching 是正常的，行数 > total_matching
才说明有问题；同一 recommendationid 重复出现才是真问题。
"""
import json
from collections import Counter
from pathlib import Path

ROOT = Path(r"D:\BaiduSyncdisk\成都理工大学重要文件夹\2026年论文\Steam_Research"
            r"\Paper_B_Attribute_Kano\data\raw_full_2023Q3_2026Q4")
OUT = ROOT.parent.parent / "analysis" / "integrity_v01"
OUT.mkdir(parents=True, exist_ok=True)

QUARTERS = [f"{y}Q{q}" for y in range(2023, 2027) for q in range(1, 5)]
QUARTERS = [q for q in QUARTERS if q >= "2023Q3"]


def scan(folder):
    rows, dup, missing, done_all = 0, 0, [], True
    seen = set()
    for quarter in QUARTERS:
        jsonl = folder / f"{quarter}.jsonl"
        meta_path = folder / f"{quarter}.meta.json"
        meta = json.loads(meta_path.read_text("utf-8")) if meta_path.exists() else None
        if meta is None:
            missing.append(quarter)
            done_all = False
            continue
        if not meta.get("done"):
            done_all = False
        total = meta.get("total_cell") or 0
        cell = 0
        if jsonl.exists():
            with jsonl.open(encoding="utf-8") as handle:
                for line in handle:
                    if not line.strip():
                        continue
                    cell += 1
                    key = json.loads(line).get("recommendationid")
                    if key in seen:
                        dup += 1
                    else:
                        seen.add(key)
        rows += cell
        if cell > total:
            missing.append(f"{quarter}!行数{cell}>计数{total}")
    return rows, dup, missing, done_all


def main():
    lines = ["目录,行数,重复,total合计,差额,状态"]
    totals = Counter()
    problems = []
    for folder in sorted(ROOT.iterdir()):
        if not folder.is_dir():
            continue
        rows, dup, missing, done = scan(folder)
        metas = [json.loads(p.read_text("utf-8"))
                 for p in folder.glob("*.meta.json")]
        target = sum(m.get("total_cell") or 0 for m in metas)
        status = "ok" if done and not dup and not missing else \
                 "check: " + "; ".join(missing[:4]) + (f" dup={dup}" if dup else "")
        lines.append(f"{folder.name},{rows},{dup},{target},{target - rows},{status}")
        totals["rows"] += rows
        totals["dup"] += dup
        totals["target"] += target
        if status != "ok":
            problems.append(folder.name)

    lines.append(f"合计,{totals['rows']},{totals['dup']},{totals['target']},"
                 f"{totals['target'] - totals['rows']},")
    (OUT / "integrity_report.csv").write_text("\n".join(lines), encoding="utf-8-sig")

    zh = [l for l in lines if "schinese" in l]
    en = [l for l in lines if "english" in l]
    print(f"目录数: {len(lines) - 2} (english {len(en)}, schinese {len(zh)})")
    print(f"总行数 {totals['rows']:,}  重复 {totals['dup']}  "
          f"计数合计 {totals['target']:,}  差额 {totals['target'] - totals['rows']:,}")
    print(f"有问题的目录: {problems if problems else '无'}")
    print(f"报告: {OUT / 'integrity_report.csv'}")


if __name__ == "__main__":
    main()