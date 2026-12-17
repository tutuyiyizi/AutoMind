# 智驾优选 AutoMind —— 项目交接文档 (HANDOFF)

> **项目路径**：`C:\Users\Lenovo\PycharmProjects\FinRAG\AutoMind`  
> **最后更新**：2026-12-17 20:56（北京时间）  
> **维护约定**：**每次对项目进行功能新增、重构、数据扩充、Bug 修复或配置调整后，必须同步更新本 `HANDOFF.md`（含时间、已完成项、下一步、卡点及新踩的坑与底部的变更日志）。**  
> **运行环境**：Python `C:\Users\Lenovo\miniconda3\envs\llm-agent\python.exe` (3.12) + Node.js / Vite 6 / Vue 3  
> **访问地址**：前端 `http://127.0.0.1:5173` · 后端 `http://127.0.0.1:8000` · Swagger `http://127.0.0.1:8000/docs`  
> **一键启动**：双击 `AutoMind\start.bat`

---

## 1. 现在做什么

**对话决策与回答复核 v2（已收尾加固并完成真实在线验收）**（2026-12-17）。8000 端口后端已重启并加载 `dialogue-review-v2`（`GET /api/config/model` 返回 `data.agent_revision == "dialogue-review-v2"`）。已完成 6 项智能体升级清单的逐项收尾加固与真实 SiliconFlow 在线实测：
- 补齐 `decode_plan` 规则：明确 `task="select"` 绝不标为 `independent`，避免首轮选车需求在次轮追问时被 `active_turns` 误删；
- 补齐 `stream_agent_events` 独立插问画像保持：当用户在同一会话插问油费/概念（`context="independent"`）时，Agent 历史隔离为 `[]`、前端画像条保留原有选车条件不消失；
- 补齐 `Review.verdict` / `decode_plan` 对 `<think>...</think>` 与前后包裹文字的容错 JSON 提取；
- 补齐复核模型防超时与限流降级：`build_llm(review=True)` 对 Qwen3/DeepSeek 显式关闭 `enable_thinking` 并设置 `timeout=45, max_retries=1`；当 `thinking_model`（`Qwen/Qwen3-32B`）在 SiliconFlow 遇到 `429 System is too busy now` / `503` / `403` 时，`_draft_sync`、`_draft_events` 与复核调用均自动透明回退至主力模型 `Qwen/Qwen3-30B-A3B-Instruct-2507` 并如实标注 `model_used`。

**热门品牌快捷选车**（2026-12-17）。`BrandShowcaseBar.vue` 已将 14 个缩写换成车标，沿用 34×34 px 方框和桌面两行布局。11 张 SVG 和 3 张 PNG 均在 `frontend/src/assets/brands/`，共 60,297 字节。见[来源记录](frontend/src/assets/README.md)。

**首页展车切换和侧栏高亮**（2026-12-17）。`HomeView.vue` 提前加载四张展车图片，待目标图片解码后同步切换图文及详情目标，连点以最后选择为准。请求失败时保留当前车辆，失败车型可点击重试。轮播跟随 6 秒进度条，悬停暂停。`App.vue` 和 `styles/landscapes.css` 增加导航悬停与键盘焦点高亮，仅折叠时显示名称提示。

**五套风景主题与桌面动效**（2026-12-17）。默认雪山暮色。右上角可看实景缩略图并切换雾隐松林、极夜微光、琥珀沙丘和碧海潮汐。已删除午夜赛道蓝、落日黑金、极简银雾及对应样式。主题清单在 `frontend/src/stores/appStore.ts`，玻璃层与配色在 `frontend/src/styles/landscapes.css`，照片本地打包，见[素材来源](frontend/src/assets/README.md)。 `frontend/src/components/LandscapeEffects.vue` 和 `frontend/src/styles/effects.css` 负责极光、鼠标视差、玻璃边缘高光与跟随流光。双光带合成在 768×256 的画布，挂载及换肤时绘制，单程 19 秒。滚动时暂停，停止 160 ms 后继续。风景与光带最大偏移各为对应视口尺寸的 1% 和 2.5%。系统开启减少动态效果时停用本轮运动效果。

当前处于 **课程综合实践项目「智驾优选 AutoMind（基于 RAG 与大语言模型的汽车选购智能体）」的功能打磨与答辩增值阶段**：

- 核心课程验收目标（11 阶段混合检索 + Rerank RAG、双数据库、8 大真实工具自主决策 AI Agent、7 大商业级前端页面、全部 9 项课程验收场景）**已全部实现并通过实机验收**。
- 刚完成一轮面向答辩展示与产品完整度的重点增强：
  - **后端目录架构对齐课程推荐规范**：已重构为 `backend/main.py` + `backend/router/{ragRouter.py, chatRouter.py, vehicleRouter.py, configRouter.py}` + `backend/service/{ragService.py, conversationService.py}` 分层架构（底层 `rag/`、`agents/`、`tools/`、`database/` 保持高内聚模块化）；
  - **前端右上角「模型配置」弹窗与零密钥友好引导**：支持在浏览器直接配置/切换 SiliconFlow、DeepSeek-V3.2 与本地免 Key Ollama、实时连通性测试与可选写入 `AutoMind/.env`，并严格脱敏绝不向浏览器回传明文 `API_KEY`；未配置 Key 时在对话页/知识库页展示引导条；
  - **真实大模型深度思考流 + 检索执行时间线**：扩展 `ReasoningChatOpenAI` 透传原生 `reasoning_content`（兼容 `<think>` 标签），对话页支持一键切换「深度思考（Qwen3-32B）」与「快速模式」，实时流式展示模型原生思考过程、约束提取、工具规划/观察时间线与 RAG/Rerank 命中，彻底移除空白占位框与静态等待文案；
  - **车型对比中心双轴续航/油耗图修复**：当混合对比纯电/插混与纯燃油车时，图表自动切换为「续航里程与官方油耗对比（左轴 km / 右轴 L·100km⁻¹）」并优化双行横轴标签，消除燃油车空白柱与英文截断问题；
  - **汽车之家风格车型轮廓图标快捷选车栏**：新增 `frontend/src/components/VehicleCategoryBar.vue`，基于现有 100 款数据库精确配置 7 大线描车型图标（全部车型 / 新能源 / 轿车 / SUV / MPV / 旅行车 / 燃油双擎）及悬停二级细分级别弹窗，接入首页（一键跳转预筛选）与车型库（双向同步筛选）；
  - 将车型库从 49 款 / 17 品牌扩充至 **100 款 / 25 品牌**，实现 **100/100 一车一图**并升级 **多车漆/多视角实拍图库（93/100 款拥有 2–4 张实拍图，累计 372 条图库记录，均图 3.72 张）**；
  - 将 RAG 知识库从 12 份文档 / 328 向量扩充至 **18 份多格式文档 / 582 条 ChromaDB 向量**；
  - 上线 **RAG 检索策略消融评测面板**、**AI 对话动态购车需求画像条**、**全局我的收藏夹抽屉** 与 **一键导出《个人购车决策报告》（A4 PDF 打印视图 / Markdown）**；
  - 将此前实验性的 **3D 交互式车型探索页** 暂时从前端入口隐藏（源码完整保留在本地，待后续做分车型轻量化改造后再开放）。

---

## 2. 已经做了什么

### 对话决策与证据校验

- 规划模型读取近期用户输入、回答和有序候选编号，判断解释、场景建议、资料核查、对比、费用、选车、追问和寒暄。区分延续需求、独立插问和重置。模型规划失败时才退回规则判断。具体工具由 LangChain 智能体按需要调用。
- 普通问答检查本轮工具入参、金额、价格、续航、轴距、引用编号和页码。缺证据时再调一次智能体补查，其他问题独立复核并检查改写稿。未通过时显示可核验结果或说明信息缺口。未取得有效复核结果的普通答复有状态标识。
- 选车从本地数据库复筛，按车系去重，模型可选择实际版本编号并给出与场景有关的取舍。价格、标称里程、动力、轴距和费用由后端输出，编号不合法或结论冲突可重选一次，再失败回退数据库结果。
- 网页提供自动选模、快速模式、深度思考。自动模式使用当前设置中的两个模型，新增可选的硅基流动 GLM-5.1 预设。未变更个人密钥或在线默认模型。界面先显示进度、工具及资料，核对后提交正文，历史记录通过 conversations.user_profile_json 保存轮次范围、复核状态和模型名。
- 本机 `python -m pytest tests -q` 共 **78 项全部通过**（4.97s，含 6 项新增回归测试覆盖独立插问画像保持、`select` 不标 `independent`、`Review.verdict` `<think>` 剥离、复核关闭思考与 429 自动降级）；真实 SiliconFlow 在线 7 场景全链路验收通过（15万+5年成本 → 同会话独立油费 11,200 元触发反思重生成 → 降预算至 12 万保留原通勤/家充 → 重置 25 万燃油车 → 5万七座800km 无车边界 → 30万/500km 22版本防幻觉重生成 → 简单寒暄 1.56s 走快速模型）；Chrome 浏览器实测 `http://127.0.0.1:5173/` 与 `/chat` 零控制台/网络报错。

### 2.1 双数据库与真实数据底座（完全独立于原 `FinRAG` 教学项目）
- **SQLite 结构化数据库**（`data/database/automind.db`，脚本 `scripts/build_dataset.py`）：
  - 收录 **100 款** 经公开官方资料核实的在售车型版本，覆盖 **25 个** 主流与豪华品牌，横跨 `7.58万`（比亚迪海鸥）至 `91.80万`（保时捷 Taycan），涵盖纯电、插电混动、增程、油电混动、燃油五类动力与轿车、SUV、MPV、旅行车四类车身。
  - **100/100 真实 CC 协议实车照片**缓存于 `data/vehicles/images/`（`scripts/fetch_images.py`），每款车型配置拥有独立 `.jpg` 与唯一文件 MD5 哈希；另通过 `scripts/build_gallery.py` 扩展 `gallery_json` 多角度/多车漆图库（`data/vehicles/images/gallery/`），93/100 款已具备 2–4 张实拍图（均图 3.72 张，共 372 条图库记录）。
  - 内置 3 条可直接答辩展示的精选多轮历史会话；原 `FinRAG/day1`、`day2`、`day3`、`web`、`data/vector` 教学目录零改动。
- **ChromaDB 持久化向量库**（`data/vector/`，脚本 `scripts/init_knowledge_base.py`）：
  - 已入库 **18 份**多格式文档（PDF、Markdown、TXT、CSV、Excel），共 **582 条** `BAAI/bge-m3` 1024 维向量，重启后直接可用（覆盖 100 款全量参数 CSV、BBA/新势力/比亚迪/合资手册、购置税免税与金融避坑、电池与冬季续航衰减、智驾分级白皮书、底盘驱动养护、残值与提车验车清单）。
  - 另备 1 份未入库的现场上传演示 PDF：`tests/fixtures/小米_SU7_2024款_答辩现场上传演示手册.pdf`。

### 2.2 11 阶段混合 RAG 与消融评测系统
- **核心模块**：`backend/router/ragRouter.py` → `backend/service/ragService.py` → `backend/rag/`（`loader.py`、`cleaner.py`、`splitter.py`、`indexer.py`、`retriever.py`、`eval_benchmark.py`）。
- **核心能力**：支持 PDF（PyMuPDF 表格提取）/MD/TXT/CSV/Excel/SQLite 导入 → 去页眉页脚与单位统一清洗 → `table_aware` 表格感知切分（子块自动保留表头） → SHA-256 去重与增量向量化 → Chroma 向量 + Jieba 汽车专词 BM25 + RRF 混合检索 → `BAAI/bge-reranker-v2-m3` 重排 → 防混淆锚头上下文组装与页码溯源。
- **消融评测接口**：`POST /api/rag/evaluate`（10 题真实评测，当前实测 Hit@1：纯向量 90% → 纯 BM25 / 混合 RRF / 混合+Rerank 均 100%，MRR 0.900 → 1.000，并如实展示各策略平均耗时）。

### 2.3 自主决策 AI Agent（8 大真实可调用工具 + 原生深度思考流）
- **核心模块**：`backend/router/chatRouter.py`、`backend/router/configRouter.py`、`backend/router/vehicleRouter.py`、`backend/service/conversationService.py`、`backend/agents/automind_agent.py`、`backend/agents/profile_extractor.py`、`backend/tools/car_tools.py`。
- **框架与模型**：LangChain 1.6 `create_agent`（LangGraph）+ 自定义 `ReasoningChatOpenAI` 驱动，支持在前端实时切换「深度思考模式（默认 `Qwen/Qwen3-32B` + `enable_thinking: true`，流式透传原生 `reasoning_content`）」与「快速模式（`Qwen/Qwen3-30B-A3B-Instruct-2507`）」，原生 SSE 流式输出真实执行事件（`profile`、`thinking`、`thought_step`、`tool_start` / `tool_end`、`rag_trace`、`token`、`done`），支持前端 `AbortController` 随时中断生成，同时保留课程兼容接口 `GET /chat?question=...`。
- **8 大真实工具**：`search_cars`、`search_vehicle_documents`（支持多查询并发）、`get_vehicle_details`（支持逗号批量）、`calculate_ownership_cost`（支持多车批量、区分购车总支出与含残值净持有成本）、`compare_vehicles`、`calculate_purchase_budget`、`rank_vehicles`（严格先硬约束过滤再 8 维加权评分）、`get_knowledge_base_status`。

### 2.4 7 大商业级前端页面与增值功能
- **前端源码**：`frontend/src/`（Vue 3 + TypeScript + Vite 6 + Element Plus + ECharts + Lucide + Pinia）。
- **已上线页面与组件**：
  1. `HomeView.vue`：智能选车首页（快捷需求、热门问题、知识库状态、精选车型）。
  2. `ChatView.vue`：AI 智能体对话（多轮记忆、**AI 动态购车需求画像条与变更高亮**、可展开真实工具执行面板、推荐车卡、原文溯源抽屉、停止生成、**一键导出购车决策报告**）。
  3. `VehiclesView.vue` & `VehicleCard.vue`：车型数据库（25 品牌/5–100万价位/动力/续航/快充筛选、**卡片悬停多图轮播切换**、列表切换、**详情抽屉多图缩略图浏览器+全屏放大预览**、**Tool 7 加权综合评分抽屉**）。
  4. `CompareView.vue`：多车型对比中心（2–5 款横向对比、差异高亮、优势标识、4 组真实数据 ECharts 图表、AI 综合点评、**一键导出对比报告**）。
  5. `CalculatorView.vue`：用车成本与购车预算计算器（3 年/5 年成本环形图与累计折线图 + **Tool 6 购车贷款与落地预算 Tab**）。
  6. `KnowledgeView.vue`：知识库管理中心（拖拽上传、清洗/切分调参预览、实时向量化进度、重试/删除、外部车型库导入与测试集隔离）。
  7. `RagLabView.vue`：RAG 检索实验室（**单题全流程透视** + **10 题 4 策略消融评测与双 ECharts 图**）。
  8. 全局组件：`FavoritesDrawer.vue`（顶部「我的收藏」抽屉，支持一键转对比、一键发给 AI 终极 PK、导出收藏清单）与 `utils/reportExporter.ts`（A4 打印/PDF + Markdown 导出器）。

### 2.5 测试与文档状态
- **后端自动化测试**：`pytest tests/test_automind.py -v` — **17/17 全部通过**（覆盖工具计算精度、硬约束淘汰、表格感知切分、API 集成、100/100 唯一实拍图哈希防重、多轮需求画像变更检测、`/api/config/model` 密钥零泄露断言、混动/纯电/燃油混合对比双轴图表数据、工具防重复调用与单轮步数上限熔断、管理员模式密钥校验）。
- **前端构建**：`npm run build` — **0 报错**，已完成 Vite 分包（`index.js` ~26.8 kB，`vendor-three` / `vendor-echarts` / `vendor-element-plus` 独立拆分）。
- **已交付文档**：`README.md`、`docs/`（架构、数据库、RAG、Agent、API、验收报告、课程对应表、`defense_demo_guide.md` 答辩演示脚本）。

---

## 3. 下一步做什么

优先用真实账号做多轮盲测，记录通用建议的实用性、歧义追问、对用户纠正的响应、检索准确率、每轮请求数及耗时。包括无需选车的咨询、指代排序、换人选车、手册版本和不同费用假设。

首页车标及品牌筛选已完成回归，后续更新车标时同步素材来源。桌面动效已做性能优化。后续如再调节强度，需同时测连续移动鼠标和滚动。默认仍为雪山暮色，AI 思考动效未实施，3D 继续搁置。下列为原有候选事项。

按推荐优先级排序，接手后可直接推进：

1. **P1 — 补齐新能源「真实季节/高速续航模拟器」与 Agent 第 9 工具（`estimate_real_world_range`）**
   - 解决用户选新能源车最关心的“冬季低温 / 开暖风 / 高速 120km/h 实际续航衰减与长途充电次数”痛点；
   - 必须明确区分官方标称（CLTC/WLTC）与工况估算结果，在计算器页和 Agent 工具中同步接入。
2. **P1 — 做一套「零卡顿交互式汽车透视结构图」或重构轻量化分车型 3D 展厅**
   - **更稳妥方案（推荐答辩用）**：2D 高精矢量 SVG/Canvas 互动透视图，按 `轿车 / SUV / MPV / 猎装` 4 套真实车身轮廓 + `纯电 / 插混 / 增程 / 燃油` 动力拓扑自动匹配，零加载延迟、不撞脸、不卡顿，点击发动机/电池/电机/智驾即可点亮放大看参数；
   - **若坚持 3D 方案**：必须解决「多车型外观区分」与「低面数轻量化（单模 ≤ 3 万面、去掉 `transmission` 双重 Pass、改为按需渲染）」，详见第 4、5 节。
3. **P2 — 同步更新文档与答辩演练**
   - 将新增的「RAG 消融评测」「动态购车需求画像」「收藏夹与决策报告导出」「100 款车型/25 品牌」同步写入 `docs/defense_demo_guide.md` 与 `docs/test_report.md`；
   - 实际跑一遍 `start.bat` 冷启动与完整 6–8 分钟答辩演示链路（含现场上传 `tests/fixtures/小米_SU7_2024款_答辩现场上传演示手册.pdf`）。

---

## 4. 卡在哪里

**真实在线验收结论与当前边界**（2026-12-17）：8000 后端已重启加载 `dialogue-review-v2` 并通过真实 SiliconFlow 7 场景与浏览器实测。已知在线环境限制：
- SiliconFlow 托管的 `Qwen/Qwen3-32B` 高峰期偶发返回 `429 System is too busy now`（单轮复杂问答耗时约 23–74s）；已增加自动降级至 `Qwen/Qwen3-30B-A3B-Instruct-2507` 的容错逻辑，不会导致整轮中断；
- 可选预设 `glm_review` 中的 `Pro/zai-org/GLM-5.1` 经 `/v1/models` 实测不在当前 SiliconFlow 账号可用模型列表中（当前账号已启用 `Qwen/Qwen3-30B-A3B-Instruct-2507`、`Qwen/Qwen3-32B`、`deepseek-ai/DeepSeek-V3.2` 及 `zai-org/GLM-5.2` 等），保持默认配置不受影响。

品牌车标无已知阻塞，运行时不依赖外部图床。四张本地图片共约 0.74 MB，首屏一并请求。桌面效果已在 Chrome 自动化环境验证。150% 缩放的滚轮压力测试中偶有长帧，约 2.85 秒样本平均 83 FPS，最长间隔 117 ms。测试按 requestAnimationFrame 回调计数，不代表显示器实际输出或用户当前窗口的帧率。

目前核心主流程**无阻塞问题**，前后端均处于可正常运行交付状态。唯一暂缓/搁置项如下：

- **3D 交互式车型探索页（`/vehicles/:id/explore`）已从 UI 入口暂时隐藏，源码保留在 `frontend/src/views/ExploreView.vue` 与 `frontend/src/vehicle3d/`**：
  - **搁置原因 1（车型外观同质化）**：100 款在售中国市场车型（如宋 PLUS、小米 SU7/YU7、问界 M9、奔驰 GLC 等）在公开免版权 3D 仓库中缺少齐全的免费实车 `.glb` 模型，使用单一 Khronos `CarConcept.glb` 会导致 SUV/轿车/MPV 外观全部长一样。
  - **搁置原因 2（性能卡顿）**：`public/models/car_concept.glb` 达 11.8 MB / 213,347 三角面 / 97 个网格，叠加 Three.js 玻璃 `transmission` 双重渲染 Pass 与连续 60fps `requestAnimationFrame`，在核显笔记本上拖动会明显卡顿。
  - **解锁路径**：要么改用轻量级多轮廓 2D 矢量互动透视图，要么收集/减面至少 4–5 套独立轻量车身 `.glb`（轿车/SUV/MPV/轿跑，单模 < 2 MB、≤ 3 万面）并彻底移除 `transmission` 与空闲帧渲染后再重新放回入口。

---

## 5. 哪些坑不要再踩

普通问答不要一见车型和预算就给推荐表。不要把数值校验等同于语义准确率。规划、复核和补查会增加模型请求，尤其要关注 429 和延迟。复核失败不能把未确认的版本信息写成确定结论。

- 本地存储 `automind_theme` 按现有主题清单校验。下架和未知值会回退并写入 snow，不再依赖历史版本键。照片在长表格和图表下方要加深遮罩，避免影响读数。
- 验证品牌跳转时要等待车型库筛选条出现。首页退场期间同名的 `.vc-title` 仍然属于推荐车型。
- 首页展台不能让 out-in 等待车图的 6.4 秒缩放结束。连续切换时须立即取消底图淡入，确保已解码的旧图始终不透明。验收覆盖慢加载、乱序返回、失败重试和快速连点。
- 大面积 SVG 位移、逐卡片 backdrop-filter 和鼠标触发的渐变遮罩重绘都会拖慢交互。改为共用柔化背景、内阴影模拟折射和四条窄光条。指针坐标只驱动 transform 和 opacity。滚动期间隐藏光条并暂停极光，下一次移鼠时恢复跟随。

以下是开发过程中已经踩过并解决的关键坑，接手后**务必避免重复触发**：

1. **SiliconFlow 托管 `Qwen/Qwen3-30B-A3B-Instruct-2507` 并行工具调用丢包坑**
   - **现象**：模型同时发起多个 tool calls 或工具 Pydantic schema 包含复杂 `Optional` / `anyOf` 时，服务端解析可能直接丢弃工具调用导致空回复或乱码。
   - **已固化的解法（勿破坏）**：`backend/tools/car_tools.py` 保持扁平化参数 Schema + 逗号批量参数（如 `vehicle_ids`）；`backend/agents/automind_agent.py` 保持 `parallel_tool_calls=False`、系统提示词置顶单步串行与严禁心算铁律、开启 `streaming=True` 并保留空回复非流式自动重试兜底。
2. **Vite 代理 `/chat` 导致前端刷新页面报 HTTP 422 坑**
   - **现象**：前端路由 `/chat` 与课程要求后端接口 `GET /chat?question=...` 同名，直接配置代理会导致浏览器刷新 `/chat` 时被转给 FastAPI 报 `422 Missing question`。
   - **已固化的解法（勿删除）**：`frontend/vite.config.ts` 中 `/chat` 代理的 `bypass(req)` 函数——当 `Accept` 含 `text/html` 或 URL 不含 `question=` 时返回 `/index.html`。
3. **Windows + npm 11 安装依赖偶发 `esbuild` 二进制缺失坑**
   - 若后续在 `frontend/` 重新执行 `npm install` 后 `vite build` 报 esbuild binary 缺失，执行 `node node_modules/esbuild/install.js` 即可恢复。
4. **修改 `public/` 大文件时 Vite dev server 报 `EBUSY` 崩溃坑**
   - Windows 下向 `frontend/public/` 写入大二进制文件（如 `.glb`）时，Vite 文件监听器可能抛 `EBUSY` 退出；写完后检查并重启 `npm run dev` 即可。
5. **Three.js 卡顿三件套（以后重做 3D 必避）**
   - 千万不要在核显环境给玻璃开 `MeshPhysicalMaterial.transmission > 0`（会强制每帧双倍全场景渲染 Pass）；不要用 20 万面+高分辨率贴图的重型展示模型；不要在静止无交互时 60fps 死循环 `renderer.render()`，应改用按需渲染并限制 `devicePixelRatio <= 1.5`。
6. **Wikimedia Commons 抓图限流与“同名非本车”脏图坑**
   - 必须携带合规 `User-Agent`、请求间隔 ≥ 1 秒与 `429/503` 退避重试；
   - **关键词陷阱**：搜索 `Raptor` 会搜出 **F-22 猛禽战斗机**，搜索 `Audi A6` 会搜出德国/奥地利 **Polizei 警车**，搜索 `Toyota RAV4` 会搜出纽约 **Taxi 出租车**，且不同车系名（如 `星越L` 与 `星越L 智擎`）可能抓到相同文件！新增车型抓图时**必须校验品牌词命中 + 黑名单（`taxi/cab/polizei/police/interior/...`）+ 文件 MD5 去重**（`tests/test_automind.py` 已内置防重断言）。
7. **Pinia `appStore` 收藏数据与后端增量索引同步坑**
   - `appStore.ts` 必须同时维护 `favoriteIds` 和完整对象数组 `favorites`（`api.getFavorites()` 返回 `{ ids, items }`），且收藏/取消后需同步刷新 `favorites`，否则抽屉组件会报 `undefined.length` 运行时错误。
   - 通过脚本向 ChromaDB 增量写入新文档后，如果 FastAPI 已在后台运行，**必须重启后端进程**（或触发重新加载），以便内存中的 BM25 索引缓存同步加载新文档切片。
8. **LangChain `ChatOpenAI` 丢弃 `reasoning_content`、工具死循环递归超限与运行时配置缓存坑**
   - **现象**：(a) `langchain_openai.ChatOpenAI` 默认丢弃 OpenAI 兼容接口流式 delta 中的 `reasoning_content`；(b) 切换 API Key 或模型后全局单例缓存需重置；(c) 当用户追问数据库未收录的细分字段（如车身可选车漆颜色清单）时，Agent 可能反复调用相同参数的 `search_cars` / `search_vehicle_documents` 直至触发 LangGraph `GraphRecursionError (Recursion limit of 24 reached)` 并向用户暴露英文技术栈报错。
   - **已固化的解法（勿破坏）**：`automind_agent.py` 使用 `ReasoningChatOpenAI` 透传 `reasoning_content`；`configRouter.py` 更新配置时统一清空 Agent/Chroma/Embedding 缓存；`backend/tools/trace.py` 实现 `guard_tool_call`（相同参数重复调用立即返回 `blocked_duplicate` 止损指令，单工具 ≤ 2–3 次、单轮总调用 ≤ 7 次熔断返回 `budget_reached`）；`automind_agent.py` 捕获递归超限后自动切入无工具兜底总结并输出友好中文异常提示。
9. **安全与目录红线**
   - 严禁在代码、前端、文档、日志或 Git 中打印/硬编码 `.env` 中的 `API_KEY`（`AutoMind` 默认自动向上级 `FinRAG/.env` 读取配置）。
   - 严禁修改上级 `FinRAG` 原有教学目录（`day1`、`day2`、`day3`、`web`、`data/vector`）。
   - 严禁编造车型参数、虚假成交价或伪造 Agent 工具轨迹；缺失字段存 `NULL` 并在前端显示“暂无资料”。

---

## 变更日志（每次修改同步追加）

| 日期 | 变更摘要 | 验证状态 |
| :--- | :--- | :--- |
| 2026-12-17 | 初始化 `HANDOFF.md`：记录 100 款车型/25 品牌/100 唯一实拍图、12 份文档/328 向量、RAG 消融评测面板、对话动态购车画像、全局收藏夹抽屉与购车决策报告导出、3D 探索页暂隐原因及避坑清单。 | `pytest` 13/13、`vite build` 0 报错、浏览器实测 0 报错 |
| 2026-12-17 | 新增 `gallery_json` 多车漆/多视角图库（93/100 款支持 2–4 张实拍图，均图 3.72 张）、升级卡片轮播切换与详情抽屉缩略图/全屏灯箱预览；知识库新增 6 份专题与全量参数文档，扩充至 **18 份文档 / 582 条 ChromaDB 向量**。 | `pytest` 13/13、`vite build` 0 报错、浏览器实测 `1/4`→`2/4` 切图与 `18 文档 · 582 向量` 均正常、0 报错 |
| 2026-12-17 | 新增全功能与使用说明文档 `USER_GUIDE.md`（涵盖启动方式、7 大页面 + 全局收藏夹操作指引、8 大 Agent 工具清单与常用维护/测试命令）。 | 文档已生成并与当前实机数据一致 |
| 2026-12-17 | 对齐课程推荐架构重构后端分层为 `backend/router/{ragRouter,chatRouter,vehicleRouter}.py` 与 `backend/service/{ragService,conversationService}.py`；新增汽车之家风格线描车型分类图标选车栏 `VehicleCategoryBar.vue`（7 类车型+二级细分悬停下拉）并接入首页与车型库。 | `pytest` 13/13、`vite build` 0 报错、浏览器实测首页悬停下拉→`/vehicles` 自动筛选（中型SUV 22 / 新能源 59 / MPV 4 / 旅行车 2）均正常、0 报错 |
| 2026-12-17 | 修复 `ChatView.vue` 流式回答期间强行拉回底部导致无法上翻历史消息的问题，改为智能贴底滚动（向上滚轮或距底部 > 72px 立即暂停自动滚动）并新增浮动「回到底部」按钮。 | `vite build` 0 报错 |
| 2026-12-17 | 新增右上角「模型配置」弹窗（`configRouter.py` + `ModelSettingsDialog.vue`，支持 SiliconFlow / DeepSeek-V3.2 / 本地 Ollama 一键预设、连通性测试、可选写入 `AutoMind/.env` 与未配置 Key 友好引导条，严防明文泄露）；升级 `ReasoningChatOpenAI` 原生 `reasoning_content` 深度思考流与 `thought_step` 执行时间线（移除空白占位框与静态等待文案）；修复 `CompareView.vue` 纯电+燃油混合对比空白柱与横轴标签截断问题（升级自适应双轴「续航/官方油耗」图）。 | `pytest` 15/15、`vite build` 0 报错、浏览器实测弹窗连通性（2981ms）、Qwen3-32B 真实思考流+`search_cars` 核验、Taycan/A6L/GLC 混合双轴图均正常、0 报错 |
| 2026-12-17 | 6 项体验精修：加深对比页雷达图坐标轴与图例深色字体；对比页 `仅看差异项` 增加 `(X/16 项有差异)` 计数与切换 Toast 反馈；对比页 `AI 综合对比分析` 升级 `POST /api/compare/analyze/stream` 实时流式输出避免超时并立即可见；精简首页移除 4 指标条；对话页活跃会话与消息持久化到 Pinia/`sessionStorage`（跨页面切换保留原对话，仅点「新建」才开新对话）；新增 AI 追问「快速补充购车条件」点选弹框（`ClarifyOptionsDialog.vue` + `clarifyParser.ts`，兼容 ```clarify_options / ```json / 裸 JSON 数组与中文编号自动提取并自动剥离原始 JSON）。 | `pytest` 15/15、`vite build` 0 报错、浏览器实测全部 6 项通过、0 报错 |
| 2026-12-17 | 修复 Agent 在缺失字段（如车身配色）场景下反复调用相同工具触发 `Recursion limit of 24 reached` 的问题：在 `trace.py` 与 `car_tools.py` 实现工具防重复调用（`blocked_duplicate`）与单轮上限熔断（`budget_reached`，单轮 ≤ 7 次）；在 `get_vehicle_details` / `search_cars` 明确标注配色表未收录说明；在 `automind_agent.py` 增加递归超限无工具兜底流式总结与友好中文异常映射。 | `pytest` 16/16 全部通过（含防重复与步数上限熔断单测）；实时接口验证时遇硅基流动 1 分钟 RPM 限流冷却，验证了友好中文 429 提示生效，冷却后可直接在页面复测「颜色追问」 |
| 2026-12-17 | 新增用户模式 / 管理员模式权限隔离（默认用户模式隐藏「知识库管理」与「RAG 检索实验室」，侧边栏提供「管理员模式」解锁入口与 `POST /api/config/admin/verify` 后端密钥校验，默认密钥 `123456`，并加装 Vue Router 路由守卫防止未授权直访 `/knowledge` 与 `/rag-lab`，支持一键退出管理员模式）。 | `pytest` 17/17、`vite build` 0 报错、浏览器实测通过 |
| 2026-12-17 | 商业级视觉美化升级（方案 1+3+4+5）：首页重构为深曜石双栏旗舰展厅 Hero（左侧磨砂玻璃 AI 选车舱+暗色场景胶囊，右侧小米 SU7 / 保时捷 Taycan / 问界 M9 / 极氪 001 实拍展台轮播直达详情）；新增「热门品牌快捷选车墙」`BrandShowcaseBar.vue`（14 主流/豪华品牌一键跳转 `/vehicles?brand=...` 筛选）；升级 `VehicleCard.vue` 展厅画报风（底部暗角渐变、悬停微放大、按动力类型语义化毛玻璃角标）；升级 `ChatView.vue` 智能座舱欢迎页 2×2 场景卡与悬浮胶囊输入栏，并优化全局毛玻璃顶栏与层次阴影。 | `vite build` 0 报错、浏览器实测通过 |
| 2026-12-17 | 方案 B+C 全站背景氛围与双主题重构：左侧导航栏常驻深曜石建筑暗色系；引入 Element Plus 暗黑 CSS 变量 + 自研双主题系统（默认「深色汽车展厅模式」深炭蓝黑画布+径向展厅柔光+微网格+毛玻璃暗卡；顶部栏新增一键切换「日间银灰模式」冷银灰氛围底纹+悬浮白卡）；宽屏内容最大宽度扩至 1640px 消除 2K/1080p 大白边；全站视图与 `EChartBox.vue` 同步适配暗/浅双主题渲染。 | `vite build` 0 报错、浏览器双主题实测通过 |
| 2026-12-17 | 新增雪山暮色静态背景、香槟金强调色、5 px 磨砂玻璃与首次升级主题切换，保留午夜赛道蓝、落日黑金、极简银雾。无新动效。 | Vite 构建通过。Chrome 核对 1550×964 首页六个区域位置与尺寸，1440×900 检查对话、车型库、对比、计算器。四套主题切换与刷新保持通过。 |
| 2026-12-17 | 保留雪山暮色，新增雾隐松林、极夜微光、琥珀沙丘、碧海潮汐。下架三套旧主题，加入缩略图和选中标识，清理旧主题样式及图表分支。桌面布局不变，无新增动效。 | Vite 构建通过。Chrome 实测五款切换与刷新、三种历史值回退、1550×964 首页六个区域尺寸与位置。1440×900 抽查对话、车型库、对比、计算器，未见横向溢出或页面异常。 |
| 2026-12-17 | 为五套主题加入动态极光、鼠标视差、液态玻璃和流光边框。合并旧首页、车型卡片各自的指针追踪，保持桌面布局。 | Vite 构建通过。Chrome 验证生产包五套主题和 1550×964 首页六个区域尺寸、两层视差、滚动与分类菜单、减少动态效果。1440×900 检查车型库、对话、对比、计算器。 |
| 2026-12-17 | 修复风景主题在移鼠、滚动时卡顿。移除实时 SVG 折射，改用边缘高光近似。静态缓存光带，滚动时暂停。 | 无头 Chrome 首页同脚本测试，每项约 2.2 秒。1550×964 移鼠 11.0→150.4、滚动 16.8→167.2 FPS。2560×1600 移鼠 3.8→57.9、滚动 1.5→96.3 FPS。数值为模拟输入的动画回调频率。 |
| 2026-12-17 | 修复首页切换车型偶发黑屏及图文错位，左侧导航按主题高亮，展开时移除重复名称浮窗。 | Vite 构建通过。Chrome 生产包加载延迟、失败重试、20 次连点、自动轮播与 Taycan 详情通过，383 帧无底图空白。开发环境普通和减少动效模式各 180 次切换无空白或图文错位，五套主题悬停通过。 |
| 2026-12-17 | 首页 14 个热门品牌使用本地车标替代字母缩写。保留原方框尺寸和点击筛选。 | Vite 构建通过。Chrome 生产包检查五套主题、两种桌面尺寸、全部 14 个车标解码和对应品牌列表首屏结果，全部品牌入口正常。 |
| 2026-12-17 | 自动任务规划、上下文管理、选车核验、通用复核、自动选模与可选 GLM-5.1 预设。 | 72 项 pytest、Vite 构建、Chrome 五轮模拟服务联调通过。真实模型质量及额度未测。 |
| 2026-12-17 | 收尾审计与真实在线验收加固（`dialogue-review-v2`）：修复 `decode_plan` 首轮 `select` 误标 `independent` 导致多轮条件丢失的问题；修复独立插问清空前端画像条的问题；加固 `Review.verdict`/`decode_plan` `<think>` 剥离与 JSON 提取；复核调用对 Qwen3-32B 显式关闭 `enable_thinking` 防 30s 超时；新增 `thinking_model` 遇 429/503/403 自动回退主力模型；重启 8000 后端完成 7 场景真实 SiliconFlow 与浏览器端到端验收。 | 78 项 pytest 全部通过（4.97s）；7/7 真实 SiliconFlow 场景通过（含反思重生成与多轮延续/隔离/重置）；Chrome 实测 `/` 与 `/chat` 零报错 |
| 2026-12-17 | 压缩 5 张风景背景 JPEG 至 1920px 宽（默认 `snowy-range.jpg` 从 `5523×2578 / 2000KB` 降至 `1920×896 / 268KB`，减少约 8.3× 显存占用），保留原有全部风景动效（`LandscapeEffects.vue` 极光漂移、鼠标视差、卡片流光边框与首页 Ken Burns）。 | `npm run build` 0 报错 |
| 2026-12-17 | 打包发布 GitHub 公开仓库 `tutuyiyizi/AutoMind`：新增 `.gitignore`（严格排除 `.env`、`node_modules`、`dist`、缓存及已搁置的 `car_concept.glb`），补全 `.env.example`（新增 `THINKING_MODEL`、`DEEP_THINKING_ENABLED`、`ADMIN_PASSCODE` 占位项），保留 `data/` 预构建双库与实拍图实现克隆即用。 | 密钥扫描 0 命中；432 个文件已成功推送至 https://github.com/tutuyiyizi/AutoMind (`main` 分支，PUBLIC) |
