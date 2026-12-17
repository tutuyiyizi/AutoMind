# AutoMind REST 与 SSE API 接口说明

后端默认监听 `http://127.0.0.1:8000`，完整交互式 Swagger 文档地址：`http://127.0.0.1:8000/docs`。

## 1. AI 智能体与对话历史
| 方法 | 路径 | 说明 |
| :--- | :--- | :--- |
| `GET` | `/chat?question=...` | 课程要求兼容接口，返回 `{code, msg, data: {session_id, answer, tool_calls, citations, recommended_vehicles}}` |
| `POST` | `/api/chat` | 同步多轮智能体对话，请求体 `{question, session_id?}` |
| `GET/POST` | `/api/chat/stream` | SSE 流式对话，实时推送 `session / status / tool_start / tool_end / rag_trace / token / done / error` 真实事件 |
| `GET` | `/api/history` | 获取历史对话会话列表 |
| `GET` | `/api/history/{session_id}` | 获取单个会话完整历史消息、工具调用与引用 |
| `DELETE` | `/api/history/{session_id}` | 删除指定历史会话 |

## 2. 车型库、收藏、对比与计算工具
| 方法 | 路径 | 说明 |
| :--- | :--- | :--- |
| `GET` | `/api/vehicles` | 支持 brand、price_min/max、powertrain_type、body_type、segment、seats、min_range_km、fast_charge_only、keyword、sort_by、page、page_size |
| `GET` | `/api/vehicles/meta/filters` | 获取筛选器元数据（品牌、动力、级别、价格极值） |
| `GET` | `/api/vehicles/{vehicle_id}` | 按唯一 ID 获取车型完整配置详情 |
| `GET/POST/DELETE` | `/api/favorites` & `/api/favorites/{id}` | 收藏车型列表查询、收藏与取消收藏 |
| `POST` | `/api/compare` | 2–5 款车型多维对比表 + ECharts 图表数据 |
| `POST` | `/api/compare/analyze` | 基于真实对比结果生成 AI 综合点评 |
| `POST` | `/api/cost` | 真实 Python 用车成本计算（返回年度明细、3/5年汇总、净持有成本、每公里成本及年度曲线） |
| `POST` | `/api/budget` | 购车首付、月供、总利息、税费与落地预算评估 |
| `POST` | `/api/rank` | 硬约束过滤 + 可解释加权综合评分排序 |

## 3. 知识库管理与 RAG 检索实验室
| 方法 | 路径 | 说明 |
| :--- | :--- | :--- |
| `GET` | `/api/knowledge/status` | 查询双数据库状态（车型数、品牌、文档数、分块数、向量数） |
| `GET` | `/api/knowledge/documents` | 获取文档列表及向量化进度/状态/错误原因 |
| `POST` | `/api/knowledge/upload` | 多格式上传（PDF/MD/TXT/CSV/XLSX/SQLite），支持切分参数、SHA-256 去重与自动/手动向量化 |
| `POST` | `/api/knowledge/import-db` | 外部结构化车型数据导入（CSV/JSON/SQLite，支持测试集隔离标记） |
| `GET` | `/api/knowledge/documents/{doc_id}/preview` | 查看原始提取文本、清洗统计、清洗后预览与已存分块 |
| `POST` | `/api/knowledge/documents/{doc_id}/chunk-preview` | 动态调整 `chunk_size / chunk_overlap / split_strategy` 预览或应用切分 |
| `POST` | `/api/knowledge/index` | 手动启动指定文档向量化或全量待索引文档增量更新 |
| `POST` | `/api/knowledge/documents/{doc_id}/retry` | 失败文档一键重试向量化 |
| `DELETE` | `/api/knowledge/documents/{doc_id}` | 同步删除 SQLite 记录、分块、ChromaDB 向量与 BM25 缓存 |
| `POST` | `/api/rag/search` | RAG 检索实验室全阶段调试接口（返回各阶段耗时、向量/BM25/RRF/Rerank 得分对照、上下文与回答） |
| `GET` | `/api/health` | 服务健康检查与脱敏配置摘要 |
