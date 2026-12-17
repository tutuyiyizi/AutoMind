"""AutoMind（智驾优选）FastAPI 后端主入口。"""

from __future__ import annotations

import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

# 确保从任意工作目录启动时均能正确导入 backend 包
AUTOMIND_ROOT = Path(__file__).resolve().parent.parent
if str(AUTOMIND_ROOT) not in sys.path:
    sys.path.insert(0, str(AUTOMIND_ROOT))

from backend.router.chatRouter import router as chat_router
from backend.router.configRouter import router as config_router
from backend.router.ragRouter import router as rag_router
from backend.router.vehicleRouter import router as vehicle_router
from backend.config import settings
from backend.database.db import init_db
from backend.tools.car_tools import fetch_kb_status


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.ensure_dirs()
    init_db()
    yield


app = FastAPI(
    title="智驾优选 AutoMind —— 基于 RAG 与大语言模型的汽车选购智能体",
    description=(
        "人工智能技术课程综合实践项目：完整实现 11 阶段混合检索+Rerank RAG 流水线、"
        "SQLite+ChromaDB 双数据库架构以及基于 LangChain/LangGraph 的自主工具调用 AI Agent。"
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# 解决前后端跨域问题（对应 web/note.md 第 5 点）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 挂载本地实车图片静态目录
settings.ensure_dirs()
app.mount("/static/images", StaticFiles(directory=str(settings.images_dir)), name="vehicle-images")

# 注册业务路由
app.include_router(chat_router)
app.include_router(config_router)
app.include_router(vehicle_router)
app.include_router(rag_router)


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse(url="/docs")


@app.get("/api/health", tags=["系统状态"], summary="系统健康检查与脱敏配置状态")
def health_check():
    return {
        "code": 200,
        "msg": "ok",
        "data": {
            "service": "AutoMind",
            "config": settings.safe_summary(),
            "knowledge_base": fetch_kb_status(),
        },
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "backend.main:app",
        host=settings.backend_host,
        port=settings.backend_port,
        reload=False,
    )
