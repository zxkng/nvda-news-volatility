# NVDA 文本验证与 FinBERT 输入

在项目根目录执行 python prepare_finbert.py。依赖 numpy、pandas、pyarrow、tokenizers（运行版本 0.22.2）。finbert 目录保留本次使用的词表和配置，来自 https://huggingface.co/ProsusAI/finbert 。离线重跑无需下载。fetch_tokenizer.py 可从上游重新获取配置，可能改变版本。validation.json 记录本次词表哈希。未下载权重、未推断情绪。

## 文件

- headlines_core.csv 为核心标题，headlines.csv 包含全部宽口径标题。按 id 与 clean/expanded/headlines.csv 关联。按 signal_date 与 clean/expanded/daily.csv 的 date 关联，4 条期末标题没有匹配日。保留 date 作为原始新闻日期。
- headline、snippet、excerpt、text、nvda_sentences 分别是标题、摘要、内容片段、长文本和其中直接提及公司的句子。各自的 .parquet 文件按 id 保存非空文档。长文本没有来源字段和标题核心标记。这些字段相互重叠，不能合计为独立新闻。
- clean_text 统一 Unicode、弯引号、负号和空白，移除 URL 及损坏的替代字符。保留否定词、数字、标点及停用词。分词器按配置转小写，wordpieces 中 ## 表示续接子词。token_count 不含特殊符号，input_ids 包含首尾标记，CSV 中以 JSON 数组保存。
- 各字段的 _chunks.parquet 按 id 和从 0 开始的 chunk_index 存放模型输入。每段最多 510 个内容词元，优先在末尾 160 个词元内寻找句末标点，再加 [CLS] 和 [SEP]。段间无重叠。批处理时动态补齐并生成 attention_mask。多段文本需先汇总到文章级，避免长文被多次计数。
- review.csv 记录编码受损或含未知词元的文档和部分示例。包括汉字、表情等，未自动删除文章。token_summary.csv 提供每个字段的长度和异常统计。
- 内部核验覆盖源数据行数平衡、主键、核心子集、链接唯一性、交易日对齐、每日计数、对数收益、历史及未来波动率、窗口终点、词元分段还原、分段文件回读。未向媒体或交易所核实原始日期、转载关系和行情。标题数量和来源分布不均仍会影响跨年份比较。
