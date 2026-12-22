# Working log

This is the dated working log kept while the analysis was being built, starting 2026-12-17. It is not a guide:
numbers here are the ones that were on screen at the time, and some were later superseded. The authoritative
outputs are under `results/analysis/`.

It is kept for two reasons. First, it records the corrections that changed the analysis rather than the
presentation: the Firth score function was implemented with the wrong correction term, which flattened every
coefficient and pushed all fourteen attributes into `insufficient_support`; and the type rule was replaced,
because cutting the plane at the medians of the two slopes classified A07 — penalty 1.06 and reward 0, the most
asymmetric pair in the set — as indifferent, which inverts the finding. Second, it records why the sample was
enlarged from 30,000 to 100,000 reviews.

For how to run anything, see `scripts/README.md`.

---
# Steam_Attribute_Kano_Code

Paper B 的数据与测量代码。B 研究游戏体验属性的三因素类型（必须型/绩效型/魅力型）与
非补偿性，分析单元是**单条评论**，结果变量是**是否推荐**。

## 与 Paper A 的关系

| 项目 | Paper A（在审） | Paper B（本目录） |
|---|---|---|
| 语料 | 2025Q4–2026Q3，277,736 条，10 款游戏 | 同一语料，不重新爬取 |
| 抽样 | 每 game-quarter 125 非推荐 / 375 推荐，共 20,000（choice-based） | 每格按体量等比抽，共 30,000（语料简单随机样本） |
| 单元 | game-quarter | 单条评论 |
| 方法 | panel fsQCA | 加权/未加权 logit + 惩罚-奖励对比 |

两篇共用同一份原始语料、同一套 14 属性码本和同一条 42 标签提示词，但抽样设计、分析单元、
结果变量、理论框架、模型与结论均不同。B 不使用 A 的任何结果表、组态表或图。

## 文件

| 文件 | 作用 |
|---|---|
| `steam_sample_unstratified_v01.py` | 从已确认 complete 的窗口语料中抽样。`--mode proportional` 按格体量等比（默认，得到语料的无偏简单随机样本，无需权重）；`--mode equal` 每格等额（面板均衡，汇总率需加权） |
| `steam_label_42_v01.py` | 42 标签 DeepSeek 推理，resumable，输出逐条标签 CSV |
| `deepseek_prompt_42.txt` | 与 A 篇完全相同的 42 标签提示词（从 `Steam_Panel_fsQCA_Code/Steam_Quarter_42_Run` 复制） |
| `codebook_14.tsv` | 14 属性码本（同上） |

## 数据契约

`sample_unstratified.csv` 每行一条评论：

- 标识：`sample_id`, `review_id`, `app_id`, `game`, `period`
- 结果：`voted_up`（bool）
- 文本：`review_text`, `text_length`
- 控制变量：`playtime_forever`, `author_num_reviews`, `votes_up`, `votes_funny`,
  `weighted_vote_score`, `comment_count`, `steam_purchase`, `received_for_free`,
  `written_during_early_access`, `primarily_steam_deck`, `refunded`

`review_labels_42.csv` 每行一条评论：上述字段 + 42 个 0/1 标签列 + `n_labels`。

`sampling_frame.csv` 每个 game-quarter 一行：总体非空文本量、总体非推荐数与比例、
抽样数与其中非推荐数。用于需要时计算设计权重。

## 运行

```powershell
# 1) 抽样（秒级）
python steam_sample_unstratified_v01.py `
  --raw-root "<Paper A>\data\raw_window_2025Q4_2026Q3" `
  --out "<Paper B>\data\sample_srs_v01" `
  --mode proportional --target-total 30000

# 2) 推理（可断点续跑，重复执行只会补未完成的部分）
python steam_label_42_v01.py `
  --sample "<Paper B>\data\sample_srs_v01\sample_unstratified.csv" `
  --out "<Paper B>\data\labels_42_v01" `
  --run --workers 8
```

需要环境变量 `DEEPSEEK_API_KEY`。模型默认 `deepseek-flash`，与 A 篇一致。

## 完整性校验

- 抽样的输入语料必须是 `metadata.complete == true` 的快照，否则脚本直接报错。
- 语料总量必须等于 277,736（可用 `--no-total-check` 关闭，仅在换窗口时使用）。
- 推理完成后 `run_summary.json` 里 `missing` 应为 0；否则重跑同一命令续跑。

## 如果要扩展窗口（时间动态用，当前 B 不做）

采集脚本沿用 A 的终版 `Steam_Panel_fsQCA_Code/steam_collect_panel_window_v02.py`，
它支持任意窗口、断点续跑、按 appid 单跑：

```powershell
python steam_collect_panel_window_v02.py `
  --seed-root "<Paper A>\data\raw_window_2025Q4_2026Q3" `
  --out-root  "<新目录>\raw_window_2024Q4_2025Q3" `
  --start 2024-10-01 --end 2025-10-01 `
  --max-pages 200 --delay 2
```

要点：
- `--seed-root` 只用来枚举游戏目录，必须是已有目录；`--out-root` 必须是新目录，脚本会拒绝相同路径。
- `--max-pages` 是**本次运行**的页数上限（每页 100 条）。单次跑不完时会在 checkpoint 记录 cursor，
  重复执行同一命令即可续跑，直到 `complete: true`。
- 大游戏（Terraria 单年会到 5 万条以上）需要多轮；建议每轮 `--max-pages 200`，跑完检查 metadata。
- 窗口一旦确定就不要再改，`collect()` 会校验已有 checkpoint 的窗口参数是否一致。
## 2026-12-17 修正日志（PRCA / Firth）

1. **Firth 修正项写错（最关键）**。原实现用 `X'(y-p) + X'(h-0.5)`，正确形式是
   `sum_i [y_i - p_i + h_i(0.5 - p_i)] x_ij`（Heinze & Schemper 2002）。错版把截距
   硬拽到 −1.4（真实值 +3.54），全模型被压平，属性系数只剩 0.02–0.1，14 个属性全判
   `insufficient_support`。改后 A01:NEG = −2.26，该组预测推荐率 0.530 对上实际 0.531。
2. **求解器**：改回牛顿法 + 惩罚似然步长减半，收敛后 2.6 s/次（原 L-BFGS-B 约 98 s/次，
   500 次 bootstrap 要五小时）。牛顿失败时自动回退 L-BFGS-B。
3. **结果写入**：百度同步盘会临时占用输出文件，`to_csv` 在 bootstrap 全部算完后才报
   `PermissionError`，白跑一轮。改为 `safe_write_csv()`（临时文件 + `os.replace` + 重试）。
4. **类型判定规则换了**。原"惩罚/奖励中位数切四象限"把 A07（惩罚 1.06、奖励 0）判成
   indifferent——两个值都低于属性集中位数，故事完全反了。现规则：bootstrap 500 次里
   `penalty > reward` 的比例 ≥0.80 判 must_be，`reward > penalty` 比例 ≥0.80 判 attractive，
   其余判 performance（对称型）。`stability` 列即该比例。
5. **A13 整属性、A14 惩罚端支撑不足**：A13:POS 仅 5 次命中、A13:NEG 18 次、A14:NEG 22 次，
   低于 `--min-positive 30`，按声明规则不估计，标 `insufficient_support`，不硬凑类型。

复现命令（500 次 bootstrap 约 12 分钟）：

```powershell
python steam_prca_v01.py --labels "<Paper B>\data\labels_42_v01\review_labels_42.csv" `
  --sample "<Paper B>\data\sample_srs_v01\sample_unstratified.csv" `
  --out "<Paper B>\analysis\prca_firth_v01" --estimator firth --boot 500
```

## RQ3 非补偿性检验（steam_prca_noncomp_v01.py）

模型同主 PRCA（42 标签块 + 控制 + 季度），另加 `mb_fail`（A05/A06/A07/A08/A11 中至少
一项被负面提及）、`pos_other`/`neg_other`（非必须型属性的正/负提及计数）及其两个交互。

结果（500 次按游戏聚类 bootstrap）：

| 项 | 系数 | 95% 区间 |
|---|---|---|
| mb_fail 主效应 | −1.64 | [−2.95, −0.37] |
| mb_fail × pos_other | −0.32 | [−0.98, 0.48] |
| mb_fail × neg_other | +0.68 | [0.11, 1.17] |

读法：必须型失效是一次**分类式重罚**（含该情形的评论推荐率 65.7%，不含 96.9%）；一旦发生，
其余属性的作用一起缩小——正面提及的边际价值从 +1.37 降到 +1.05，负面提及的边际伤害缩小
0.68（后者区间不含零）。方向与"不可补偿"一致，但交互幅度在 1,366 条含失效的评论上
（其中 638 条另有正面提及）分辨不出。写作时按"判断饱和/去耦"处理，不要写成
"已证明非补偿"。

扩样估算：失效占比 4.55%，样本扩到 10 万条可把该交互的标准误从 0.25 压到约 0.14，
−0.32 才可能显著。

## 扩样采集（2026-12-17 起）

**为什么不是全量**：代理下实测 6 秒/页、每小时 6 万条，24 款双语全量需 83 小时。标注量固定
10 万，语料再大也不提高功效，需要的是"游戏×季度"格子覆盖。

**方案**：`steam_collect_cells_v01.py`，按 game × quarter × language 走格子，每格封顶
`--cap 1000`，同时记录该格真实总量 `total_cell`，供按比例抽样时还原权重。

**输出**：`data\cells_v01\<appid>_<name>__<language>\<quarter>.json`
（metadata 含 total_cell / collected / capped / cap）。

**已知偏差（必须写进论文）**：接口在格内按时间倒序返回，封顶的格子等于取了该季度末段；
`collected == total_cell` 的格子是全采、无此偏差。引用时按 `capped` 标记区分。

**采集脚本谱系**
- `Steam_Panel_fsQCA_Code\steam_collect_panel_window_v02.py` —— A 篇终版，未改动，A 语料由此复现。
- `..._v03.py` —— 在 v02 上加 `--language` 与 `--appids`，用于整窗采集新游戏。
- `steam_collect_cells_v01.py` —— 分格采集（本文件所用）。

**窗口**：2023Q3–2026Q4（14 季度），英文流 + 简中流各 22 款。

