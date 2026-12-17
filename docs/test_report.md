# 智驾优选 AutoMind —— 实际运行测试报告

- **测试日期**：2026-12-17
- **测试环境**：Windows + Conda `llm-agent`（Python 3.12.16）+ FastAPI 0.168.0 + LangChain 1.6.0 / LangGraph 1.3.3 + ChromaDB 1.5.9 + Vue 3 / Vite 6
- **真实模型配置**：`Qwen/Qwen3-30B-A3B-Instruct-2507`（LLM）、`BAAI/bge-m3`（Embedding，1024维）、`BAAI/bge-reranker-v2-m3`（Rerank）
- **测试原则**：全部用例均基于真实运行的前后端服务、真实数据库与真实大模型/向量/重排接口执行，原始测试输出留存于 `docs/e2e_acceptance_raw.json`。

---

## 一、自动化单元与接口集成测试（`pytest`）

执行命令：
```powershell
C:\Users\Lenovo\miniconda3\envs\llm-agent\python.exe -m pytest AutoMind/tests/test_automind.py -v
```
测试结果：**10 passed, 0 failed**（覆盖脱敏健康检查、8 大工具精确参数化查询与计算、表格感知切分表头保留与页眉清理、核心 REST 接口集成）。

---

## 二、课程验收 9 大端到端场景实测汇总

| 编号 | 测试场景 | 实际工具调用 / 关键观测数据 | 结论 |
| :---: | :--- | :--- | :---: |
| **测试 1** | 15万预算 + 日通勤60km + 家充 + 偶跑高速 + 大空间推荐三款车并算五年成本（经课程兼容接口 `GET /chat`） | 真实依次调用 6 次工具：`search_cars` → `get_vehicle_details` ×2 → `calculate_ownership_cost` ×2 → `compare_vehicles`；输出 1891 字结构化推荐与成本对比，严格遵守 ≤15 万预算并给出官网来源 | **通过** |
| **测试 2** | 同一 `session_id` 多轮追问：“如果预算变成12万元呢？” | 完整保留前文 60km 通勤、家充与大空间条件，仅更新预算上限重新调用 7 次工具：`search_cars` → `get_vehicle_details` ×2 → `calculate_ownership_cost` ×2 → `compare_vehicles` → `rank_vehicles`，输出 1995 字新方案 | **通过** |
| **测试 3** | 从真实库中选择 3 款车型对比（银河E5 530km探索+版 / 宋PLUS DM-i 112KM尊荣型 / 深蓝S07 215Max增程版） | `/api/compare` 返回 3 款真实配置版本、16 个对比维度、差异高亮与 13 项优势标识，4 组 ECharts 图表（雷达/价格/续航/5年成本）前端真实渲染无报错 | **通过** |
| **测试 4** | 用车成本精确计算：20000公里 / 百公里7升 / 油价8元 | Agent 真实调用 `calculate_ownership_cost(annual_km=20000, fuel_consumption_l_100km=7, fuel_price_per_l=8)`，精确返回 **11,200 元**（浏览器 SSE 对话亦复验返回 `11,200 元`） | **通过** |
| **测试 5** | 知识库实时更新与重启持久化：上传新 PDF `比亚迪_海豹06_DM-i_2024款_用户技术手册.pdf` | 1) 上传 -> PyMuPDF 解析（3页） -> 清洗 -> 表格感知切分（10片段） -> `bge-m3` 向量化（`status=indexed`） -> 检索重排命中《海豹06手册》第1页（`rerank_score=0.9993`）；<br>2) **真实杀死并重启后端 `uvicorn` 进程后**，不重新上传直接查询，ChromaDB 持久化向量保持 **304 条（10文档）**，再次命中第1页（`rerank_score=0.9994`），精准回答 80KM 不支持快充与首保/机油规格 | **通过** |
| **测试 6** | 异常无解条件：预算5万元、全新七座纯电SUV、续航超800公里 | 真实调用 `search_cars` 返回 0 匹配，Agent 诚实说明数据库与市场均无满足全部条件的车型，解释预算/座位/续航冲突并给出条件调整建议，无幻觉编造 | **通过** |
| **测试 7** | Agent 自主决策核查配置并排除低配车：14万内紧凑SUV必带直流快充+L2+座椅通风，核查宋PLUS 75KM豪华型与银河E5 440km启航版 | 真实自主连续调用 **12 次**工具：`search_vehicle_documents` ×2 → `search_cars` ×4 → `rank_vehicles` → `get_vehicle_details` ×2 → `compare_vehicles` → `calculate_ownership_cost` ×2（引用 8 条文档片段），准确查出宋PLUS 75KM 无快充/L2/通风、银河E5 440km 无 L2/通风并明确排除，进而寻找并对比满足配置的替代版本 | **通过** |
| **测试 8** | 数据真实性抽查（随机抽取 6 款入库车型对照公开官方资料） | 抽查秦PLUS DM-i 55KM（7.98万/2718mm）、宋PLUS DM-i 112KM（15.58万/2765mm）、银河E5 530km探索+版（13.58万/2750mm）、深蓝S07 215Max（14.99万/2900mm）、理想L6 Pro（24.98万/2920mm）、小米SU7标准版（21.59万/3000mm），价格类型、年款、续航工况与官网来源全部一致 | **通过** |
| **测试 9** | 真实浏览器全 7 页端到端操作验证（含刷新、响应式与 Swagger） | 逐页实测首页、AI对话（历史回放 + 新建 SSE 实测）、车型库（筛选 + 卡片/列表 + 详情抽屉）、对比中心（差异过滤 + 4 组 ECharts）、计算器（调参联动 + 2 组 ECharts）、知识库管理（10 文档 + 原文清洗抽屉 + 切分调参抽屉）、RAG 实验室（1024 维 + 重排对比 + 4 通道 Tab）、页面刷新、1024×768 响应式与 `/docs` Swagger | **通过** |

---

## 三、测试过程中发现并已现场修复的真实问题记录

1. **SiliconFlow 托管 Qwen3 流式多工具调用空回复问题**：
   - **现象**：早期 `ChatOpenAI(streaming=True)` 且未关闭并行工具调用时，多工具复合提问在 SiliconFlow 服务端出现 `<tool_call>` 分片被丢弃导致返回空文本。
   - **修复**：① 工具定义改为扁平无 `anyOf` Schema（提示词工具区 Token 降低超 50%）；② 改为 `streaming=False` + `parallel_tool_calls=False` + 置顶单步工具纪律（SSE 端改为基于 LangGraph `updates` 节点级实时推送每步工具状态与回答分片）；③ 增加偶发空回复自动重试与 RAG 类别归一化回退。修复后测试 1–8 全部一次稳定通过。
2. **Vite `/chat` 路由刷新代理冲突（浏览器测试 9 发现）**：
   - **现象**：直接刷新 `http://127.0.0.1:5173/chat` 被 Vite 代理转发至 FastAPI `GET /chat` 报 422。
   - **修复**：在 `frontend/vite.config.ts` 为 `/chat` 代理增加 `bypass` 规则——页面导航（`Accept: text/html` 或不含 `question=` 参数）直接回退 `/index.html` 交由 Vue Router，同时完整保留 `GET /chat?question=...` 课程接口代理。
3. **1280px 卡片列宽、ECharts 图例间距与知识库长文件名显示优化（浏览器测试 9 发现）**：
   - 已改为 `repeat(auto-fill, minmax(270px, 1fr))` 自适应网格、增加雷达图/柱状图/折线图留白、调整电耗步长为 `0.1`、优化长文件名换行与切分抽屉表单列宽，并重新通过 `vite build` 与 `pytest`。

---

## 四、专项深度优化与优化前后对比实测（`/goal` 验收）

针对首轮验收记录的两项遗留限制，完成了专项工程优化并执行了全链路复测（原始数据保存于 `docs/perf_benchmark_after.json`）：

### 1. 全车系实拍图补齐（11/31 → 31/31 = 100%）
- **优化手段**：升级 `scripts/fetch_images.py`，实现 Wikipedia（en/zh `pageimages`）+ Wikimedia Commons 双通道公开 API 检索与 `429/503` 指数退避重试，自动清理旧 SVG 占位图。
- **验收结果**：`pytest` 新增 `test_all_vehicles_have_real_cached_photos` 通过（**12 / 12 passed**）；真实浏览器翻阅车型库第 1–5 页核验 **49 / 49 款车型全部渲染真实 `.jpg` 实拍图，SVG 占位图清零（0）、裂图清零（0）**。

### 2. 智能体多步问答并发化、批量工具与原生实时流式提速
- **优化手段**：
  1. `backend/rag/retriever.py` 增加线程安全 Embedding LRU 缓存、Chroma 向量与 BM25 双路并发执行，以及 `batch_hybrid_search_and_rerank` 多子查询多线程并发检索；
  2. `backend/tools/car_tools.py` 升级为富摘要 + 批量能力：`search_cars` 直接返回舒适/智驾/局限摘要；`search_vehicle_documents` 支持 `|` 分隔多查询并发检索；`get_vehicle_details` 与 `calculate_ownership_cost` 支持逗号分隔多车一次批量计算并精简冗余载荷；
  3. `backend/agents/automind_agent.py` 在扁平无 `anyOf` Schema 与单步工具纪律下重新启用 **原生 `streaming=True` 实时 Token 流式输出**（保留非流式空回复自动兜底）与 `max_tokens=1600` 精炼输出控制。
- **优化前后真实 SSE 基准对比**：

| 验收场景 | 优化前工具步数 / 总耗时 | 优化后工具步数 / 链路 | 首次工具启动 | 首字流式上屏 (TTFT) | 优化后总耗时 | 关键提升 |
| :--- | :---: | :--- | :---: | :---: | :---: | :--- |
| **测试 1**（15万大空间+五年成本） | 6 步 / ~70s（静默等待） | **3 步**（`search_cars → search_vehicle_documents → 批量 cost`） | **3.83s** | **17.25s**（858 流式分片） | **61.93s** | 工具步数减半、新增 5 条 RAG 引用、告别静默干等 |
| **测试 2**（12万多轮追问） | 7 步 / 70.1s（静默等待） | **4 步**（`search_cars ×2 → search_vehicle_documents → 批量 cost`） | **3.54s** | **23.41s**（872 流式分片） | **59.95s** | 步数减少 43%、新增 6 条 RAG 引用与原生流式 |
| **测试 4**（20000km/7L/8元） | 1 步 / 20.0s | **1 步**（`calculate_ownership_cost`） | **3.11s** | **3.80s**（215 流式分片） | **15.11s** | 提速 25%、3.8s 首字即出、纯文本公式零 LaTeX |
| **测试 7**（14万内查手册排低配） | **12 步 / 137.0s** | **4 步**（`search_vehicle_documents ×2 → search_cars ×2`） | **3.39s** | **24.72s**（744 流式分片） | **48.74s** | **步数削减 67%，总耗时提速 2.8 倍（-88.3s）**，保留 8 条引用 |

### 3. 浏览器二次复验结论
- `/chat` 直接访问与刷新：HTTP `200`（原 422 代理冲突已彻底修复）；
- `/vehicles`、`1280x800` 自适应 3 列网格、`/compare` 图表、`/knowledge` 切分抽屉与 `/calculator` 底部图例均已修复并通过无报错验证。
