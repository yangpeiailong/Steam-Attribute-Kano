"""量一下标注成本：评论长度、token 估计、10 万条的用量与耗时。

token 估算按经验系数: 英文约 4 字符/token, 中文约 1.6 字符/token
(提示词 2,871 字符, 中英混排按 3.5 字符/token 算约 820 tokens)。
"""
import json
import random
from pathlib import Path

ROOT = Path(r"D:\BaiduSyncdisk\成都理工大学重要文件夹\2026年论文\Steam_Research"
            r"\Paper_B_Attribute_Kano\data\raw_full_2023Q3_2026Q4")
random.seed(7)

def sample(language, files=12, rows=600):
    folders = [p for p in ROOT.iterdir() if p.is_dir() and p.name.endswith(f"__{language}")]
    lengths = []
    for folder in random.sample(folders, min(files, len(folders))):
        cells = sorted(folder.glob("*.jsonl"))
        if not cells:
            continue
        path = random.choice(cells)
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                if not line.strip():
                    continue
                lengths.append(len(json.loads(line).get("review") or ""))
                if len(lengths) >= rows:
                    break
        if len(lengths) >= rows:
            break
    lengths.sort()
    mean = sum(lengths) / len(lengths)
    median = lengths[len(lengths) // 2]
    p90 = lengths[int(len(lengths) * 0.9)]
    return mean, median, p90, len(lengths)

PROMPT_TOKENS = 820

for language, chars_per_token in (("english", 4.0), ("schinese", 1.6)):
    mean, median, p90, n = sample(language)
    review_tokens = mean / chars_per_token
    out_tokens = 300          # 每条约 14 属性 × 提及, JSON 输出经验值
    per_review = PROMPT_TOKENS + review_tokens
    print(f"{language}: n={n} 均长 {mean:.0f} 字符 (中位 {median}, p90 {p90})")
    print(f"  单条输入约 {per_review:.0f} tokens, 输出约 {out_tokens} tokens")
    for count in (100_000,):
        pin = per_review * count / 1_000_000
        pout = out_tokens * count / 1_000_000
        print(f"  {count:,} 条 => 输入 {pin:.0f}M tokens, 输出 {pout:.0f}M tokens")
        for price_in, price_out, tag in ((0.5, 2.0, "低价档"), (2.0, 8.0, "中价档")):
            cost = pin * price_in + pout * price_out
            print(f"    按 输入{price_in}元/M + 输出{price_out}元/M ({tag}): {cost:.0f} 元")