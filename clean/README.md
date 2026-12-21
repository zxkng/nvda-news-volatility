# NVDA 新闻与波动率数据说明

原始文件保留在上级目录。直接运行 python clean_nvda.py 即可用现有官方稿件重建清洗表。若需更新稿件，先运行 python fetch_releases.py。依赖 pandas、numpy、openpyxl、requests、beautifulsoup4。release_urls.txt 来自 https://nvidianews.nvidia.com/sitemap.xml 的 financial-results 链接快照，下载脚本再按财年筛选。CSV 为 UTF-8 BOM，日期为 YYYY-MM-DD。

## 数据口径

- prices.csv 取 Excel 数值行情，按日期升序，检查日期唯一、工作日、正数及高低价边界。未对外部交易日历及行情逐笔复核。corporate_actions.csv 单列 20 次分红和 1 次拆股。收益使用原表 Adj Close，不再手工调整。
- news.csv 的 csv_row 对应原始 CSV 含表头的行号。headline 去掉 WSJ 尾标并规范空格。link 是原始 Google News 链接。price_close 仅匹配新闻日 Close，非交易日留空。mentions_nvda 是标题是否包含 NVIDIA 或 NVDA 的简单标记，未提及的 25 条可人工复核。未合并同一事件的多篇报道，也未核验所有标题发布日期和时区。
- excluded.csv 保留 11 条分红文字导致的重复匹配、3 个行情资料页和 2 条 2017 年记录。保留标题及链接各自唯一。5 条末尾新闻无后续行情，signal_date 留空。
- official_releases.csv 来自 NVIDIA Newsroom 的网页 article-body 文本，含表格转为的纯文本，未保留原版式和附件。公司稿件单列，不能当作对应 WSJ 报道或独立媒体意见。daily 中两个业绩标记按官网发布日期标识事件，未核实盘前盘后，仅用于事件分析。
- daily.csv 以 signal_date 对应的交易日为索引 date。假设新闻日期按美国市场日历理解，严格取新闻日之后的第一个交易日，在其收盘形成信号。周五至周日通常合并到周一。这会略过部分即时反应。n_news 为归入的标题数，n_direct 仅计明确提及公司者，n_news_5d 含当天及之前四个交易日。零表示文件未收录，不能推断当日没有新闻或情绪分歧为零。
- log_return 为相邻复权收盘价之比取自然对数。past_vol_20d 含当日，future_vol_5d 和 future_vol_20d 从下一交易日至 end_5d 或 end_20d，均为日对数收益样本标准差乘根号 252，0.30 即年化 30%。窗口不足留空。已用独立滑窗计算核对。连续日的未来窗口存在重叠。
- coverage.csv 按信号年份统计交易日、标题数、至少一条、两条和三条标题的天数。weekly.csv 以周五结束的自然周分组，将 signal_date 落在 first_session 到 cutoff 之间的标题合并，next_week_vol 用下一周实际交易日的日收益按同一方法年化，剔除没有下一周的末周。短周单独列出天数。周内 earnings 指当周正式财报发布。
 
## 后续研究

先逐条打分，再按信号日或周计算情绪分数样本标准差。单条新闻无法估计分歧。至少 3 条是覆盖率诊断的示例门槛。可用此前固定窗口内有效分歧的均值作为平时水平，排除当前期，历史不足留空。应关注报道数量、平均情绪、历史波动率、财报事件和样本集中度。现有数据仅代表单一来源的标题，早年稀疏，不能直接推断市场整体意见或因果关系。
