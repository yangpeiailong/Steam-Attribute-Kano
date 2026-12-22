# Scripts

Code for the review-level study. Attributes are read out of review text by a prompted LLM against a frozen
14-attribute codebook; each attribute then gets a praise slope and a criticism slope, and the pair locates it in
a plane. The unit of analysis is the single review and the outcome is the verdict, `voted_up`.

## Relationship to the companion study

| | Companion paper | This paper |
|---|---|---|
| Unit | game-quarter | single review |
| Cases | 40 game-quarters, 10 games | 100,000 reviews, 21 games |
| Method | panel fsQCA | praise and criticism slopes, failure flag with two interactions, game-clustered bootstrap |
| Codebook | derived there | inherited unchanged |
| Results | none shared | — |

The two share the collection snapshot, the 42-label codebook and the labelling prompt. Nothing else is reused: no
result table, configuration or figure of the companion paper appears here.

## Order of execution

| Step | Script | Output |
|---|---|---|
| Collection | `steam_collect_cells_v03.py` | per-cell review files (not redistributed) |
| Sampling frame | `steam_panel_build_v01.py`, `steam_sample_weights_v01.py` | cell population and weights |
| Annotated sample | `steam_sample_label_100k_v01.py` | 100,000 reviews, English and Chinese in equal halves |
| Labelling | `steam_label_42_v01.py` + `deepseek_prompt_42.txt` | `review_labels_42.csv`, 42 binary columns |
| Prompt comparison | `steam_prompt_compare_v01.py`, `steam_label_validate_v01.py` | `prompt_comparison.csv` |
| Reliability | `steam_intercoder_kappa_v01.py`, `steam_kappa_check_v01.py` | human–machine and human–human κ |
| Type model | `steam_prca_100k_v01.py` | slopes, bootstrap replicates, typology |
| Type rule | `steam_typology_rule_v01.py` | identifiability flags, final typology |
| Non-compensation | `steam_noncomp_100k_v01.py`, `steam_noncomp_boot_v01.py` | interaction terms and their intervals |
| Marginal effects | `steam_ame_v01.py` | average marginal effects |
| Robustness | `steam_robustness_master_v01.py`, `steam_robustness_table_v01.py` | cross-specification tables |

Each script documents its own flags in its module docstring and takes `--labels`, `--sample` and `--out` where it
needs them, so the working directory is not baked in. Inference scripts are resumable: they skip labels already
written, which is what makes a 100,000-review run survivable.

## Sampling, and why the pooled model carries no weights

A cell is one game in one quarter of its release-anchored life. Reviews enter the maturity window only if they
were written at least 90 days after release, since launch-window reviews come from a different population. The
annotated sample draws from each usable cell with a floor of 100 reviews, the remainder allocated in proportion
to cell size, split evenly between English and Chinese.

Because the allocation is proportional rather than equal, the sample is a scaled copy of the population and the
pooled estimates need no weights. The weighted specification is a robustness check, not the main specification;
its weights are in `results/analysis/robustness_v01/weights_100k.csv`.

The labelled file covers 21 games and 275 game-quarters, and 91.8% of its reviews are recommendations. That
imbalance is the substantive constraint on the paper: a praised attribute has few counter-examples among
non-recommendations, so the reward slope of a rarely criticised attribute cannot be estimated well. The
`n_pos >= 100` and `n_pos_nonrecommend >= 30` thresholds in `steam_typology_rule_v01.py` exist for that reason
and are fixed before any type is read.

## Prompt versions

Three versions were compared before any estimation: the base prompt (`deepseek_prompt_42.txt`), a version with
sharper boundary rules, and a Chinese few-shot version (`deepseek_prompt_42_zh_fewshot.txt`). Agreement with the
human annotation for each version and language is in `results/analysis/label_validate_v01/prompt_comparison.csv`.
The fixed version is the third, and every label here was produced with it.

## Conventions

- Python 3.12 throughout; paths are arguments, not constants.
- `codebook_14.tsv` lists the fourteen attributes with the boundary statement for each, identical to
  `data/codebook/attribute_provenance.csv`.
- `chain_zh_after_en.ps1` and `steam_watchdog.ps1` are operational only: they chain the Chinese labelling run
  after the English one and restart it if it dies. They are kept because the run took days, not because they are
  part of the analysis.
- Labelling calls a commercial API and needs the corresponding key in the environment. No key is stored here.
- `docs/lab_notes.md` is the dated log kept while the analysis was built, including the two corrections that
  changed the estimates. Read it before wondering why an intermediate file disagrees with the manuscript.