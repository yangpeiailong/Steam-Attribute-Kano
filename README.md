# Text-derived Kano attributes and non-compensatory judgement in Steam reviews

This repository accompanies a manuscript that moves the unit of analysis of Steam review research from the
game-quarter down to the single review. Each attribute mentioned in a review is assigned one of three Kano
readings — must-be, performance or attractive — from two fitted slopes, and the paper then asks whether praise
for an attribute can compensate for a failure of the same attribute.

The repository ships the analysis code, the frozen intermediate results and the text-free label files. Review
text itself is not redistributed: Steam reviews remain subject to the Steam Subscriber Agreement, so the
sample is documented by identifiers and metadata, and the collection scripts are supplied for re-collection.

## What is being reproduced

Three things, in order.

1. **Attributes.** Fourteen attributes, each with three polarities, are read out of the review text with a
   contextual topic model over review sentences (BERTopic: sentence embeddings, UMAP, HDBSCAN, c-TF-IDF), and
   then named by hand into a codebook. This stage is inherited from the companion taxonomy paper and is frozen
   here — the frozen outputs are in `upstream/steam1_taxonomy/`.
2. **A labeller.** A prompt-only LLM is compared against supervised small models for assigning the 42 labels,
   and one of three prompt versions is fixed before any estimation.
3. **A judgement model.** A logistic model with one slope per attribute and direction estimates a praise slope
   and a criticism slope; the pair locates the attribute in a plane, a failure flag with two interactions tests
   whether praise pays for a failure, and a game-clustered bootstrap gives the intervals.

## Reproduce the analysis

Python 3.12. Install the dependencies once:

```text
python -m pip install -r requirements.txt
```

The scripts are written for the working project layout and take their inputs as arguments; every script
documents its own flags in its module docstring, so `--help` is authoritative. The order that produced the
results in `results/` is:

| Stage | Script | Writes |
|---|---|---|
| Collection | `steam_collect_cells_v03.py` | raw per-cell review files (not shipped) |
| Sampling frame | `steam_panel_build_v01.py`, `steam_sample_weights_v01.py` | `data/sample_*/sampling_frame.csv`, cell weights |
| Annotated sample | `steam_sample_label_100k_v01.py` | the 100,000-review sample (text-free index shipped) |
| Labelling | `steam_label_42_v01.py`, `deepseek_prompt_42.txt` | `data/labels_100k_v01/review_labels_42.csv` |
| Prompt comparison | `steam_prompt_compare_v01.py`, `steam_label_validate_v01.py` | `results/analysis/label_validate_v01/` |
| Reliability | `steam_intercoder_kappa_v01.py`, `steam_kappa_check_v01.py` | human–machine and human–human agreement |
| Type model | `steam_prca_100k_v01.py` | `results/analysis/prca_100k_v01/` |
| Type rule | `steam_typology_rule_v01.py` | identifiability flags and the final typology |
| Non-compensation | `steam_noncomp_100k_v01.py`, `steam_noncomp_boot_v01.py` | `results/analysis/noncomp_100k_v01/` |
| Marginal effects | `steam_ame_v01.py` | `results/analysis/ame_100k_v01/` |
| Robustness | `steam_robustness_master_v01.py`, `steam_robustness_table_v01.py` | `results/analysis/robustness_v01/` |
| Leave-one-game-out | `steam_loo_game_v01.py` | `results/analysis/loo_game_v01/` |

Two stages are expensive and were run with explicit parallelism:

```text
python scripts/steam_prca_100k_v01.py --labels data/labels_100k_v01/review_labels_42.csv --sample data/sample_label_100k_v01/sample_label_100k.csv --out results/analysis/prca_100k_v01 --boot 120 --jobs 10 --groups all,english,schinese
python scripts/steam_noncomp_boot_v01.py --labels data/labels_100k_v01/review_labels_42.csv --sample data/sample_label_100k_v01/sample_label_100k.csv --out results/analysis/noncomp_100k_v01 --groups all,english,schinese --boot 150 --jobs 8
```

`steam_prca_100k_v01.py` keeps the estimator and the type rule of `steam_prca_v01.py` and only changes how the
bootstrap is run: the design matrix is built once and resampled by row. `steam_noncomp_boot_v01.py` does the
same for the interaction model, resampling games as whole blocks.

## Checks a reader can run

| Check | Expected result | Where |
|---|---|---|
| Annotated sample | 100,000 reviews, 50,000 English and 50,000 Chinese, in 275 game-quarter cells across 21 games | `data/labels_100k_v01/` |
| Labels | 14 attributes × 3 polarities = 42 columns per review | `data/labels_100k_v01/review_labels_42.csv` |
| Human–machine agreement | Cohen's κ 0.709 (English), 0.726 (Chinese); mean human–human κ 0.851 | `results/analysis/label_validate_v01/` |
| Labeller choice | micro-F1 0.753 for the prompted LLM on the 790-review holdout, against 0.597 for BERT; the family benchmark is in the companion study, `upstream/gold_4000/` | `upstream/gold_4000/holdout42_comparison/` |
| Failure effect (unweighted, pooled) | `mb_fail` −2.294, 95% interval [−2.646, −1.759] | `results/analysis/noncomp_100k_v01/` |
| Asymmetry | interaction with praise 0.231 [−0.13, 0.59]; with criticism 1.357 [1.17, 1.49] | same |
| Marginal effect of a failure | −14.84 percentage points pooled; −4.03 English, −26.48 Chinese | `results/analysis/ame_100k_v01/` |
| Typology | must-be A01, A12; must-be on the penalty side A06, A11, A14; attractive A02–A04; performance A05, A09; one reversal A08; unidentifiable A07, A10; insufficient support A13 | `results/analysis/robustness_v01/typology_final*.csv` |
| Leave-one-game-out | `mb_fail` stays between −2.371 and −2.174 across all 21 fits (−2.293 in the full sample) and is negative in every one; the criticism interaction stays between 1.291 and 1.392, the praise interaction between 0.168 and 0.372 | `results/analysis/loo_game_v01/` |

## Layout

```text
scripts/                      analysis code, flat, one file per stage
data/                         text-free labels, sampling frames, codebook provenance
  codebook/                   attribute_provenance.csv: code, name, upstream source, boundary
results/
  analysis/                   one directory per estimation run
  logs/                       collection and inference logs
upstream/
  gold_4000/                  the annotation experiment and labeller benchmark behind Section 4.4
    splits/                   development and holdout review ids
    pre_adjudication/         agreement before adjudication
    tfidf_baseline_v01/       TF-IDF + logistic regression summaries and per-label metrics
    bert_base_uncased_holdout_fixed/  BERT-base frozen checkpoint results
    deberta_v01/, deberta_holdout_v02_fixed/  DeBERTa-v3 first and retrained runs
    holdout42_comparison/     paired BERT vs prompted-LLM comparison on the same 790 reviews
  steam1_taxonomy/            the contextual topic model that produced the attributes
    scripts/                  prepare_topic_dataset.py, run_bertopic.py, map_topics.py
    frozen_outputs/           topic_info_v3.csv, topic_mapping_v3.csv, bertopic_topics_v3.csv, topic_representative_docs_v3.csv
docs/                         data dictionary, topic-to-attribute notes, provenance notes, the dated working log,
                              and references_paper_b.md (the manuscript's reference list with DOIs)
```

## The upstream topic model, and why it is here

The attribute set is not derived in this paper; it is inherited from the companion taxonomy study, and this
repository carries that stage in full rather than by reference, because a codebook whose derivation cannot be
inspected is a codebook a reader has to take on trust.

The frozen outputs in `upstream/steam1_taxonomy/frozen_outputs/` are the ones the codebook was built from:
49,761 reviews segmented into 104,074 candidate sentences, of which 12,483 were in scope, yielding 102 topics and
2,232 outlier sentences (17.9%). `topic_mapping_v3.csv` records, for each topic, its identifier, its size, its
c-TF-IDF terms, the attribute it was mapped to, and whether it was kept. `topic_info_v3.csv` carries the topic
sizes and representation; `bertopic_topics_v3.csv` is the sentence-level assignment;
`topic_representative_docs_v3.csv` holds the representative sentences used when naming a topic. The naming
decisions — keep, split, merge, drop — are reported in the manuscript's Table 1 and traced to a topic in
`topic_mapping_v3.csv`.

Running this stage again requires the sentence-level input and the embedding model, so the scripts are supplied
as methodological source rather than as a one-command reproduction: `prepare_topic_dataset.py` builds the
sentence table, `run_bertopic.py` fits the model, and `map_topics.py` applies the mapping.

## Licence and citation

Code is released for review and replication. Cite the manuscript, not this repository, until it is published.