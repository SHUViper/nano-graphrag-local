[返回首页](../README.md)

# 配置与排障

以下命令在仓库根目录的 PowerShell 中运行，先按首页安装基础环境。参数通过当前终端的环境变量读取，重新打开终端即可清除本次临时设置。

## 换模型或后端

```powershell
ollama pull qwen2.5:14b-instruct
$env:OLLAMA_MODEL="qwen2.5:14b-instruct"
$env:RUN_TAG="jinshu_14b"
$env:SKIP_INSERT="false"
.\.venv\Scripts\python.exe run_demo.py
```

默认服务地址为 `http://127.0.0.1:11434`，可用 `OLLAMA_HOST` 覆盖。`RUNS` 默认为 1，`OLLAMA_SEED` 从 42 开始，重复实验时逐次加 1。代码默认分块大小为 1200，重叠 100，追加抽取 1 次。首页第 4 步显式覆盖这些值。

使用 Neo4j 时，先启动装有 Graph Data Science 插件的独立实验数据库。后端调用 `gds.graph.project`、`gds.leiden.write` 和 `gds.graph.drop`，需要相应执行权限。在浏览器里执行 `RETURN gds.version()` 可确认插件是否加载。

```powershell
$env:GRAPH_BACKEND="neo4j"
$env:NEO4J_URL="bolt://127.0.0.1:7687"
$env:NEO4J_USER="neo4j"
$env:NEO4J_PASSWORD=([System.Net.NetworkCredential]::new("", (Read-Host "Neo4j password" -AsSecureString))).Password
$env:RUN_TAG="jinshu_graph"
$env:SKIP_INSERT="false"
.\.venv\Scripts\python.exe run_demo.py
Remove-Item Env:NEO4J_PASSWORD
```

切回本地图时用 `$env:GRAPH_BACKEND="networkx"`，并设置新的 `RUN_TAG`。建议标签仅使用字母、数字和下划线。

## 换自己的资料

将获准使用的 PDF 或 DOCX 放进 `data/private/raw/`。该路径和运行缓存都由 .gitignore 排除。每个领域使用独立目录。

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[docs]"
.\.venv\Scripts\python.exe scripts/convert_docs_to_txt.py --input data/private/raw --output-dir data/private/company --recursive --pdf-backend pypdf
$env:BOOK_PATH="data/private/company"
$env:MAX_INPUT_CHARS="0"
$env:ENTITY_EXTRACTION_PROMPT="industry"
$env:QUERY="年报列出了哪些主要产品？请给出相关证据。"
$env:RUN_TAG="company_01"
$env:SKIP_INSERT="false"
.\.venv\Scripts\python.exe run_demo.py
```

已有 TXT 可跳过转换，`BOOK_PATH` 可指向单个文件或目录。目录模式按文件名排序，只拼接当前层的 TXT。扫描版 PDF 需要先做 OCR。科研文本用 `science`，古文用 `history`，自动选择用 `auto`。清洗自备《晋书》可运行：

```powershell
.\.venv\Scripts\python.exe scripts/prepare_jinshu.py --input data/private/jinshu.txt --output data/private/jinshu_clean.txt
```

## 检查环境

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\.venv\Scripts\python.exe scripts/check_results.py
```

| 现象 | 检查方式 |
| --- | --- |
| `py` 找不到 3.10 | 执行 `py -0p` 查看已安装解释器，或使用 Python 3.10 的完整路径创建环境 |
| 缺少 `ollama` 模块 | 在本项目虚拟环境执行 `python -m pip install -e .`，桌面 Ollama 与 Python 客户端需要分别安装 |
| 服务拒绝连接或找不到模型 | 用 `ollama list` 检查服务和模型标签。服务未运行时启动 Ollama 或执行 `ollama serve` |
| 分词测试首次超时 | 检查能否连接 `openaipublic.blob.core.windows.net` 获取词表，然后重跑测试 |
| 模型超时或内存不足 | 从 7B 和较短文本开始，必要时增加 `OLLAMA_TIMEOUT_SECONDS` |
| 复用索引时查不到内容 | 保持原工作目录、后端、标签、轮次及可读取的输入文件。先确认上一次建图生成了社区报告 |

基础安装使用 tiktoken 和 NetworkX。只有调用其他模块时才需要 `pip install -e ".[hf]"`、`".[hnsw]"` 或 `".[dspy]"` 对应的扩展。HNSW 在缺少预编译包时需要 C++ 编译工具。
