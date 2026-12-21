# NVDA 扩充样本

在项目根目录执行 python clean_downloads.py。输入为 candidates 下的三份 Parquet、Tech-Stocks-News.csv、clean/news.csv 和 clean/daily.csv。依赖 pandas 与 pyarrow。未使用上轮候选 CSV 作为输入，原始文件及之前清洗结果保留。日期范围 2022-01-01 至最后行情日 2026-12-18。未追加公司稿件。所有输出均为 UTF-8 BOM。

## 选样与核查

- input_counts.csv 记录各阶段行数。仅保留标题或长文本出现 NVIDIA 或独立词 NVDA 的记录。WSJ 输入已按上一阶段清洗，559 条中 25 条未直接提及，另有 1 条晚于行情截止日。ID 由文件名和从 0 开始的数据行索引组成，WSJ 用原始 CSV 行号。reported_date 保存解析前的日期值，未推定时区。
- headlines.csv 为宽口径标题样本。统一 Unicode、HTML 实体、空白和部分来源名称。Atradebot 缺少 date 时使用 Date。snippet 是原始摘要，excerpt 是去掉固定前缀的内容片段，不保证完整。来源标签可能是聚合平台。repeated_title 标出保留样本中的同名标题。
- headline_exclusions.csv 列出 7304 行直接相关标题中排除的 3098 行。同一链接跨日期的 7 组共 61 行全部隔离，另隔离 2 行编码损坏及 1 行超出 Atradebot 标称年份的数据。其余按日期顺序，优先同日 WSJ、来源已知记录。相同非空链接全期去重，规范化同名标题距最近保留日不超过 3 个自然日去重。duplicate_of 指向保留行。上轮候选按全期标题去重，本轮允许不同日期的同名报道，因此不能直接相加。
- headlines_core.csv 仅保留有来源标签且未被标为后续近似稿的标题。相隔不超过 3 天，规范化相邻双词集合各至少 5 项且 Jaccard 相似度达到 0.70，标记后出现者 similar_to。宽口径保留这些行供复核。近似判别可能误伤更新稿，也不能排除全部转载。缺失来源的 678 条均来自 financial-news-2024。核心样本不是唯一可用口径，建议同时报告宽口径结果。
- long_text.csv 单独保留 Tech-Stocks-News 正文型文本。text 是清理后的长文本，nvda_sentences 是按标点切句后直接提及公司的句子，可能丢失上下文。mentions 为匹配次数，lead_mention 为前 500 字符包含关键词。全文规范化后完全重复的行记录在 text_duplicates.csv。近似阈值为 0.80，只标记。长文本缺少可靠标题和原文链接，无法与标题库逐篇排重，切勿合计为独立报道数。
- daily.csv 继承原股价面板的收益和波动率定义，按严格晚于新闻日期的首个交易日 signal_date 汇总。以该日收盘为预测起点。4 条末尾标题无后续行情，保留但不计入面板。n_headlines 和 n_core 为宽、核心标题数，n_texts 和 n_lead_texts 为长文本与开头提及且未标为后续近似稿的长文本数。n_source_labels 统计核心标题不同来源标签。未收录不代表当天没有新闻。
- coverage.csv 按信号年份统计。days_2、days_3 为核心标题至少 2、3 条的交易日数，days_3_multi 还要求至少两个来源标签，days_3_vol5 还要求未来五日波动率可用。门槛是样本诊断选择。未计算情绪或做预测检验。2025 年核心标题集中，2024 年缺来源，2026 年仅 WSJ，跨年比较需考虑来源构成变化。
