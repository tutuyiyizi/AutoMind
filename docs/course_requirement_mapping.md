# 课程要求（web/note.md）与 AutoMind 项目功能对照表

| 序号 | `web/note.md` 及课程核心要求 | AutoMind 实际实现位置与验证方式 | 状态 |
| :---: | :--- | :--- | :---: |
| 1 | FastAPI 后端，默认端口 8000 | `backend/main.py` 默认运行于 `127.0.0.1:8000`，提供 `/docs` Swagger 文档 | 已完成 |
| 2 | 提供 `GET /chat?question=...` 接口 | `backend/api/chat.py` 完整兼容 `GET /chat?question=...` 返回结构，并扩展 `POST /api/chat` 与 SSE 流式接口 | 已完成 |
| 3 | Vue 3 + Element Plus 前端，async/await + fetch 异步通信 | `frontend/` 采用 Vue 3 Composition API (`ref/reactive/computed`) + Element Plus + ECharts + `fetch` 与 SSE 流式读取 | 已完成 |
| 4 | 解决浏览器跨域问题（CORS + Vite 代理） | 后端 `CORSMiddleware` + 前端 `vite.config.ts` 反向代理双重保障 | 已完成 |
| 5 | 3.1 文档加载（PDF/TXT/MD/CSV/Excel/SQLite） | `backend/rag/loader.py`（PyMuPDF 表格提取 + pandas/openpyxl + sqlite3）与前端知识库管理页拖拽上传 | 已完成 |
| 6 | 3.2 汽车文档清洗（去乱码/去页眉页脚/保留表格/提元信息/统一单位/留页码） | `backend/rag/cleaner.py` + 知识库管理页「原文/清洗」对照抽屉展示清洗统计 | 已完成 |
| 7 | 3.3 文档切分（前端可调 Chunk Size / Overlap / 分割方式、表格保表头、切分预览） | `backend/rag/splitter.py`（`table_aware` 等 4 策略）+ 前端「切分调参」实时预览与应用 | 已完成 |
| 8 | 3.4 文档向量化（自动/手动启动、进度展示、去重、失败重试、增量更新） | `backend/rag/indexer.py`（`BAAI/bge-m3`、SHA-256 去重、进度轮询、重试与增量覆盖） | 已完成 |
| 9 | 3.5 向量化本地持久化存储（ChromaDB + 完整 Metadata，重启可用） | 独立持久化于 `AutoMind/data/vector`，含 9+ 项 Metadata，经真实重启后端复测验证 | 已完成 |
| 10 | 3.6–3.8 用户提问、问题向量化、相似度检索 + BM25 混合检索 + Metadata 过滤 | `backend/rag/retriever.py`（向量余弦相似度 + BM25 + jieba 汽车词典 + RRF 融合 + 过滤） | 已完成 |
| 11 | 3.9 Rerank 重排及重排前后得分对比展示 | 真实调用 `BAAI/bge-reranker-v2-m3`，RAG 检索实验室明确标注 4 种得分类型与排名变化 | 已完成 |
| 12 | 3.10 上下文组装（去重、控长、防车型年款版本混淆） | `assemble_context()` 附带来源页码与车型版本锚头，严格控制长度上限 | 已完成 |
| 13 | 3.11 大模型回答（流式输出、Markdown/表格、引用溯源、真实工具记录） | `ChatView.vue` SSE 流式渲染 + 可展开真实 Agent 过程面板 + 点击引用弹出原文抽屉 | 已完成 |
| 14 | 真正的 AI Agent（LangChain/LangGraph 自主规划、多工具调用、多轮记忆、自主排除重选） | `backend/agents/automind_agent.py` + 8 大真实工具（全部通过端到端测试 1–7 验证） | 已完成 |
