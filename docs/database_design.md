# AutoMind 双数据库设计说明

## 1. 为什么采用双数据库架构

汽车选购场景同时存在**精确结构化约束**（价格上限、座位数、轴距、公式计算）和**非结构化语义知识**（高低配配置差异说明、快充体验、保养周期、家用充电条件评估）。
- **SQLite（`data/database/automind.db`）** 承担精确筛选、数值排序、数学成本计算、多车型对比、文档状态管理与多轮会话持久化。
- **ChromaDB（`data/vector/`，集合 `automind_vehicle_docs`）** 承担非结构化汽车说明书、技术手册、配置表文本片段的语义向量存储与持久化检索。
- 两者通过 `vehicle_id` 与结构化 Metadata（`document_id`、`chunk_id`、`brand`、`model`、`year`、`trim`、`source`、`page`、`category`）建立映射，绝不将普通 SQL 查询伪装成 RAG。

## 2. SQLite 核心表结构

### 2.1 `vehicles`（真实汽车结构化主表）
- 主键：`vehicle_id`（如 `byd_song_plus_dmi_2025_112_zunrong`，精确区分品牌、车系、年款与具体配置版本）
- 价格字段：`msrp_wan`（万元）、`price_type`（明确区分 `官方指导价 / 实际成交价 / 估算价格`）
- 动力与三电：`powertrain_type`、`engine_spec`、`motor_power_kw`、`motor_torque_nm`、`system_power_kw`、`battery_kwh`、`battery_type`、`range_km`、`range_standard`（CLTC/WLTC/NEDC）、`comprehensive_range_km`、`fuel_consumption_l_100km`、`electric_consumption_kwh_100km`
- 空间与补能：`length_mm`、`width_mm`、`height_mm`、`wheelbase_mm`、`seats`、`drive_type`、`fast_charge_supported`、`fast_charge_spec`、`slow_charge_spec`、`vtol_kw`
- 配置与溯源：`highlights_json`、`comfort_features_json`、`adas_features_json`、`pros_json`、`cons_json`、`image_url`、`image_attribution`、`source_url`、`collected_at`
- 数据隔离：`is_test_data`（`0` 为核实真实车型，`1` 为独立测试数据集，默认查询严格排除测试集）

### 2.2 `documents` 与 `document_chunks`（知识库元信息与分块表）
- `documents` 记录文件路径、格式、SHA-256 `file_hash`（重复文档检测）、状态机（`uploaded / cleaned / chunked / indexing / indexed / failed`）、实时进度 `progress`（0–100）、`error_message`、清洗统计 JSON 与自定义切分参数（`chunk_size / chunk_overlap / split_strategy`）。
- `document_chunks` 保存每个片段原文与 Metadata JSON，既支持前端原文溯源与切分预览，也支持服务重启后瞬时构建 BM25 词法索引。

### 2.3 `conversations`、`messages` 与 `favorites`
- `conversations` & `messages` 持久化多轮对话消息，同时真实落库 `tool_calls_json`、`rag_trace_json`、`citations_json`、`recommended_vehicle_ids_json` 与 `latency_ms`。
- `favorites` 存储用户收藏的 `vehicle_id`。

## 3. ChromaDB 向量集合规范

- 持久化路径：`AutoMind/data/vector/`
- 距离空间：`cosine`（相似度 = `1 - distance`）
- Embedding 模型：`BAAI/bge-m3`（1024 维）
- 每条向量的 Metadata 字段：`document_id`、`chunk_id`、`vehicle_id`、`brand`、`model`、`year`、`trim`、`source`、`page`、`category`。
- 服务重启后通过 `Chroma(persist_directory=...)` 直接挂载磁盘索引，无需重复向量化。
