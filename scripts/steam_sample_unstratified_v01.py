"""Draw an unstratified random review sample from the verified Steam window corpus.

Companion to steam_collect_panel_window_v02.py (the frozen collector that produced
raw_window_2025Q4_2026Q3). No crawling here: the corpus is already complete.

Purpose: Paper B estimates attribute-level asymmetric effects on the binary
recommendation decision. It needs a sample with the true recommendation base rate,
not the 25/75 choice-based draw used in Paper A. Draws are therefore unstratified
within each game-quarter, and population sizes are recorded so that weights can be
computed later if a reviewer asks for a weighted replication.
"""

import argparse
import csv
import json
import random
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

EXPECTED_TOTAL = 277736


def period_of(timestamp):
    date = datetime.fromtimestamp(timestamp, timezone.utc)
    return f"{date.year}-Q{(date.month - 1) // 3 + 1}"


def author_playtime(row):
    author = row.get("author")
    if isinstance(author, dict):
        return author.get("playtime_forever", "")
    return ""


def author_review_count(row):
    author = row.get("author")
    if isinstance(author, dict):
        return author.get("num_reviews", "")
    return ""


def load_corpus(raw_root, require_total):
    cells = defaultdict(list)
    games = {}
    total = 0
    for path in sorted(raw_root.glob("*/reviews_raw.json")):
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
        if payload.get("metadata", {}).get("complete") is not True:
            raise ValueError(f"Incomplete snapshot, do not sample from it: {path}")
        app_id, game = path.parent.name.split("_", 1)
        games[app_id] = game
        for row in payload["reviews"]:
            total += 1
            body = row.get("review") or ""
            if not body.strip():
                continue
            cells[(app_id, period_of(int(row["timestamp_created"])))].append(row)
    if require_total and total != EXPECTED_TOTAL:
        raise ValueError(f"Corpus total {total:,} does not match the frozen count {EXPECTED_TOTAL:,}")
    return cells, games, total


def sample_cell(rows, n, rng):
    ordered = sorted(rows, key=lambda row: str(row["recommendationid"]))
    take = min(n, len(ordered))
    return rng.sample(ordered, take)


def allocate(cells, mode, per_cell, fraction, target_total):
    """Return {cell: n}.

    proportional: n is a fixed share of every cell, so the pooled sample reproduces the
    corpus base rate and no design weights are needed.
    equal: a fixed n per cell, which over-represents small cells and requires weights
    for any pooled descriptive statistic.
    """
    if mode == "equal":
        return {cell: per_cell for cell in cells}
    total = sum(len(rows) for rows in cells.values())
    if fraction is not None:
        return {cell: max(1, round(len(rows) * fraction)) for cell, rows in cells.items()}
    scale = target_total / total
    return {cell: max(1, round(len(rows) * scale)) for cell, rows in cells.items()}


FIELDS = [
    "sample_id", "review_id", "app_id", "game", "period", "voted_up",
    "review_text", "text_length", "playtime_forever", "author_num_reviews",
    "votes_up", "votes_funny", "weighted_vote_score", "comment_count",
    "steam_purchase", "received_for_free", "written_during_early_access",
    "primarily_steam_deck", "refunded",
]


def write_rows(path, rows, fields):
    with path.open("w", encoding="utf-8-sig", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-root", type=Path, required=True,
                        help="Directory holding <appid>_<game>/reviews_raw.json.")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--mode", choices=("proportional", "equal"), default="proportional",
                        help="proportional draws a fixed share of every cell (simple random "
                             "sample of the corpus, no weights needed); equal draws a fixed "
                             "count per cell (balanced panel, weights needed for pooled rates).")
    parser.add_argument("--target-total", type=int, default=30000)
    parser.add_argument("--fraction", type=float, help="Override --target-total with a fixed share.")
    parser.add_argument("--per-cell", type=int, default=750, help="Only used by --mode equal.")
    parser.add_argument("--seed", type=int, default=20261217)
    parser.add_argument("--no-total-check", action="store_true")
    args = parser.parse_args()

    cells, games, total = load_corpus(args.raw_root, not args.no_total_check)
    if len(cells) != 40:
        raise SystemExit(f"Expected 40 game-quarter cells, found {len(cells)}")
    rng = random.Random(args.seed)
    allocation = allocate(cells, args.mode, args.per_cell, args.fraction, args.target_total)

    sample, frame = [], []
    for (app_id, period) in sorted(cells):
        rows = cells[(app_id, period)]
        chosen = sample_cell(rows, allocation[(app_id, period)], rng)
        negatives = sum(1 for row in rows if row.get("voted_up") is False)
        for row in chosen:
            body = row["review"]
            sample.append({
                "review_id": str(row["recommendationid"]),
                "app_id": app_id,
                "game": games[app_id],
                "period": period,
                "voted_up": row["voted_up"],
                "review_text": body,
                "text_length": len(body),
                "playtime_forever": author_playtime(row),
                "author_num_reviews": author_review_count(row),
                "votes_up": row.get("votes_up", ""),
                "votes_funny": row.get("votes_funny", ""),
                "weighted_vote_score": row.get("weighted_vote_score", ""),
                "comment_count": row.get("comment_count", ""),
                "steam_purchase": row.get("steam_purchase", ""),
                "received_for_free": row.get("received_for_free", ""),
                "written_during_early_access": row.get("written_during_early_access", ""),
                "primarily_steam_deck": row.get("primarily_steam_deck", ""),
                "refunded": row.get("refunded", ""),
            })
        frame.append({
            "app_id": app_id, "game": games[app_id], "period": period,
            "population_nonblank": len(rows),
            "population_not_recommended": negatives,
            "population_not_recommended_rate": round(negatives / len(rows), 6),
            "sampled": len(chosen),
            "sampled_not_recommended": sum(1 for row in chosen if row.get("voted_up") is False),
        })

    rng_order = random.Random(args.seed + 1)
    sample.sort(key=lambda row: row["review_id"])
    rng_order.shuffle(sample)
    for index, row in enumerate(sample, 1):
        row["sample_id"] = f"S{index:06d}"

    args.out.mkdir(parents=True, exist_ok=True)
    write_rows(args.out / "sample_unstratified.csv", sample, FIELDS)
    write_rows(args.out / "sampling_frame.csv", frame, list(frame[0]))

    negatives = sum(1 for row in sample if row["voted_up"] is False)
    summary = {
        "raw_root": str(args.raw_root), "corpus_total": total, "cells": len(cells),
        "mode": args.mode, "per_cell_target": args.per_cell if args.mode == "equal" else None,
        "target_total": None if args.mode == "equal" else args.target_total,
        "fraction": args.fraction,
        "sampled": len(sample),
        "sampled_not_recommended": negatives,
        "sampled_not_recommended_rate": round(negatives / len(sample), 6),
        "corpus_not_recommended_rate": round(
            sum(row["population_not_recommended"] for row in frame)
            / sum(row["population_nonblank"] for row in frame), 6),
        "seed": args.seed,
    }
    (args.out / "sampling_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    thin = [row for row in frame if row["sampled"] < allocation[(row["app_id"], row["period"])]]
    if thin:
        print(f"NOTE: {len(thin)} cells could not meet their allocation:")
        for row in thin:
            print(f"  {row['game']} {row['period']}: {row['sampled']} "
                  f"< {allocation[(row['app_id'], row['period'])]}")


if __name__ == "__main__":
    main()