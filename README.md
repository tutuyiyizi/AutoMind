# 智驾优选 AutoMind —— 基于 RAG 与大语言模型的汽车选购智能体

> 人工智能技术课程综合实践项目：完整实现 **11 阶段混合检索+Rerank RAG 系统**、**SQLite + ChromaDB 独立双数据库**、**LangChain/LangGraph 自主工具调用 AI Agent（8 大真实工具）** 与 **Vue 3 + Element Plus + ECharts 7 页面商业级前端**。

项目独立位于 `FinRAG/AutoMind`，完全保护原有 `day1`、`day2`、`day3`、`web` 教学代码与金融向量库。

---

## 核心特性

- **真正的 RAG 检索增强生成**：支持 PDF（PyMuPDF 表格提取）、MD、TXT、CSV、Excel、SQLite 导入；去页眉页脚与单位统一清洗；可调参数表格感知切分（自动保留表头）；`BAAI/bge-m3` 向量化与 ChromaDB 本地持久化；向量 + BM25 + RRF 混合检索；`BAAI/bge-reranker-v2-m3` 重排前后对比；防混淆上下文组装与原文溯源。
- **真正的自主决策 AI Agent**：基于 LangChain 1.6 `create_agent`（LangGraph）驱动 `Qwen3-30B-A3B-Instruct-2507`，自主识别需求、多轮记忆、动态规划并多次调用 8 大真实工具，发现配置不符时主动排除并重新检索。
- **双数据库与真实中国市场车型**：SQLite 独立收录 **100 款** 经公开官方资料核实的在售车型版本（覆盖比亚迪、吉利、奇瑞、长安、长城、小鹏、理想、蔚来、小米、特斯拉、大众、丰田、本田、日产、宝马、奔驰、奥迪、保时捷、沃尔沃、雷克萨斯、凯迪拉克、问界、极氪、领克、别克共 **25 个** 主流与豪华品牌，全部 100/100 一车一图，且 93 款配备 2–4 张多车漆/多视角实拍图库），ChromaDB 持久化存储 **18 份**多格式技术手册与专题购车文档向量（**582 条向量**）。
- **7 大专业前端页面**：智能选车首页、AI 智能体对话（SSE 流式 + 真实过程面板 + 原文抽屉）、车型数据库（含 Tool 7 加权评分抽屉与 100/100 款一车一图实拍配图）、车型对比中心（4 组 ECharts + AI 点评）、用车成本与购车预算计算器、知识库管理中心、RAG 检索实验室。

---

## 一、环境准备与安装依赖

### 1. Python 后端依赖（推荐复用现有 Conda 环境 `llm-agent`）
```powershell
C:\Users\Lenovo\miniconda3\envs\llm-agent\python.exe -m pip install -r C:\Users\Lenovo\PycharmProjects\FinRAG\AutoMind\requirements.txt
```

### 2. Vue 3 前端依赖（需 Node.js 18+）
```powershell
cd C:\Users\Lenovo\PycharmProjects\FinRAG\AutoMind\frontend
npm install
```

---

## 二、模型配置说明

1. 默认情况下，后端 `backend/config.py` 会优先读取 `AutoMind/.env`，若未单独创建，则**自动复用上级目录 `FinRAG/.env`** 中已验证的模型配置，无需重复粘贴密钥。
2. 如需独立配置，复制 `.env.example` 为 `.env` 并填入你的 OpenAI 兼容接口信息：
```env
API_KEY=your_api_key_here
BASE_URL=https://api.siliconflow.cn/v1
LLM_MODEL=Qwen/Qwen3-30B-A3B-Instruct-2507
EMBEDDING_MODEL=BAAI/bge-m3
RERANK_MODEL=BAAI/bge-reranker-v2-m3
```
> 安全提醒：严禁将真实 `API_KEY` 提交到仓库、写入文档或发送给前端。

---

## 三、启动项目

### 方式 A：Windows 一键启动（推荐）
直接双击运行：
```text
C:\Users\Lenovo\PycharmProjects\FinRAG\AutoMind\start.bat
```
脚本将自动检查数据库初始化状态，启动后端（8000 端口）与前端（5173 端口），并打开浏览器。

### 方式 B：命令行手动启动
**终端 1（后端 FastAPI）：**
```powershell
cd C:\Users\Lenovo\PycharmProjects\FinRAG\AutoMind
$env:PYTHONPATH = "C:\Users\Lenovo\PycharmProjects\FinRAG\AutoMind"
C:\Users\Lenovo\miniconda3\envs\llm-agent\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

**终端 2（前端 Vite）：**
```powershell
cd C:\Users\Lenovo\PycharmProjects\FinRAG\AutoMind\frontend
npm run dev
```

### 访问地址
- 前端系统主页：`http://127.0.0.1:5173`
- FastAPI Swagger 文档：`http://127.0.0.1:8000/docs`
- 课程兼容对话接口：`http://127.0.0.1:8000/chat?question=预算15万推荐家用SUV`

---

## 四、导入数据与构建知识库

数据库与向量库均已预构建并持久化在 `AutoMind/data/` 下，重启服务直接可用。如需重新初始化或更新：

```powershell
# 1. 重建 49 款真实车型 SQLite 数据库并导出 JSON/CSV 备份
C:\Users\Lenovo\miniconda3\envs\llm-agent\python.exe scripts\build_dataset.py

# 2. 从 Wikimedia Commons 拉取公开授权实车图片到本地缓存
C:\Users\Lenovo\miniconda3\envs\llm-agent\python.exe scripts\fetch_images.py

# 3. 生成多格式技术资料文档（PDF / MD / CSV / XLSX / TXT）
C:\Users\Lenovo\miniconda3\envs\llm-agent\python.exe scripts\build_knowledge_docs.py

# 4. 加载、清洗、表格感知切分并向量化至独立 ChromaDB
C:\Users\Lenovo\miniconda3\envs\llm-agent\python.exe scripts\init_knowledge_base.py
```

---

## 五、如何新增车型与文档

- **新增知识库文档**：打开前端 **知识库管理中心 (`/knowledge`)**，将 PDF/MD/TXT/CSV/Excel/SQLite 直接拖拽上传，支持调整 `Chunk Size / Overlap / 切分策略` 预览并一键向量化；系统自动执行 SHA-256 去重。
- **新增结构化车型**：
  1. 通过前端 **知识库管理中心** 右侧的「外部结构化车型数据库导入」上传 CSV / JSON / SQLite（可勾选独立测试数据集隔离）；
  2. 或编辑 `scripts/build_dataset.py` 添加核实后的真实车型并重新运行。

---

## 六、运行测试

```powershell
# 1. 运行 pytest 单元与接口集成测试
cd C:\Users\Lenovo\PycharmProjects\FinRAG\AutoMind
$env:PYTHONPATH = "C:\Users\Lenovo\PycharmProjects\FinRAG\AutoMind"
C:\Users\Lenovo\miniconda3\envs\llm-agent\python.exe -m pytest tests\test_automind.py -v

# 2. 运行真实大模型与 RAG 端到端验收测试（需先启动 8000 端口后端）
C:\Users\Lenovo\miniconda3\envs\llm-agent\python.exe scripts\run_e2e_acceptance.py
```

---

## 七、项目文档导航

- [系统架构说明](docs/architecture.md)
- [双数据库设计说明](docs/database_design.md)
- [RAG 技术流程说明](docs/rag_pipeline.md)
- [Agent 工具调用机制说明](docs/agent_tools.md)
- [API 接口说明](docs/api_reference.md)
- [数据与文档来源清单](docs/data_sources.md)
- [课程要求与项目功能对照表](docs/course_requirement_mapping.md)
- [实际测试报告](docs/test_report.md)
- [课程答辩演示流程](docs/defense_demo_guide.md)

---

## 八、常见问题排查

1. **端口 8000 或 5173 被占用**：检查是否有原有 `FinRAG/day3/main.py` 占用了 8000 端口，先停止旧进程后再启动 AutoMind 后端。
2. **前端请求提示跨域或网络错误**：确保后端已运行在 `http://127.0.0.1:8000`，且通过 Vite `http://127.0.0.1:5173` 访问（`vite.config.ts` 已配置 `/api`、`/chat`、`/static` 代理，后端亦开启 `CORSMiddleware`）。
3. **Embedding / Rerank 报错 401 或超时**：检查 `FinRAG/.env` 或 `AutoMind/.env` 中的 `API_KEY`、`BASE_URL` 余额与网络连通性；文档向量化失败可在知识库管理页查看具体错误原因并一键重试。
4. **Windows 下 Vite 报 esbuild 缺失二进制**：在 `frontend/` 目录运行 `node node_modules/esbuild/install.js` 后重新执行 `npm run dev`。
