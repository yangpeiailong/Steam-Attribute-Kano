"""
Prepare BERTopic dataset.

Filtering:
1. Negative reviews only
2. English only
3. Remove very short reviews
4. Balance games
"""

from pathlib import Path
import sys

import pandas as pd
from langdetect import detect


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(PROJECT_ROOT))

from config_local import PAPER_ROOT


INPUT_FILE = (
    PAPER_ROOT /
    "data" /
    "analysis" /
    "negative_reviews_all.csv"
)


OUTPUT_FILE = (
    PAPER_ROOT /
    "data" /
    "analysis" /
    "bertopic_reviews_v2.csv"
)


MAX_PER_GAME = 300


def is_english(text):

    try:
        return detect(text) == "en"

    except:

        return False



def main():

    df = pd.read_csv(INPUT_FILE)


    print("Original:", len(df))


    # remove empty

    df = df.dropna(
        subset=["review_text"]
    )


    # length filter

    df = df[
        df["review_length"] >= 50
    ]


    print(
        "After length filter:",
        len(df)
    )


    # language filter

    print("Detecting language...")


    df["is_english"] = (
        df["review_text"]
        .apply(is_english)
    )


    df = df[
        df["is_english"]
    ]


    print(
        "After English filter:",
        len(df)
    )



    samples = []


    for game, group in df.groupby(
        "game"
    ):

        if len(group) > MAX_PER_GAME:

            group = group.sample(
                n=MAX_PER_GAME,
                random_state=42
            )


        samples.append(group)


        print(
            game,
            len(group)
        )



    result = pd.concat(
        samples,
        ignore_index=True
    )


    result = result.drop_duplicates(
        subset=["review_text"]
    )


    result.to_csv(
        OUTPUT_FILE,
        index=False,
        encoding="utf-8-sig"
    )


    print("="*50)

    print(
        "Final:",
        len(result)
    )

    print(
        OUTPUT_FILE
    )



if __name__ == "__main__":

    main()