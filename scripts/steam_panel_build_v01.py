"""按 90 天成熟度规则切面板：统计每款×每季度可用评论数。

规则(用户已拍板): 每款游戏发售后前 90 天视为"首发队列"，不进稳态估计；
主分析用全窗口(2023Q3-2026Q4) + 年-季固定效应，只用成熟评论；
首发 90 天单列一个队列，供后续做期望基线/跨文化对照，不作为主面板。

输出:
  panel_cells.csv  每款×语言×季度: 总数 / 成熟数 / 首发期数 / 成熟格推荐率
  panel_games.csv  每款×语言: 总量 / 成熟量 / 成熟占比 / 可用格数
  panel_summary.json 合计与口径说明
"""
import csv
import json
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(r"D:\BaiduSyncdisk\成都理工大学重要文件夹\2026年论文\Steam_Research"
            r"\Paper_B_Attribute_Kano\data\raw_full_2023Q3_2026Q4")
POOL = ROOT.parent / "candidate_pool_v01.csv"
OUT = ROOT.parent.parent / "analysis" / "panel_v01"
OUT.mkdir(parents=True, exist_ok=True)

QUARTERS = [f"{y}Q{q}" for y in range(2023, 2027) for q in range(1, 5)]
QUARTERS = [q for q in QUARTERS if q >= "2023Q3"]
MATURITY_DAYS = 90
MIN_CELL = 30          # 一格成熟评论少于这个数就不进主面板
CASE_ONLY = {4115450}  # 影之刃零: 只有 2026Q4 一格, 只作个案

# 候选池表里的发售日有两处与实测不符，按数据本身修正:
#   1145360 Hades 原版: 池里只有续作 Hades II(1145350)，原版发售日按商店页补
#   1623730 Palworld: 池里写 2026-07-09，但最早一条评论是 2024-01-19(抢先体验上线)，
#                     若按池里的日期算，21.9 万条英文评论会被全部误判成"首发期"
RELEASE_OVERRIDES = {
    1145360: datetime(2020, 9, 17, tzinfo=timezone.utc),
    1623730: datetime(2024, 1, 19, tzinfo=timezone.utc),
}


def release_dates():
    stamps = {}
    with POOL.open(encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            when = datetime.strptime(row["released"], "%b %d, %Y")
            stamps[int(row["appid"])] = when.replace(tzinfo=timezone.utc)
    stamps.update(RELEASE_OVERRIDES)
    return stamps


def scan(folder, cutoff, release_ts):
    cells = []
    for quarter in QUARTERS:
        path = folder / f"{quarter}.jsonl"
        if not path.exists():
            continue
        total = matured = launch = up = 0
        earliest = None
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                if not line.strip():
                    continue
                row = json.loads(line)
                total += 1
                stamp = row.get("timestamp_created") or 0
                if earliest is None or stamp < earliest:
                    earliest = stamp
                if stamp < release_ts:
                    continue
                if stamp < cutoff:
                    launch += 1
                else:
                    matured += 1
                    if row.get("voted_up"):
                        up += 1
        cells.append({"quarter": quarter, "total": total, "matured": matured,
                      "launch": launch, "matured_up": up, "earliest": earliest,
                      "rate": round(up / matured, 4) if matured else ""})
    return cells


def main():
    stamps = release_dates()
    cell_rows, game_rows = [], []
    grand = defaultdict(int)

    for folder in sorted(ROOT.iterdir()):
        if not folder.is_dir() or "__" not in folder.name:
            continue
        app_id_text, rest = folder.name.split("_", 1)
        app_id = int(app_id_text)
        name, language = rest.rsplit("__", 1)
        release = stamps.get(app_id)
        if release is None:
            print(f"!! 缺发售日: {folder.name}")
            continue
        cutoff = release + timedelta(days=MATURITY_DAYS)
        cells = scan(folder, int(cutoff.timestamp()), int(release.timestamp()))

        usable = [c for c in cells if c["matured"] >= MIN_CELL]
        matured = sum(c["matured"] for c in cells)
        total = sum(c["total"] for c in cells)
        launch = sum(c["launch"] for c in cells)
        up = sum(c["matured_up"] for c in cells)

        for cell in cells:
            cell_rows.append({
                "appid": app_id, "game": name, "language": language,
                "quarter": cell["quarter"], "total": cell["total"],
                "matured": cell["matured"], "launch_window": cell["launch"],
                "matured_up_rate": cell["rate"],
                "usable_main": int(cell["matured"] >= MIN_CELL),
            })

        game_rows.append({
            "appid": app_id, "game": name, "language": language,
            "released": release.date().isoformat(),
            "total": total, "matured": matured, "launch_window": launch,
            "matured_share": round(matured / total, 4) if total else 0,
            "cells": len(cells), "usable_cells": len(usable),
            "matured_up_rate": round(up / matured, 4) if matured else "",
            "panel_role": "case_only" if app_id in CASE_ONLY else "panel",
            "earliest_review": datetime.fromtimestamp(
                min(c["earliest"] for c in cells if c["earliest"]),
                tz=timezone.utc).date().isoformat() if cells else "",
        })
        grand["total"] += total
        grand["matured"] += matured
        grand["launch"] += launch
        grand["cells"] += len(cells)
        grand["usable"] += len(usable)

    for path, rows in (("panel_cells.csv", cell_rows), ("panel_games.csv", game_rows)):
        with (OUT / path).open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)

    panel_games = [g for g in game_rows if g["panel_role"] == "panel"]
    summary = {
        "maturity_days": MATURITY_DAYS, "min_cell_matured": MIN_CELL,
        "window": [QUARTERS[0], QUARTERS[-1]],
        "totals": dict(grand),
        "panel": {
            "games": len({g["appid"] for g in panel_games}),
            "game_language_rows": len(panel_games),
            "matured": sum(g["matured"] for g in panel_games),
            "usable_cells": sum(g["usable_cells"] for g in panel_games),
            "cells": sum(g["cells"] for g in panel_games),
        },
        "case_only": sorted({g["game"] for g in game_rows
                             if g["panel_role"] == "case_only"}),
    }
    (OUT / "panel_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()