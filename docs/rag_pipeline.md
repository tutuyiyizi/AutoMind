# AutoMind 11 阶段 RAG 技术流程说明

本系统严格按照课程 `web/note.md` 与实践要求，完整实现 11 阶段 RAG 管线，并在前端 **知识库管理中心** 与 **RAG 检索实验室** 中实现全流程可视化与交互调试。

## 流程总览

```mermaid
flowchart LR
    S1["1.多格式加载\nPDF/MD/TXT/CSV/XLSX/SQLite"] --> S2["2.汽车文本清洗\n去页眉/繁转简/单位统一/元信息提取"]
    S2 --> S3["3.表格感知切分\n可调Size/Overlap/策略\n保留表头"]
    S3 --> S4["4.文档向量化\nBAAI/bge-m3 (1024维)\nSHA-256去重/进度/重试"]
    S4 --> S5["5.本地持久化\nChromaDB + SQLite"]
    S6["6.用户提问\n多轮记忆"] --> S7["7.问题预处理与向量化"]
    S7 --> S8["8.混合召回\nChroma向量 + BM25词法\n+ RRF融合 + Metadata过滤"]
    S5 --> S8
    S8 --> S9["9.Rerank重排\nBAAI/bge-reranker-v2-m3\n得分与排名变化对比"]
    S9 --> S10["10.防混淆上下文组装\n去重/控长/车型年款锚头"]
    S10 --> S11["11.大模型生成回答\n流式输出 + 原文引用溯源"]
```

## 关键技术细节

1. **文档加载（`backend/rag/loader.py`）**：PDF 使用 `pymupdf` 提取正文并通过 `page.find_tables()` 将配置表转为标准 Markdown 表格；CSV/Excel/SQLite 按批次保留表头生成表格与自然语言摘要双重表达。
2. **针对性清洗（`backend/rag/cleaner.py`）**：
   - 跨页检测首尾行出现频次 ≥ 50% 的页眉/页脚并剔除，同时保留原始页码；
   - OpenCC 繁转简与控制字符清理；
   - 汽车单位规范化（如 `160 kw` → `160kW`、`18.3 kwh` → `18.3kWh`、`4.95 l/100km` → `4.95L/100km`）；
   - 自动提取 `brand / model / year / trim / category`。
3. **表格感知切分（`backend/rag/splitter.py`）**：支持 `table_aware`、`recursive`、`markdown_header`、`sentence` 四种策略。`table_aware` 在拆分超长配置表时，自动在每个子片段顶部复写表头和章节标题，彻底避免车型与参数错位。
4. **混合检索与明确得分体系（`backend/rag/retriever.py`）**：
   - 向量路：`ChromaDB` 余弦相似度，标注为 `vector_score`；
   - 词法路：`BM25Okapi` + 注入汽车专词（`DM-i / 800V / 75KM / 530km / 刀片电池 / DiPilot` 等）的 `jieba` 分词器，标注为 `bm25_score`，精准解决型号与数字参数匹配；
   - 融合路：加权 RRF（`alpha` 可调），标注为 `hybrid_rrf_score`；
   - 重排路：真实调用 SiliconFlow `/rerank`（`BAAI/bge-reranker-v2-m3`），输出 `rerank_score` 及重排前后名次变化 `rank_delta`。
5. **防混淆上下文组装**：按内容签名去重并限制上下文长度上限，每段强制写入 `[参考i] 来源：《文件名》第 X 页 | 车型版本：品牌 车系 年款 版本`，防止跨年款或高低配混淆。
