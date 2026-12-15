# 数据与实验产物

| 数据 | 展示实验输入 | 提示词 |
| --- | --- | --- |
| 历史 | [《晋书》清洗文本开头 30,000 个字符](jinshu_30000.txt)，以运行时缓存的实际输入为准 | `history` |
| 企业 | 武汉锐科光纤激光技术股份有限公司《2024 年年度报告摘要》 | `industry` |
| 科研 | 本地文件名为 `Perovskite solar cells.txt` 的英文综述文本 | `science` |

《晋书》原始电子文本末尾标注由流芳阁（lfglib.cn）整理校对。样本按实验边界截断，末尾可能不是完整句子。年报可按公司名称和年份在巨潮资讯网检索。综述文件缺少可靠的作者及 DOI 元数据，不能仅凭文件名确认版本。论文、年报原文件及其全文缓存未随仓库发布。代码许可证不覆盖第三方文本；社区报告由模型生成，引用事实请核对原文。

## 如何核对

- [sources.csv](sources.csv) 记录原项目三个语料目录下 15 个原文件的文件名、字节数和 SHA-256，包含其他年度、重复版本和补充资料。它是来源清单，不代表每个文件都参与了展示实验。
- [metrics.csv](../results/metrics.csv) 记录 9 个 `demo_*` 目录。`input_sha256` 对实际输入字符串按 UTF-8 编码后计算，原文件的编码、换行和截断都会影响结果。`original_run` 保留历史目录名。
- `chunks` 和 `reports` 分别是对应 JSON 字典的条目数。`nodes`、`edges` 统计最终 GraphML 元素数，和模型抽取日志的数量可能不同。
- `results/graphs` 与 `results/reports` 用 `run` 列关联。报告数不是准确率，也不必然等于独立社区数。发布产物用于查看和核对，不能代替 `runs/` 中的完整索引。
- [实验报告](../docs/final_experiment_report.md) 和[问答记录](../docs/experiment_result_table.md) 中的 `tests/yyf`、`tests/kuri`、`tests/ssq` 为旧路径。原始终端笔记及截图留在本地。新运行请按[配置指南](../docs/setup.md)设置输入。
