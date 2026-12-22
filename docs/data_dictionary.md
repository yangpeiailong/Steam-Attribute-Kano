# Data dictionary

Everything here is text-free unless stated. Review text is not redistributed; `review_id` is the Steam
recommendation identifier and can be used to re-fetch a review through the public store API while it exists.

## data/labels_100k_v01/review_labels_42.csv

One row per reviewed review (100,000 rows). Metadata, then 42 binary label columns.

| Column | Meaning |
|---|---|
| `sample_id` | row identifier inside the annotated sample |
| `review_id` | Steam recommendation identifier |
| `app_id`, `game` | Steam application and the short name used in the manuscript |
| `period` | game-quarter the review belongs to, from release-anchored windows |
| `voted_up` | 1 recommended, 0 not recommended; the outcome of the judgement model |
| `text_length`, `playtime_forever`, `author_num_reviews`, `votes_up`, `comments` | review and author metadata carried through from the collection snapshot |
| `n_labels` | number of attribute labels switched on in this review |
| `A01:POS` … `A14:NEU` | 14 attributes × 3 polarities, from the prompted LLM with the fixed `fs2` prompt |

`A01:POS` means attribute A01 is praised in this review; `A01:NEG` that it is criticised; `A01:NEU` that it is
mentioned without evaluation. An attribute can be both praised and criticised in one review. The mapping from
attribute code to name, and the boundary of each attribute, is in `data/codebook/attribute_provenance.csv`.

## data/codebook/attribute_provenance.csv

15 rows: 14 attributes plus a header row of documentation. `steam1_table4_source` traces each attribute to the
issue taxonomy of the upstream study, `development_examples` names the review and sentence that anchored the
definition during annotation, `scope_and_boundary` states what the attribute covers and what it does not — the
boundary is what keeps neighbouring attributes from absorbing each other.

## data/sample_srs_v01/sampling_frame.csv

40 rows, one per game-quarter: population size, population not-recommended count and rate, sampled count, and
sampled not-recommended count. This is the frame used to build weights; `sampled` and `population` are what a
reader needs to reconstruct proportional weights for any cell.

## results/analysis/prca_100k_v01/

| File | Content |
|---|---|
| `prca_coefficients_{all,english,schinese}.csv` | praise slope and criticism slope per attribute, with standard errors, for the pooled sample and each language |
| `prca_bootstrap_{all,english,schinese}.csv` | game-clustered bootstrap replicates of both slopes |
| `kano_typology_{all,english,schinese}.csv` | the type read off each pair, with the share of bootstrap replicates supporting the penalty-over-reward or the reverse ordering |
| `prca_by_game.csv` | the same pairs estimated game by game |
| `prca_summary_100k.json` | run settings and row counts |

## results/analysis/noncomp_100k_v01/

| File | Content |
|---|---|
| `noncomp_terms_100k.csv` | coefficients of the interaction model: the failure flag, its interaction with praise, its interaction with criticism, plus the two slopes |
| `noncomp_bootstrap_{all,english,schinese}.csv` | percentiles of the same terms over the game-clustered bootstrap |
| `noncomp_summary_100k.json` | run settings |

## results/analysis/ame_100k_v01/ame_model4.csv

Average marginal effects for the interaction model, by group: `quantity` names the term, `value` the effect in
probability, `boot_lo`/`boot_hi` the percentile interval, `pct_*` the same in percentage points.

## results/analysis/label_validate_v01/prompt_comparison.csv

One row per prompt version and language: number of reviews compared, share of reviews where the human assigned
any label, share where the model did, mean Cohen's κ over the 42 labels, labels scored, recall, precision. This
is the table that fixed `fs2`.

## results/analysis/robustness_v01/

| File | Content |
|---|---|
| `typology_final.csv` | 28 rows: penalty, reward, identifiability index, interval bounds, positive and negative counts, support shares, the pre-registered type and the final type, and the `basis` string that says why |
| `typology_final_crossspec.csv` | 14 rows: the type under a game-fixed-effects and a no-fixed-effects specification, and whether the two agree |
| `identification_flags.csv` | 42 rows, attribute × language: positive count, share recommended among positives, count of negatives on the positive side, and the identifiability verdict |
| `weights_100k.csv` | per-review cell weight and its trimmed version |

## upstream/steam1_taxonomy/frozen_outputs/

| File | Content |
|---|---|
| `topic_info_v3.csv` | 103 rows: 102 topics plus the outlier topic −1, with size, c-TF-IDF representation and representative documents |
| `topic_mapping_v3.csv` | the same topics with the mapping decision: `issue_category`, `keep`, `patch_addressable`, `confidence`, `rationale` |
| `bertopic_topics_v3.csv` | sentence-level assignment, one row per candidate sentence |
| `topic_representative_docs_v3.csv` | the representative sentences quoted when a topic was named |

Reading these four together is how Table 1 of the manuscript is audited: each naming decision names a topic, and
each topic can be checked against its own terms, its size and its representative sentences.