# NVDA 新闻情绪分歧与未来股价波动率

研究问题是 NVIDIA 的新闻情绪分歧高于自身平常水平时，未来股票波动率是否更高。

目前已完成数据清洗、交易日对齐、波动率计算和 FinBERT 分词。尚未估计情绪得分或检验预测关系。

## 主要结果

- [扩充后的日频数据](clean/expanded/daily.csv) 覆盖 1,246 个交易日，包含未来 5 日、20 日年化波动率。
- [核心标题与模型输入](processed/headlines_core.csv) 共 3,485 条，3,481 条可匹配后续交易日。按 signal_date 与日频数据的 date 关联。
- [验证结果](processed/validation.json) 中有 170 天至少包含 3 条核心标题且未来 5 日波动率完整，其中 128 天至少涉及两个来源标签。聚合平台标签可能对应同一报道。
- [年度覆盖](clean/expanded/coverage.csv) 显示样本集中于 2025 年。早期长文本与标题可能重叠，不能直接合并计数。
- [分词统计](processed/token_summary.csv) 和 [分词说明](processed/README.md) 记录分段与异常处理。

## 复现

使用 Python 3.13，在仓库根目录运行 pip install -r requirements.txt。仓库保留分析结果、处理后的标题和代码。原始输入、第三方新闻长文本及其可还原分词未纳入版本控制。各阶段说明中的部分文件需在本地生成。

1. 将原始 NVDA_2022_2026.xlsx 和 nvda_news_with_price(1).csv 放在根目录。运行 python fetch_releases.py 和 python clean_nvda.py 生成基础表，详见 [基础清洗说明](clean/README.md)。
2. 在 candidates 目录放置下表中的原始下载文件。运行 python clean_downloads.py，详见 [扩充说明](clean/expanded/README.md)。screen_news.py 仅用于早期筛选。
3. 运行 python prepare_finbert.py 验证并分词。仓库内已有词表，fetch_tokenizer.py 仅在需要重新下载时使用。模型来源为 [ProsusAI/finbert](https://huggingface.co/ProsusAI/finbert)。

| 数据源 | 本地文件名 |
|---|---|
| [Stock NVDA](https://huggingface.co/datasets/achang/stock_nvda) | stock_nvda.parquet |
| [Atradebot](https://huggingface.co/datasets/achang/atradebot_collect_01_to_09_2025) | atradebot_collect_01_to_09_2025.parquet |
| [Financial News 2024](https://huggingface.co/datasets/m-ric/financial-news-2024) | financial-news-2024.parquet |
| [Tech Stocks News](https://huggingface.co/datasets/David-Chew-HL/Tech-Stocks-News) | Tech-Stocks-News.csv |
