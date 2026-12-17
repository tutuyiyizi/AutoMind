-- AutoMind SQLite 结构化数据库 Schema
-- 严格独立于 FinRAG 金融数据库，通过 vehicle_id 与 ChromaDB 向量库建立关联

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS vehicles (
    vehicle_id TEXT PRIMARY KEY,
    brand TEXT NOT NULL,
    series TEXT NOT NULL,
    model_name TEXT NOT NULL,
    trim TEXT NOT NULL,
    year INTEGER NOT NULL,
    msrp_wan REAL NOT NULL,                  -- 官方指导价（万元）
    price_type TEXT NOT NULL DEFAULT '官方指导价', -- 官方指导价 / 实际成交价 / 估算价格
    powertrain_type TEXT NOT NULL,           -- 纯电 / 插电混动 / 增程 / 油电混动 / 燃油
    body_type TEXT NOT NULL,                 -- 轿车 / SUV / MPV / 旅行车
    segment TEXT NOT NULL,                   -- 小型车 / 紧凑型车 / 中型车 / 中大型车 / 紧凑型SUV / 中型SUV / 中大型SUV / 中大型MPV
    seats INTEGER NOT NULL,
    drive_type TEXT,                         -- 前置前驱 / 后置后驱 / 双电机四驱 / 前置四驱
    engine_spec TEXT,                        -- 发动机参数（纯电为 NULL）
    motor_power_kw REAL,                     -- 驱动电机总功率 kW
    motor_torque_nm REAL,                    -- 驱动电机总扭矩 N·m
    system_power_kw REAL,                    -- 系统综合最大功率 kW
    system_torque_nm REAL,                   -- 系统综合最大扭矩 N·m
    zero_to_hundred_s REAL,                  -- 官方0-100km/h加速（秒）
    battery_kwh REAL,                        -- 电池容量 kWh
    battery_type TEXT,                       -- 磷酸铁锂 / 三元锂 / 磷酸锰铁锂
    range_km REAL,                           -- 标称纯电续航 km（燃油/HEV 为 NULL）
    range_standard TEXT,                     -- CLTC / WLTC / NEDC
    comprehensive_range_km REAL,             -- 综合续航 km（插混/增程/HEV）
    fuel_consumption_l_100km REAL,           -- 官方百公里油耗（馈电或综合）L/100km
    fuel_consumption_standard TEXT,          -- WLTC / NEDC
    electric_consumption_kwh_100km REAL,     -- 官方百公里电耗 kWh/100km
    length_mm INTEGER,
    width_mm INTEGER,
    height_mm INTEGER,
    wheelbase_mm INTEGER,
    fast_charge_supported INTEGER DEFAULT 0, -- 1=支持直流快充, 0=不支持
    fast_charge_spec TEXT,                   -- 快充功率/时间说明
    slow_charge_spec TEXT,                   -- 慢充规格说明
    vtol_kw REAL,                            -- 对外放电功率 kW
    highlights_json TEXT DEFAULT '[]',       -- 核心卖点列表
    comfort_features_json TEXT DEFAULT '[]', -- 舒适性配置列表
    adas_features_json TEXT DEFAULT '[]',    -- 辅助驾驶配置列表
    pros_json TEXT DEFAULT '[]',             -- 客观优势
    cons_json TEXT DEFAULT '[]',             -- 客观不足或版本限制
    image_url TEXT,                          -- 本地静态图路径或公开授权图链接
    image_attribution TEXT,                  -- 图片版权与来源说明
    gallery_json TEXT DEFAULT '[]',          -- 多角度/多车漆颜色实拍图库 JSON 列表
    source_url TEXT NOT NULL,                -- 官方/公开数据来源链接
    collected_at TEXT NOT NULL,              -- 采集日期 YYYY-MM-DD
    is_test_data INTEGER NOT NULL DEFAULT 0, -- 0=真实核实车型, 1=独立测试数据
    created_at TEXT DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT DEFAULT (datetime('now', 'localtime'))
);

CREATE INDEX IF NOT EXISTS idx_vehicles_brand ON vehicles(brand);
CREATE INDEX IF NOT EXISTS idx_vehicles_price ON vehicles(msrp_wan);
CREATE INDEX IF NOT EXISTS idx_vehicles_powertrain ON vehicles(powertrain_type);
CREATE INDEX IF NOT EXISTS idx_vehicles_body ON vehicles(body_type);
CREATE INDEX IF NOT EXISTS idx_vehicles_real ON vehicles(is_test_data);

CREATE TABLE IF NOT EXISTS documents (
    doc_id TEXT PRIMARY KEY,
    filename TEXT NOT NULL,
    file_path TEXT NOT NULL,
    file_type TEXT NOT NULL,                 -- pdf / md / txt / csv / xlsx / sqlite
    file_size_bytes INTEGER DEFAULT 0,
    file_hash TEXT NOT NULL,                 -- SHA-256 用于重复文档检测
    vehicle_id TEXT,                         -- 可选关联车辆唯一 ID
    brand TEXT,
    model TEXT,
    year INTEGER,
    trim TEXT,
    category TEXT DEFAULT '综合资料',         -- 说明书 / 配置表 / 产品手册 / 充电资料 / 保养资料 / 综合资料
    source TEXT NOT NULL,                    -- 来源描述或 URL
    status TEXT NOT NULL DEFAULT 'uploaded', -- uploaded / cleaned / chunked / indexing / indexed / failed
    progress INTEGER NOT NULL DEFAULT 0,     -- 0-100 向量化进度
    error_message TEXT,
    page_count INTEGER DEFAULT 0,
    chunk_count INTEGER DEFAULT 0,
    chunk_size INTEGER DEFAULT 500,
    chunk_overlap INTEGER DEFAULT 80,
    split_strategy TEXT DEFAULT 'table_aware',
    raw_preview TEXT,
    cleaned_preview TEXT,
    cleaning_stats_json TEXT DEFAULT '{}',
    created_at TEXT DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT DEFAULT (datetime('now', 'localtime'))
);

CREATE INDEX IF NOT EXISTS idx_documents_hash ON documents(file_hash);
CREATE INDEX IF NOT EXISTS idx_documents_status ON documents(status);

CREATE TABLE IF NOT EXISTS document_chunks (
    chunk_id TEXT PRIMARY KEY,
    doc_id TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    page INTEGER DEFAULT 1,
    content TEXT NOT NULL,
    char_count INTEGER NOT NULL,
    metadata_json TEXT NOT NULL,
    created_at TEXT DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (doc_id) REFERENCES documents(doc_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_chunks_doc ON document_chunks(doc_id);

CREATE TABLE IF NOT EXISTS conversations (
    session_id TEXT PRIMARY KEY,
    title TEXT NOT NULL DEFAULT '新选车对话',
    user_profile_json TEXT DEFAULT '{}',
    created_at TEXT DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    role TEXT NOT NULL,                      -- user / assistant
    content TEXT NOT NULL,
    tool_calls_json TEXT DEFAULT '[]',       -- 真实后端工具调用记录
    rag_trace_json TEXT DEFAULT 'null',      -- 真实检索与重排记录
    citations_json TEXT DEFAULT '[]',        -- 引用片段与来源
    recommended_vehicle_ids_json TEXT DEFAULT '[]',
    latency_ms INTEGER DEFAULT 0,
    created_at TEXT DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (session_id) REFERENCES conversations(session_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id);

CREATE TABLE IF NOT EXISTS favorites (
    vehicle_id TEXT PRIMARY KEY,
    created_at TEXT DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (vehicle_id) REFERENCES vehicles(vehicle_id) ON DELETE CASCADE
);
