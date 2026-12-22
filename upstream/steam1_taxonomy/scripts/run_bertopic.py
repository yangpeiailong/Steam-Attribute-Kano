"""
Run BERTopic on issue-related Steam review sentences.

Input:
data/analysis/issue_sentences.csv

Outputs:
data/analysis/bertopic_topics_v3.csv
results/statistics/topic_info_v3.csv
results/statistics/topic_representative_docs_v3.csv
"""

from pathlib import Path
import sys

import pandas as pd

from bertopic import BERTopic
from sentence_transformers import SentenceTransformer
from sklearn.feature_extraction.text import CountVectorizer
from bertopic.vectorizers import ClassTfidfTransformer
from umap import UMAP
from hdbscan import HDBSCAN


# =========================================================
# Project paths
# =========================================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(PROJECT_ROOT))

from config_local import PAPER_ROOT


INPUT_FILE = (
    PAPER_ROOT
    / "data"
    / "analysis"
    / "issue_sentences.csv"
)

OUTPUT_TOPIC_FILE = (
    PAPER_ROOT
    / "data"
    / "analysis"
    / "bertopic_topics_v3.csv"
)

OUTPUT_INFO_FILE = (
    PAPER_ROOT
    / "results"
    / "statistics"
    / "topic_info_v3.csv"
)

OUTPUT_REP_FILE = (
    PAPER_ROOT
    / "results"
    / "statistics"
    / "topic_representative_docs_v3.csv"
)


# =========================================================
# Parameters
# =========================================================

EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"

RANDOM_STATE = 42


# =========================================================
# Main
# =========================================================

def main():

    print("=" * 60)
    print("Running BERTopic on issue-related sentences")
    print("=" * 60)

    # -----------------------------------------------------
    # Load data
    # -----------------------------------------------------

    df = pd.read_csv(INPUT_FILE)

    df = df.dropna(
        subset=["sentence"]
    ).copy()

    df["sentence"] = (
        df["sentence"]
        .astype(str)
        .str.strip()
    )

    df = df[
        df["sentence"] != ""
    ].copy()

    df = df.reset_index(
        drop=True
    )

    texts = df[
        "sentence"
    ].tolist()

    print(
        f"Documents: {len(texts)}"
    )


    # -----------------------------------------------------
    # Load embedding model
    # -----------------------------------------------------

    print()
    print("Loading embedding model...")

    embedding_model = SentenceTransformer(
        EMBEDDING_MODEL
    )


    # -----------------------------------------------------
    # Generate embeddings
    # -----------------------------------------------------

    print()
    print("Generating embeddings...")

    embeddings = embedding_model.encode(
        texts,
        show_progress_bar=True,
        batch_size=32,
        normalize_embeddings=True
    )


    # -----------------------------------------------------
    # UMAP
    # -----------------------------------------------------

    umap_model = UMAP(
        n_neighbors=15,
        n_components=5,
        min_dist=0.0,
        metric="cosine",
        random_state=RANDOM_STATE
    )


    # -----------------------------------------------------
    # HDBSCAN
    # -----------------------------------------------------

    hdbscan_model = HDBSCAN(
        min_cluster_size=20,
        min_samples=5,
        metric="euclidean",
        cluster_selection_method="eom",
        prediction_data=True
    )


    # -----------------------------------------------------
    # Vectorizer
    #
    # Important:
    # BERTopic c-TF-IDF vectorization is based on aggregated
    # topic documents, so corpus-level min_df values such as
    # 5 are inappropriate here.
    # -----------------------------------------------------

    vectorizer_model = CountVectorizer(
        stop_words="english",
        ngram_range=(1, 2),
        min_df=1
    )


    # -----------------------------------------------------
    # c-TF-IDF
    # -----------------------------------------------------

    ctfidf_model = ClassTfidfTransformer(
        reduce_frequent_words=True
    )


    # -----------------------------------------------------
    # BERTopic
    # -----------------------------------------------------

    print()
    print("Fitting BERTopic...")

    topic_model = BERTopic(
        embedding_model=embedding_model,
        umap_model=umap_model,
        hdbscan_model=hdbscan_model,
        vectorizer_model=vectorizer_model,
        ctfidf_model=ctfidf_model,
        calculate_probabilities=False,
        verbose=True
    )


    topics, _ = topic_model.fit_transform(
        texts,
        embeddings
    )


    # -----------------------------------------------------
    # Attach topic assignment
    # -----------------------------------------------------

    df["topic"] = topics


    # -----------------------------------------------------
    # Save sentence-topic assignments
    # -----------------------------------------------------

    OUTPUT_TOPIC_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    df.to_csv(
        OUTPUT_TOPIC_FILE,
        index=False,
        encoding="utf-8-sig"
    )


    # -----------------------------------------------------
    # Topic info
    # -----------------------------------------------------

    topic_info = topic_model.get_topic_info()

    OUTPUT_INFO_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    topic_info.to_csv(
        OUTPUT_INFO_FILE,
        index=False,
        encoding="utf-8-sig"
    )


    # -----------------------------------------------------
    # Representative documents
    # -----------------------------------------------------

    rep_rows = []

    for topic_id in topic_info["Topic"]:

        if topic_id == -1:
            continue

        try:

            docs = topic_model.get_representative_docs(
                topic_id
            )

        except Exception:

            docs = []

        if docs is None:
            docs = []

        for rank, doc in enumerate(
            docs[:5],
            start=1
        ):

            rep_rows.append(
                {
                    "topic_id": topic_id,
                    "rank": rank,
                    "representative_document": doc
                }
            )


    rep_df = pd.DataFrame(
        rep_rows
    )

    rep_df.to_csv(
        OUTPUT_REP_FILE,
        index=False,
        encoding="utf-8-sig"
    )


    # -----------------------------------------------------
    # Summary
    # -----------------------------------------------------

    topic_counts = (
        df["topic"]
        .value_counts()
        .sort_index()
    )

    n_topics = (
        df.loc[
            df["topic"] != -1,
            "topic"
        ]
        .nunique()
    )

    outlier_count = (
        df["topic"] == -1
    ).sum()

    outlier_share = (
        outlier_count
        / len(df)
    )


    print()
    print("=" * 60)
    print("BERTopic completed")
    print("=" * 60)

    print(
        f"Documents: {len(df)}"
    )

    print(
        f"Discovered topics excluding -1: {n_topics}"
    )

    print(
        f"Outliers: {outlier_count}"
    )

    print(
        f"Outlier share: {outlier_share:.2%}"
    )

    print()

    print(
        "Largest topics:"
    )

    print(
        topic_counts
        .sort_values(
            ascending=False
        )
        .head(15)
    )

    print()

    print("Saved:")

    print(
        OUTPUT_TOPIC_FILE
    )

    print(
        OUTPUT_INFO_FILE
    )

    print(
        OUTPUT_REP_FILE
    )


if __name__ == "__main__":
    main()