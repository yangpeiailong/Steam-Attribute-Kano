"""
Map BERTopic topics to manually reviewed issue categories.

Input:
1. data/analysis/bertopic_topics.csv
2. 03_issue_detection_archive/topic_mapping.csv

Output:
1. data/analysis/issue_classified_sentences.csv
2. results/statistics/issue_category_summary.csv
"""

from pathlib import Path
import sys

import pandas as pd


# =========================================================
# Project paths
# =========================================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

sys.path.append(str(PROJECT_ROOT))

from config_local import PAPER_ROOT


TOPIC_FILE = (
    PAPER_ROOT
    / "data"
    / "analysis"
    / "bertopic_topics.csv"
)

MAPPING_FILE = (
    PAPER_ROOT
    / "data"
    / "analysis"
    / "topic_mapping.csv"
)

OUTPUT_FILE = (
    PAPER_ROOT
    / "data"
    / "analysis"
    / "issue_classified_sentences.csv"
)

SUMMARY_FILE = (
    PAPER_ROOT
    / "results"
    / "statistics"
    / "issue_category_summary.csv"
)


# =========================================================
# Helper
# =========================================================

def detect_topic_column(df):
    """
    Detect topic column in BERTopic output.
    """

    candidates = [
        "topic",
        "Topic",
        "topic_id"
    ]

    for col in candidates:
        if col in df.columns:
            return col

    raise ValueError(
        "Cannot find topic column in BERTopic output. "
        f"Available columns: {list(df.columns)}"
    )


# =========================================================
# Main
# =========================================================

def main():

    print("=" * 60)
    print("Loading BERTopic results")
    print("=" * 60)

    if not TOPIC_FILE.exists():
        raise FileNotFoundError(
            f"BERTopic file not found:\n{TOPIC_FILE}"
        )

    if not MAPPING_FILE.exists():
        raise FileNotFoundError(
            f"Mapping file not found:\n{MAPPING_FILE}"
        )

    topics = pd.read_csv(
        TOPIC_FILE
    )

    mapping = pd.read_csv(
        MAPPING_FILE
    )

    print(
        f"BERTopic rows: {len(topics)}"
    )

    print(
        f"Mapping topics: {len(mapping)}"
    )


    # -----------------------------------------------------
    # Standardize topic column
    # -----------------------------------------------------

    topic_column = detect_topic_column(
        topics
    )

    print(
        f"Detected topic column: {topic_column}"
    )

    if topic_column != "topic_id":

        topics = topics.rename(
            columns={
                topic_column: "topic_id"
            }
        )


    # -----------------------------------------------------
    # Validate mapping file
    # -----------------------------------------------------

    required_mapping_columns = [
        "topic_id",
        "issue_category",
        "keep",
        "patch_addressable",
        "confidence"
    ]

    missing_columns = [
        col
        for col in required_mapping_columns
        if col not in mapping.columns
    ]

    if missing_columns:

        raise ValueError(
            "Missing columns in topic_mapping.csv: "
            + ", ".join(missing_columns)
        )


    # -----------------------------------------------------
    # Ensure numeric topic IDs
    # -----------------------------------------------------

    topics["topic_id"] = pd.to_numeric(
        topics["topic_id"],
        errors="coerce"
    )

    mapping["topic_id"] = pd.to_numeric(
        mapping["topic_id"],
        errors="coerce"
    )

    topics = topics.dropna(
        subset=["topic_id"]
    )

    mapping = mapping.dropna(
        subset=["topic_id"]
    )

    topics["topic_id"] = (
        topics["topic_id"]
        .astype(int)
    )

    mapping["topic_id"] = (
        mapping["topic_id"]
        .astype(int)
    )


    # -----------------------------------------------------
    # Merge BERTopic results with manual mapping
    # -----------------------------------------------------

    result = topics.merge(
        mapping[
            [
                "topic_id",
                "issue_category",
                "keep",
                "patch_addressable",
                "confidence",
                "notes"
            ]
        ],
        on="topic_id",
        how="left"
    )


    # -----------------------------------------------------
    # Check unmapped topics
    # -----------------------------------------------------

    unmapped = result[
        result["issue_category"].isna()
    ]["topic_id"].unique()

    if len(unmapped) > 0:

        print()
        print("WARNING: Unmapped topic IDs:")

        print(
            sorted(
                unmapped.tolist()
            )
        )

    else:

        print()
        print(
            "All BERTopic topics are mapped."
        )


    # -----------------------------------------------------
    # Save full mapped data first
    # -----------------------------------------------------

    full_output_file = (
        PAPER_ROOT
        / "data"
        / "analysis"
        / "issue_sentences_with_topic_mapping.csv"
    )

    full_output_file.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    result.to_csv(
        full_output_file,
        index=False,
        encoding="utf-8-sig"
    )


    # -----------------------------------------------------
    # Keep only actionable issue topics
    # -----------------------------------------------------

    issue_data = result[
        result["keep"] == 1
    ].copy()


    # -----------------------------------------------------
    # Save classified issue sentences
    # -----------------------------------------------------

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    issue_data.to_csv(
        OUTPUT_FILE,
        index=False,
        encoding="utf-8-sig"
    )


    # -----------------------------------------------------
    # Summary statistics
    # -----------------------------------------------------

    summary = (
        issue_data
        .groupby(
            [
                "issue_category",
                "patch_addressable"
            ],
            dropna=False
        )
        .size()
        .reset_index(
            name="sentence_count"
        )
        .sort_values(
            "sentence_count",
            ascending=False
        )
    )

    summary["share"] = (
        summary["sentence_count"]
        / len(issue_data)
    )

    SUMMARY_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    summary.to_csv(
        SUMMARY_FILE,
        index=False,
        encoding="utf-8-sig"
    )


    # -----------------------------------------------------
    # Print results
    # -----------------------------------------------------

    print()
    print("=" * 60)
    print("Mapping completed")
    print("=" * 60)

    print(
        f"All sentence rows: {len(result)}"
    )

    print(
        f"Kept issue sentences: {len(issue_data)}"
    )

    print()

    print(
        issue_data[
            "issue_category"
        ]
        .value_counts()
    )

    print()

    print(
        "Patch-addressable:"
    )

    print(
        issue_data[
            "patch_addressable"
        ]
        .value_counts()
        .sort_index()
    )

    print()

    print(
        "Saved:"
    )

    print(
        full_output_file
    )

    print(
        OUTPUT_FILE
    )

    print(
        SUMMARY_FILE
    )


if __name__ == "__main__":
    main()