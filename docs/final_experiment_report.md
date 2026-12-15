# 基于 nano-graphrag 的轻量级 GraphRAG 多领域实验报告

## 1. 实验目标

本实验基于 `nano-graphrag` 复现轻量级 GraphRAG 流程，并将其应用到企业年报、科研综述和历史文本三个方向。实验重点不是单纯运行代码，而是观察以下问题：

- 不同领域文本是否能稳定抽取实体和关系。
- 领域 prompt 是否会影响关系抽取质量。
- NetworkX 与 Neo4j 两种图后端在图构建、社区划分和问答表现上的差异。
- qwen2.5:7b-instruct 与 qwen2.5:14b-instruct 在抽取和问答上的差异。
- GraphRAG 回答是否真实可靠，是否存在漏答或幻觉。

## 2. GraphRAG 流程

本实验使用的流程如下：

```text
原始文档
-> 文本切分 chunks
-> LLM 抽取 entities 和 relationships
-> 写入图后端 NetworkX 或 Neo4j
-> Leiden 社区发现
-> 生成 community reports
-> global query 基于 community reports 综合回答问题
```

本实验主要使用 `global` 模式：

```text
global query 主要依赖 community reports，而不是直接读取全部原文。
```

因此，回答质量很大程度取决于：

- 实体和关系是否抽取充分。
- 社区划分是否合理。
- community reports 是否保留了问题所需细节。

## 3. 代码修改与实现配置

### 3.1 Ollama 本地模型替代 OpenAI API

最初使用 OpenAI API 时遇到 429 和额度问题，因此改为本地 Ollama 模型。

主要使用模型：

- `qwen2.5:7b-instruct`
- `qwen2.5:14b-instruct`

`run_demo.py` 中通过环境变量控制模型：

```python
MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b-instruct")
```

为了避免本地请求被 VPN 或代理干扰，Ollama 客户端设置为：

```python
OLLAMA_CLIENT = ollama.AsyncClient(
    host=os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434"),
    trust_env=False,
)
```

### 3.2 支持目录批量读取

`BOOK_PATH` 可以指向单个 `.txt` 文件，也可以指向一个目录。如果是目录，程序会自动合并目录下所有 `.txt` 文件，并在每段前加入来源标识。

这样可以支持：

```text
tests/kuri/kuri_raw
tests/ssq/ssq_raw
```

这类多文件输入。

### 3.3 领域 Prompt

根据不同领域，加入三类 prompt：

| Prompt | 适用数据 | 主要实体 |
|---|---|---|
| `industry` | 企业年报、审计报告 | company、product、technology、financial_metric、risk_event 等 |
| `science` | 科研综述、论文文本 | material、device_structure、process、metric、mechanism 等 |
| `history/classical` | 古文、历史文本 | person、office、regime、geo、event 等 |

古文 prompt 后来加入 few-shot 示例，明确要求输出：

```text
("relationship"<|>"source"<|>"target"<|>"description"<|>score)
```

该修改解决了早期《晋书》实验中“有实体、无关系”的问题。

### 3.4 常用实验环境变量

```powershell
$env:BOOK_ENCODING="auto"
$env:QUERY_MODE="global"
$env:SKIP_INSERT="false"
$env:CHUNK_TOKEN_SIZE="1000"
$env:CHUNK_OVERLAP_TOKEN_SIZE="80"
$env:ENTITY_EXTRACT_MAX_GLEANING="0"
$env:OLLAMA_TIMEOUT_SECONDS="900"
$env:OLLAMA_NUM_PREDICT="768"
```

Neo4j 配置：

```powershell
$env:GRAPH_BACKEND="neo4j"
$env:NEO4J_URL="bolt://127.0.0.1:7687"
$env:NEO4J_USER="neo4j"
$env:NEO4J_PASSWORD=([System.Net.NetworkCredential]::new("", (Read-Host "Neo4j password" -AsSecureString))).Password
```

query-only 模式：

```powershell
$env:SKIP_INSERT="true"
```

该模式不会重新建图，只会读取已有 `runs` 目录中的结果进行问答。

## 4. 实验数据

### 4.1 企业年报 kuri

数据文件：

```text
tests/kuri/kuri_raw/锐科激光：2024年年度报告摘要.txt
```

实验目标：

```text
验证企业年报中公司、产品、技术、财务指标和应用场景之间的关系抽取效果。
```

### 4.2 科研综述 ssq

数据文件：

```text
tests/ssq/ssq_raw/Perovskite solar cells.txt
```

实验目标：

```text
验证科研文本中材料、器件结构、工艺、性能指标、稳定性问题之间的关系抽取效果。
```

### 4.3 历史文本 jinshu

数据文件：

```text
tests/yyf/jinshu_clean.txt
```

实验范围：

```text
前 30000 字
```

实验目标：

```text
验证古文文本中人物、官职、政权、地点、事件之间的关系抽取能力。
```

## 5. 基础构图实验结果

### 5.1 单文件展示实验

| 实验方向 | 模型 | 后端 | Chunks | Entities | Relations | Nodes | Edges | Reports | 说明 |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| kuri | qwen2.5:7b | NetworkX | 7 | 61 | 27 | 53 | 27 | 1 | 图集中，适合快速演示 |
| kuri | qwen2.5:7b | Neo4j | 7 | 61 | 27 | 53 | 27 | 26 | 社区更细，modularity=0.082 |
| kuri | qwen2.5:14b | NetworkX | 7 | 56 | 35 | 47 | 34 | 2 | 边更多，节点更少 |
| kuri | qwen2.5:14b | Neo4j | 7 | 51 | 34 | 45 | 34 | 13 | 社区更少，modularity=0.379 |
| ssq | qwen2.5:7b | NetworkX | 19 | 239 | 48 | 222 | 47 | 9 | 两层社区：5 + 4 |
| ssq | qwen2.5:7b | Neo4j | 19 | 239 | 48 | 224 | 52 | 210 | reports 很多，召回强但耗时 |
| ssq | qwen2.5:14b | NetworkX | 19 | 285 | 72 | 264 | 72 | 4 | 边更多，但 reports 少 |
| jinshu | qwen2.5:7b | NetworkX | 35 | 720 | 101 | 598 | 100 | 8 | prompt 修复后抽出关系 |
| jinshu | qwen2.5:14b | NetworkX | 35 | 667 | 113 | 546 | 109 | 12 | 关系略多，但仍有幻觉 |

### 5.2 全量实验记录

| 实验方向 | 数据范围 | 模型 | 后端 | Chunks | Entities | Relations | Reports / Communities | 状态 |
|---|---|---|---|---:|---:|---:|---:|---|
| kuri | `kuri_raw` 全量 | qwen2.5:7b | Neo4j | 111 | 757 | 575 | 217 | 成功完成 |
| ssq | `ssq_raw` 全量 | qwen2.5:7b | Neo4j | 71 | 869 | 237 | 541 communities，reports 超过 600 | 中途暂停 |

全量实验说明：

- kuri 全量实验可作为完整企业知识图谱案例。
- ssq 全量实验 community reports 过多，本地 Ollama 生成成本很高，不适合课堂演示。

## 6. 问答评测设计

每个方向设计 3 个问题：

### 6.1 kuri 问题

```text
1. 锐科激光 2024 年报摘要中提到的六大类激光器产品分别是什么？它们各自对应哪些主要应用场景？
2. 年报中单模万瓦激光器 RW-SM10K、高脉冲能量纳秒光纤激光器 P3000 和极致风冷 2000W 光纤激光器分别体现了锐科激光哪些技术能力和应用方向？
3. 从业务、产品应用、审计意见和利润分配方案看，锐科激光 2024 年的经营状态可以如何概括？
```

### 6.2 ssq 问题

```text
1. 文中如何解释 ABX3 钙钛矿组成、A/B/X 位点调控与 PSC 性能之间的关系？
2. one-step spin coating、two-step spin coating、thermal annealing 和 MACl/solvent engineering 分别如何影响 FAPbI3 钙钛矿薄膜质量和相稳定性？
3. 文中认为 PSC 商业化面临哪些稳定性和环境问题？对应的优化方向有哪些？
```

### 6.3 jinshu 问题

```text
1. 这段《晋书》中司马懿有哪些主要身份、官职和封爵变化？
2. 文本中司马懿与曹操、魏文帝、孙权、刘备、诸葛亮、孟达之间分别体现出哪些政治或军事关系？
3. 从这段文本看，司马懿的主要政治军事作用可以如何概括？请结合人物、政权、地点和事件关系回答。
```

## 7. 源文事实核对

### 7.1 kuri 源文关键事实

源文明确写到：

- 六大类产品为连续光纤激光器、脉冲光纤激光器、准连续光纤激光器、窄线宽光纤激光器、直接半导体激光器、超快激光器。
- RW-SM10K：平均输出功率最大 10kW，应用于汽车、新能源、3D 打印、目标毁伤等。
- P3000：平均输出功率最高 3kW，应用于汽车、新能源、航空航天、轨道交通等。
- 极致风冷 2000W 光纤激光器：具备健康管理系统，适用于航空航天、汽车制造、医疗器械、家装、新能源动力电池等。
- 审计意见为标准无保留意见。
- 利润分配方案为每 10 股派发现金红利 0.18 元。
- 营业收入同比 -13.11%，归属于上市公司股东的净利润同比 -38.24%。
- 万瓦以上激光器出货量近 6800 台，同比增长超 20%。

### 7.2 ssq 源文关键事实

源文明确写到：

- PSC 最高认证 PCE 为 26.7%。
- ABX3 中 A 为有机或无机阳离子，B 为金属阳离子，X 为卤素阴离子。
- A/B/X 组分和比例影响吸收特性、薄膜质量、PCE 和稳定性。
- FAPbI3 具有约 1.48 eV 窄带隙，但室温下 α 相容易向 δ 相转变。
- MACl 可促进中间 α-FAPbI3 形成，并在退火中挥发，留下高结晶、相纯 α-FAPbI3。
- one-step spin coating 依赖反溶剂滴加和成核/晶体生长控制。
- two-step spin coating 依赖 PbI2 层与有机铵盐反应，关键是控制晶体生长和完全转化。
- thermal annealing 对 FAPbI3 和 CsPbI3 从 δ 相到 α 相转变很重要。
- 商业化稳定性问题包括 heat、light、moisture、mechanical stress、ion migration、phase segregation。
- 环境问题包括 lead toxicity、organic solvents、recyclability。
- perovskite-silicon tandem cells 可减少最高 45% CO2 排放。
- 全球 PSC 市场预计 2030 年达 US$6.6 billion，2022-2030 CAGR 为 32.4%。

### 7.3 jinshu 源文关键事实

前 30000 字主要围绕司马懿：

- 司马懿，字仲达，河内温县人。
- 曹操征辟司马懿，司马懿起初辞让，后就职。
- 曾任黄门侍郎、议郎、丞相东曹属、主簿、太子中庶子、军司马等。
- 魏文帝即位后，司马懿封河津亭侯，转丞相长史，后为尚书、督军、御史中丞，封安国乡侯。
- 后迁骠骑将军、大将军、太尉等。
- 与曹操、魏文帝主要是君臣和政治任用关系。
- 与孟达有明确敌对军事关系，司马懿攻破上庸并斩孟达。
- 与诸葛亮有明确军事对峙关系。

## 8. 问答结果分析

### 8.1 kuri 问答分析

#### qwen7b + NetworkX

优点：

- 能围绕企业产品和技术做基本回答。

问题：

- 六大类产品问题只回答了三类，明显漏答。
- 将部分应用场景泛化或说错。
- 财务问题中称营业收入和净利润增长，与源文同比下降相反。

评价：

```text
回答可读性尚可，但事实可靠性不足，尤其不适合直接用于财务分析。
```

#### qwen7b + Neo4j

优点：

- 对具体产品名称召回更强。
- RW-SM10K、P3000、2000W 等具体产品问题回答较好。

问题：

- 六大类产品问题答成了多个具体新产品，答偏了问题。
- 综合经营状态问题回答失败。

评价：

```text
Neo4j reports 更细，产品召回强，但跨审计、分红、财务的综合题不稳定。
```

#### qwen14b + NetworkX

优点：

- 六大类产品识别明显优于 7b。
- 结构化表达更好。

问题：

- 部分应用场景仍存在错配。
- 具体产品问题回答失败。
- 综合题漏掉营业收入、净利润同比下降和现金分红细节。

评价：

```text
14b 提升了分类问题质量，但不能保证所有细节题都能回答。
```

#### qwen14b + Neo4j

优点：

- 综合表现最好。
- 能正确召回 60kW、80kW、100kW、120kW、200kW、6800 台、同比超 20% 等数字。
- 能较好解释 RW-SM10K、P3000、2000W 的技术能力。

问题：

- 六大类产品应用场景仍有少量错配。
- 经营状态回答偏正面，缺少营业收入和净利润同比下降信息。
- 没有明确提到每 10 股派发 0.18 元。

评价：

```text
kuri 方向最推荐展示 qwen14b + Neo4j，同时人工补充财务同比下降和分红细节。
```

### 8.2 ssq 问答分析

#### qwen7b + NetworkX

优点：

- 对 FAPbI3 薄膜工艺问题能给出基本回答。

问题：

- ABX3 问题回答失败，因为 NetworkX reports 没覆盖 ABX。
- 商业化问题回答过窄，只强调 FAPbI3 相变，漏掉离子迁移、相分离、湿热光机械应力、铅毒性、溶剂、回收等。

评价：

```text
NetworkX reports 少，适合概览，不适合细节科学问题。
```

#### qwen7b + Neo4j

优点：

- ABX3 问题能够回答，说明 Neo4j reports 召回更强。
- 工艺问题覆盖 one-step、two-step、thermal annealing、MACl/solvent engineering。

问题：

- ABX3 回答中 B 位点表述不够准确，B 应为金属阳离子，不是简单“无机阳离子”。
- 商业化问题混入 BHT、P3HT、PEDOT:PSS 等局部材料信息，主次不够清楚。
- “金属网格”在源文中未检索到，属于疑似幻觉。

评价：

```text
Neo4j 召回强，但 reports 多时回答更容易混入噪声，需要人工筛选。
```

#### qwen14b + NetworkX

优点：

- 对稳定性和环境问题能回答出 ion migration、phase segregation、humidity、2D/3D passivation、co-evaporation 等。

问题：

- ABX3 和工艺问题均回答失败。
- 虽然抽取的边更多，但 reports 只有 4 个，导致 global query 可用信息不足。
- 环境问题仍漏掉 lead toxicity、organic solvents、recyclability、CO2 reduction 等。

评价：

```text
14b 抽取更多边不等于问答更好，community reports 覆盖问题才是关键。
```

### 8.3 jinshu 问答分析

#### qwen7b + NetworkX

优点：

- prompt 修复后能抽出关系。
- 能识别司马懿与曹操、诸葛亮、孟达等人物的部分关系。

问题：

- 回答称司马懿是“西晋开国皇帝”，这是错误的。司马懿被追尊为宣帝，西晋开国皇帝是司马炎。
- 回答称司马懿与魏文帝有“父子关系”，错误。
- “支援上庸”表述错误，源文是攻破上庸、斩孟达。

评价：

```text
古文关系抽取有进步，但历史事实幻觉明显。
```

#### qwen14b + NetworkX

优点：

- 对司马懿与孟达的敌对关系、与曹操的军事合作关系回答较好。
- 对孙权、刘备、诸葛亮关系的表述更谨慎。

问题：

- 问题 1 只回答太尉，漏掉大量官职和封爵。
- 混入邓艾、义阳王望、荀顗等无关人物。
- 回答称司马懿“攻破蜀汉军队迫使刘禅投降”，严重错误。
- 回答称司马懿“因叛乱行为遭贬职”，错误。

评价：

```text
14b 在部分关系题上更谨慎，但仍会产生严重历史幻觉。晋书更适合作为失败分析案例，而不是主成功案例。
```

## 9. NetworkX 与 Neo4j 差异总结

### 9.1 NetworkX

优点：

- 轻量。
- 本地 GraphML 可直接统计 nodes 和 edges。
- 运行速度相对快。
- 社区报告少，适合快速演示。

缺点：

- reports 少，容易在摘要阶段丢失细节。
- 对细节型问题经常回答不出来。

### 9.2 Neo4j

优点：

- 可视化能力强。
- 社区划分更细。
- reports 更多，细节召回更强。
- 更适合展示图谱结构。

缺点：

- reports 多，运行耗时长。
- 信息噪声更多。
- 回答时可能混入局部不相关信息。
- 同一数据和 NetworkX 的边数、社区数可能不同。

### 9.3 重要观察

```text
回答质量不是由 nodes/edges 数量单独决定的，而是由 community reports 是否覆盖问题所需事实决定的。
```

典型例子：

- ssq qwen14b + NetworkX 有更多边，但 ABX3 和工艺问题仍回答失败。
- ssq qwen7b + Neo4j 边数不算最多，但 reports 很多，因此能回答 ABX3 问题。

## 10. 模型差异总结

### 10.1 qwen2.5:7b-instruct

优点：

- 速度较快。
- 对结构清晰的企业年报表现不错。
- 配合 Neo4j 可以回答不少细节问题。

缺点：

- 容易漏答。
- 对财务数字和历史关系容易出错。
- 对复杂科研问题召回不足。

### 10.2 qwen2.5:14b-instruct

优点：

- 通常抽取关系更多。
- 回答更有结构。
- 在 kuri 和 ssq 的部分问题上细节更好。

缺点：

- 更慢。
- 仍然可能回答失败。
- 在历史文本上仍会产生严重幻觉。

结论：

```text
14b 模型整体更强，但不能替代人工事实核查；GraphRAG 的关键仍是抽取质量、社区报告覆盖度和 prompt 设计。
```

## 11. 成功与失败案例

### 11.1 成功案例：kuri qwen14b + Neo4j

成功原因：

- 企业年报结构清晰。
- `industry` prompt 与数据类型匹配。
- Neo4j reports 更细，保留了产品、技术和出货量数字。
- qwen14b 对关系和细节的组织能力较强。

适合展示：

```text
企业级知识图谱构建与问答。
```

### 11.2 部分成功案例：ssq qwen7b + Neo4j

成功原因：

- Neo4j 生成大量细粒度 reports，提高召回。
- ABX3、FAPbI3、MACl、ion migration 等关键词被保留。

问题：

- reports 太多导致运行慢。
- 回答混入噪声，需要人工筛选。

适合展示：

```text
科研文本中材料、工艺、性能之间的复杂关系。
```

### 11.3 失败与改进案例：jinshu

最初失败：

```text
有实体，没有边。
```

原因：

- 古文关系隐含。
- 原 prompt 没有 few-shot 示例。
- 模型不稳定输出 relationship 格式。

改进：

```text
加入 classical few-shot 示例后，能抽出 100 条左右关系。
```

仍存在问题：

```text
历史事实幻觉明显，需要人工核查。
```

## 12. 报告可用结论

本项目成功复现并扩展了 nano-graphrag 的轻量级 GraphRAG 流程，实现了基于本地 Ollama 模型的多领域知识图谱问答实验。实验表明：

- 企业年报文本结构清晰，最适合当前 GraphRAG 流程。
- 科研综述文本术语密集，Neo4j 细粒度社区能提升召回，但也显著增加运行成本。
- 历史古文文本关系隐含，prompt few-shot 对关系抽取改善明显，但回答仍容易产生历史幻觉。
- NetworkX 轻量、适合复现；Neo4j 可视化强、召回更细，但 reports 多且耗时。
- qwen2.5:14b-instruct 通常比 7b 有更强的关系抽取和表达能力，但并不能完全避免错误。
- GraphRAG 输出必须进行源文核对，尤其是数字、人物关系和财务结论。

最终建议：

```text
课堂展示以 kuri qwen14b + Neo4j 作为主成功案例；
ssq 作为科研文本扩展案例；
jinshu 作为 prompt 改进与失败分析案例。
```

## 13. 后续改进方向

- 引入 local query 和 embedding 模型，支持实体局部邻居检索。
- 增加实体别名归一化，例如司马懿/宣帝/仲达。
- 增加关系类型 schema，减少无意义或泛化关系。
- 保存每个 chunk 的原始 LLM 抽取结果，便于定位错误。
- 对 Neo4j 图做度数统计、关系类型统计、社区大小分布统计。
- 对 community reports 做关键词覆盖分析，预测哪些问题可能答不出来。
- 对回答加入自动引用源文片段机制，降低幻觉风险。

