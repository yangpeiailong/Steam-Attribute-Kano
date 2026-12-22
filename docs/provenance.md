# Provenance

## Three layers, and where each one comes from

| Layer | Derived in | Frozen here as |
|---|---|---|
| 42-label codebook (14 attributes × 3 polarities) | upstream taxonomy study | `data/codebook/attribute_provenance.csv`, `upstream/steam1_taxonomy/frozen_outputs/` |
| Per-review labels on 100,000 reviews | this paper | `data/labels_100k_v01/review_labels_42.csv` |
| Types, interactions and marginal effects | this paper | `results/analysis/` |

The codebook is inherited, not re-derived. The manuscript says so, and describes the derivation in its own words
rather than pointing at the companion paper alone, because a codebook that a reader cannot inspect is a codebook
that has to be taken on trust.

## The topic stage, in numbers

The upstream model was fitted on 49,761 reviews, split into 104,074 candidate sentences, of which 12,483 were
in scope. BERTopic returned 102 topics and put 2,232 sentences in the outlier class, 17.88% of the in-scope
total. Naming produced 14 attributes after merge, split and drop decisions. These four figures are the ones to
check first if the codebook is ever questioned: total in `topic_info_v3.csv`, outliers in the topic −1 row, the
count of kept topics in `topic_mapping_v3.csv`, and the attribute count in `attribute_provenance.csv`.

## Why the topic stage is shipped rather than cited

An earlier version of this package recorded the codebook but not the topic run, on the assumption that the
upstream paper carried it. It did not: the topic outputs sat in that project's working directories and were
never archived with the results. Anyone trying to audit a naming decision then had a table of attributes and no
evidence behind it. The four frozen files are the fix, and they are the reason this repository has an
`upstream/` directory at all.

## Sampling, in one paragraph

Reviews were collected cell by cell, where a cell is one game in one quarter of its release-anchored life. A
review enters the maturity window only if it was written at least 90 days after the game's release, because
early reviews are written by a different population and are not comparable across games released at different
times. The annotated sample takes reviews from every usable cell, with a floor per cell and the remainder
allocated in proportion to cell size, split evenly between English and Chinese. Because the sample is
proportional, the pooled estimates need no weights; the weighted specification is reported as a robustness
check and its weights are in `results/analysis/robustness_v01/weights_100k.csv`.

## Which numbers belong to which paper

The companion paper works on game-quarters with set-theoretic analysis; this one works on reviews with a
regression model. They share the corpus, the codebook and the prompt, and nothing else: no result table,
configuration or figure is reused. Where the two manuscripts state the same corpus figure, the figures agree
because both are computed from the same collection snapshot.