# Gold annotation and labeller benchmark (upstream)

This directory holds the archived annotation experiment behind the labeller choice in Section 4.4.
It is copied unchanged from the companion panel project (`Steam_Attribute_Gold_4000_v01`), so the
numbers quoted in the manuscript can be recomputed without access to that project.

## What the experiment is

- 4,000 Steam reviews annotated to 42 labels (14 attributes x 3 polarity states), drawn from the
  same game-quarter panel used in this paper.
- 3,200 development / 800 holdout, split within game-quarter (80/20), unclear cases removed;
  790 holdout reviews enter every comparison.
- 1,200 reviews were double coded, disagreements adjudicated (335), the rest single coded.

## Layout

| Path | Content |
|---|---|
| `final_summary.json` | gold label counts, label source mix (double-coded / single / adjudicated) |
| `gold_4000.csv` | the 4,000-review gold set with the final label strings |
| `splits/` | development and holdout text lists, split summary |
| `pre_adjudication/` | agreement before adjudication: exact-set agreement, Krippendorff alpha, per-label and per-pair agreement |
| `tfidf_baseline_v01/` | TF-IDF + logistic regression, per-label thresholds from grouped CV; summary and per-label metrics |
| `bert_base_uncased_holdout_fixed/` | BERT-base multi-label head, frozen checkpoint, 0.5 threshold |
| `deberta_v01/`, `deberta_holdout_v02_fixed/` | DeBERTa-v3, first run and retrained run |
| `holdout42_comparison/` | paired BERT vs DeepSeek comparison on the same 790 reviews, overall and per label |
| `steam_restore_attribute_splits.py` | script that rebuilds the splits from the gold file |

Model checkpoints are not included (0.4-0.7 GB each). The scripts that train the encoders live in
the companion project; the summaries here are the frozen outputs those scripts produced.

## Headline numbers

Same 790 holdout reviews, micro-F1 / macro-F1 over the 38 labels with gold positives:

| Candidate | Micro-F1 | Macro-F1 | Mean abs. prevalence bias (pp) |
|---|---|---|---|
| TF-IDF + logistic regression | 0.477 | 0.314 | -- |
| BERT-base (19 epochs) | 0.597 | 0.400 | 0.55 |
| DeBERTa-v3 first run (4 epochs) | 0.260 | 0.115 | -- |
| DeBERTa-v3 retrained (6 epochs) | 0.419 | 0.206 | -- |
| DeepSeek, frozen 42-label prompt, zero-shot | 0.753 | 0.558 | 0.43 |

The manuscript does not repeat this table; Section 4.4 refers to the companion study for the family
choice and reports here only the comparison of three prompt versions (base / fs1 / fs2), which is
the measurement decision this paper actually makes. That prompt comparison lives in
`results/analysis/label_validate_v01/prompt_comparison.csv`, with the label-version kappa runs in
`results/analysis/label_validate_v01/labels_validate_fs_v01/` and `.../labels_validate_fs2_v01/`.