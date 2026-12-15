# nano-graphrag-local

**用本地 Qwen 模型构建知识图谱，对比企业年报、钙钛矿综述与《晋书》三类文本的全局问答。**

同一篇钙钛矿综述，用 Qwen2.5 7B 跑了两次。NetworkX 生成 9 份社区报告，Neo4j 生成 210 份。报告多了，回答就更准确吗？这个项目保留了从图结构、社区报告到问答核对的记录，方便逐条查看哪些事实被保留、遗漏或误读。

[实验报告](docs/final_experiment_report.md) · [问答与核对记录](docs/experiment_result_table.md) · [实验指标 CSV](results/metrics.csv) · [数据说明](data/README.md)

## 实验一览

| 输入 | Qwen2.5 | 后端 | 文本块 | 节点 | 边 | 社区报告 |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| 锐科激光 2024 年报摘要 | 7B | NetworkX | 7 | 53 | 27 | 1 |
| 同上 | 7B | Neo4j | 7 | — | — | 26 |
| 同上 | 14B | NetworkX | 7 | 47 | 34 | 2 |
| 年报摘要，较短输入 | 14B | Neo4j | 7 | — | — | 13 |
| Perovskite solar cells | 7B | NetworkX | 19 | 222 | 47 | 9 |
| 同上 | 7B | Neo4j | 19 | — | — | 210 |
| 同上 | 14B | NetworkX | 19 | 264 | 72 | 4 |
| 《晋书》前 30,000 字符 | 7B | NetworkX | 35 | 598 | 100 | 8 |
| 同上 | 14B | NetworkX | 35 | 546 | 109 | 12 |

节点和边按 [GraphML 文件](results/graphs) 统计。Neo4j 图保存在原数据库中，表格用「—」表示未随仓库发布，历史查询值见实验报告。年报 14B + Neo4j 使用了 29,940 个字符，其余三次为 30,790 个字符。每种配置只展示一次运行，不能据此确定后端或模型优劣。

## 只看结果

使用 Python 3.10，在仓库根目录执行以下命令即可校验样本、6 张图和 9 组[社区报告](results/reports)。此步骤只用 Python 标准库。

```powershell
python scripts/check_results.py
```

可用 Gephi 打开 [《晋书》7B 图谱](results/graphs/jinshu_qwen7b_networkx.graphml)，再对照[对应的社区摘要](results/reports/jinshu_qwen7b_networkx.json)和[原文节选](data/jinshu_30000.txt)。

## 本地运行

下面以 Windows PowerShell 为例。参考环境为 Python 3.10.11 64 位。下载 [Python](https://www.python.org/downloads/) 和 [Ollama](https://ollama.com/download)，解压项目后进入包含 `run_demo.py` 的目录。

### 1. 安装依赖

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e .
```

最后一条会安装当前源码并读取 [requirements.txt](requirements.txt) 中的直接依赖。请在独立环境运行，避免和同名上游模块混用。macOS / Linux 可用 `python3.10 -m venv .venv`，之后将解释器路径换成 `.venv/bin/python`，环境变量使用 `export NAME=value`。

### 2. 下载模型

打开 Ollama，确认服务运行后执行：

```powershell
ollama pull qwen2.5:7b-instruct
ollama list
```

模型由 Ollama 单独管理。首次分词时，`tiktoken` 还会下载并缓存 `o200k_base` 词表。默认用 Ollama 完成推理，只做 global 查询，无需 OpenAI API Key、向量模型或 Neo4j 服务。

### 3. 先跑一小段《晋书》

```powershell
$env:MAX_INPUT_CHARS="2000"
$env:RUN_TAG="jinshu_smoke"
$env:QUERY="司马懿的字是什么？他是哪里人？"
.\.venv\Scripts\python.exe run_demo.py
```

终端会打印模型、输入长度、选用的提示词和回答。查看 `runs/jinshu_smoke_networkx_r1/` 下的 GraphML、文本块与社区报告。原文开头写着「字仲达，河内温县孝敬里人」，可以据此核对回答。短样本可能形成不了有效社区，此时可增加输入长度。

### 4. 跑完整样本

```powershell
$env:MAX_INPUT_CHARS="0"
$env:RUN_TAG="jinshu_7b_full"
$env:CHUNK_TOKEN_SIZE="1000"
$env:CHUNK_OVERLAP_TOKEN_SIZE="80"
$env:ENTITY_EXTRACT_MAX_GLEANING="0"
$env:OLLAMA_TIMEOUT_SECONDS="900"
$env:OLLAMA_NUM_PREDICT="768"
.\.venv\Scripts\python.exe run_demo.py
```

这是实验笔记中的常用参数。历史运行没有完整的逐次配置快照，输出可能不同。更换输入、模型或分块参数时请更换 `RUN_TAG`。完整建图后保留原配置，设置 `$env:SKIP_INSERT="true"` 并更改 `QUERY` 即可复用索引；下一次建图前恢复 `false`。

## 项目结构

| 路径 | 内容 |
| --- | --- |
| [run_demo.py](run_demo.py) | 文本读取、提示词选择、Ollama 重试、建图与问答 |
| [nano_graphrag/](nano_graphrag) | 抽取、关系合并、社区发现、存储与检索 |
| [scripts/](scripts) | PDF / DOCX 转换、古籍清洗与结果校验 |
| [data/](data) | 《晋书》样本、原始文件清单和校验值 |
| [results/](results) | 9 组实验指标、图谱和社区报告 |
| [docs/](docs) | 配置指南、实验分析、问答记录 |
| [tests/](tests) | JSON 解析与文本分块测试 |

[更多配置与常见问题](docs/setup.md) 包括 14B 模型、Neo4j、文档转换和测试命令。

## 上游与许可

基于 [Gustavo Ye 的 nano-graphrag](https://github.com/gusye1234/nano-graphrag/tree/acb35c0) 的本地工作副本，包含本地未提交的核心修改、领域提示词、Ollama 运行入口与多领域实验。代码沿用 [MIT 许可证](LICENSE)。数据的来源和使用范围见[数据说明](data/README.md)。
