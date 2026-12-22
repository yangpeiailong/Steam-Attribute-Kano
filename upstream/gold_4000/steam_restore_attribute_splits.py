"""Restore the original development/holdout assignment using the local sampling key."""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path


def index(path):
    with path.open(encoding="utf-8-sig", newline="") as source:
        result = {}
        for row in csv.DictReader(source):
            sample_id = row["sample_id"]
            if sample_id in result:
                raise ValueError(f"Duplicate sample ID in {path}: {sample_id}")
            result[sample_id] = row
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", type=Path, required=True)
    parser.add_argument("--key", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    gold, key = index(args.gold), index(args.key)
    if gold.keys() != key.keys() or Counter(r["split"] for r in key.values()) != {"development": 3200, "holdout": 800}:
        raise ValueError("Sampling key does not match the original 3,200/800 assignment.")
    if len({r["review_id"] for r in key.values()}) != 4000:
        raise ValueError("Sampling key must contain 4,000 distinct review IDs.")
    groups = {"development": [], "holdout": []}
    for sample_id, row in gold.items():
        assignment = key[sample_id]
        if row["annotators"] != assignment["annotators"]:
            raise ValueError(f"Annotator mismatch at {sample_id}.")
        if assignment["split"] == "holdout" and len(row["annotators"]) != 2:
            raise ValueError(f"Holdout must be double-coded: {sample_id}")
        groups[assignment["split"]].append({
            **row, **{k: assignment[k] for k in ("review_id", "app_id", "quarter", "voted_up")}
        })
    args.out.mkdir(parents=True, exist_ok=True)
    summary = {}
    for split, records in groups.items():
        with (args.out / f"{split}.csv").open("x", encoding="utf-8-sig", newline="") as target:
            writer = csv.DictWriter(target, list(records[0]))
            writer.writeheader()
            writer.writerows(records)
        summary[split] = {"rows": len(records), "unclear": sum(r["final_labels"]=="UNCLEAR" for r in records)}
    with (args.out / "split_summary.json").open("x", encoding="utf-8") as target:
        json.dump(summary, target, indent=2)
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
