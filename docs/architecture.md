# 智驾优选 AutoMind —— 系统架构说明

## 1. 设计目标与隔离原则

智驾优选（AutoMind）作为人工智能技术课程的综合实践项目，在现有 `FinRAG` 教学项目的基础上独立新建于 `FinRAG/AutoMind` 目录：
- **完全保护原有教学代码**：`day1/`、`day2/`、`day3/`、`web/` 与 `FinRAG/data/vector` 金融向量库保持零修改。
- **双库隔离**：汽车业务拥有独立的 SQLite 结构化数据库（`AutoMind/data/database/automind.db`）与独立的 ChromaDB 向量数据库（`AutoMind/data/vector`，集合名 `automind_vehicle_docs`）。
- **模型配置复用**：优先读取 `AutoMind/.env`，未单独创建时自动回退加载 `FinRAG/.env`，复用已验证的 SiliconFlow OpenAI 兼容接口（`Qwen3-30B-A3B-Instruct-2507`、`BAAI/bge-m3`、`BAAI/bge-reranker-v2-m3`），严禁将 `API_KEY` 写入前端、代码或文档。

## 2. 分层架构图

```mermaid
flowchart TB
    subgraph Client["前端展示层 (Vue 3 + TypeScript + Element Plus + ECharts + Vite :5173)"]
        UI1["首页 / 历史对话"]
        UI2["AI 智能体对话 (SSE流式 + 过程面板 + 引用抽屉)"]
        UI3["车型数据库 (多维筛选 + 卡片/列表)"]
        UI4["车型对比中心 (差异高亮 + 4组ECharts + AI点评)"]
        UI5["用车成本计算器 (环形图 + 累计折线图)"]
        UI6["知识库管理中心 (上传/清洗/切分调参/向量化进度)"]
        UI7["RAG 检索实验室 (向量/BM25/混合/Rerank对照)"]
    end

    subgraph API["接口网关层 (FastAPI + Uvicorn :8000, CORS + Swagger /docs)"]
        R1["GET /chat & POST /api/chat & SSE /api/chat/stream"]
        R2["/api/vehicles, /api/compare, /api/cost, /api/budget, /api/rank"]
        R3["/api/knowledge/*, /api/rag/search, /api/history, /api/health"]
    end

    subgraph Core["智能体与 RAG 核心层"]
        AG["LangChain create_agent / LangGraph ReAct 智能体"]
        TL["8 大 Pydantic 强校验真实工具"]
        RG["11 阶段 RAG 引擎 (加载/清洗/表格感知切分/向量化/混合检索/Rerank/防混淆组装)"]
    end

    subgraph Store["双数据库持久化层 (AutoMind/data/)"]
        DB[("SQLite: automind.db")]
        VS[("ChromaDB: data/vector")]
        BM["BM25Okapi + jieba 汽车专词索引"]
    end

    Client <-->|"HTTP / SSE (Vite Proxy + CORS)"| API
    API --> AG
    API --> RG
    API --> DB
    AG --> TL
    TL --> DB
    TL --> RG
    RG --> VS
    RG --> BM
    RG --> DB
```

## 3. 后端目录职责划分

| 目录/文件 | 职责说明 |
| :--- | :--- |
| `backend/main.py` | FastAPI 应用工厂、CORS 中间件、`/static/images` 静态资源挂载、路由聚合与健康检查 |
| `backend/config.py` | 环境变量加载（支持父目录 `.env` 回退）、目录自动初始化与脱敏配置摘要 |
| `backend/database/` | `schema.sql` 建表脚本、`db.py` 连接管理（WAL 模式 + 外键约束）与反序列化辅助 |
| `backend/rag/` | `loader.py`（6格式加载）、`cleaner.py`（去页眉/单位规范/元信息提取）、`splitter.py`（表格感知切分）、`indexer.py`（ChromaDB 持久化+进度管理）、`retriever.py`（向量+BM25+RRF+Rerank+防混淆组装） |
| `backend/tools/` | `car_tools.py`（8 大真实可调用工具及其底层纯 Python 引擎）、`trace.py`（基于 `contextvars` 的执行轨迹收集器） |
| `backend/agents/` | `automind_agent.py`（LangChain/LangGraph 自主智能体、18条系统原则、多轮上下文构建、真实 SSE 事件流） |
| `backend/services/` | `conversation_service.py`（SQLite 多轮会话与工具调用记录持久化） |
| `backend/api/` | `chat.py`、`vehicles.py`、`knowledge.py` 三大业务路由模块 |
