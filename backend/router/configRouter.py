"""运行时模型与 API Key 配置接口（前端右上角弹窗配置，严禁向前端回传 API Key 明文）。"""

from __future__ import annotations

import hmac
import time
from typing import Optional

import httpx
from fastapi import APIRouter
from pydantic import BaseModel, Field

from backend.agents.automind_agent import reset_agent_cache
from backend.config import settings
from backend.rag.indexer import reset_vector_store_handle
from backend.rag.retriever import clear_embedding_cache

router = APIRouter(prefix="/api/config", tags=["模型与接口配置"])

MODEL_PRESETS = [
    {
        "id": "siliconflow",
        "name": "硅基流动 SiliconFlow（推荐 · 免费注册送额度）",
        "base_url": "https://api.siliconflow.cn/v1",
        "llm_model": "Qwen/Qwen3-30B-A3B-Instruct-2507",
        "thinking_model": "Qwen/Qwen3-32B",
        "embedding_model": "BAAI/bge-m3",
        "rerank_model": "BAAI/bge-reranker-v2-m3",
        "requires_key": True,
        "hint": "一站式兼容对话、深度思考、Embedding 向量化与 Rerank 重排模型。",
    },
    {
        "id": "deepseek_sf",
        "name": "硅基流动 · DeepSeek-V3.2 深度思考",
        "base_url": "https://api.siliconflow.cn/v1",
        "llm_model": "deepseek-ai/DeepSeek-V3.2",
        "thinking_model": "deepseek-ai/DeepSeek-V3.2",
        "embedding_model": "BAAI/bge-m3",
        "rerank_model": "BAAI/bge-reranker-v2-m3",
        "requires_key": True,
        "hint": "DeepSeek-V3.2 支持原生思维链推理与工具调用。",
    },
    {
        "id": "glm_review",
        "name": "硅基流动 · GLM-5.1 增强",
        "base_url": "https://api.siliconflow.cn/v1",
        "llm_model": "Qwen/Qwen3-30B-A3B-Instruct-2507",
        "thinking_model": "Pro/zai-org/GLM-5.1",
        "embedding_model": "BAAI/bge-m3",
        "rerank_model": "BAAI/bge-reranker-v2-m3",
        "requires_key": True,
        "hint": "快速用 Qwen，复杂问题用 GLM-5.1。可能产生费用，请先测试权限。",
    },
    {
        "id": "ollama",
        "name": "本地 Ollama（免 API Key · 离线可演示）",
        "base_url": "http://127.0.0.1:11434/v1",
        "llm_model": "qwen2.5:7b",
        "thinking_model": "deepseek-r1:8b",
        "embedding_model": "bge-m3",
        "rerank_model": "",
        "requires_key": False,
        "hint": "需本机安装 Ollama 并拉取对应模型，无需云端 API Key；Rerank 不可用时系统会自动回退到混合 RRF 排序。",
    },
]


class ModelConfigUpdateRequest(BaseModel):
    api_key: Optional[str] = Field(default=None, description="留空表示保留当前已配置密钥")
    base_url: Optional[str] = Field(default=None, description="OpenAI 兼容接口地址")
    llm_model: Optional[str] = Field(default=None, description="常规快速对话模型")
    thinking_model: Optional[str] = Field(default=None, description="深度思考推理模型")
    deep_thinking_enabled: Optional[bool] = Field(default=None, description="是否默认开启深度思考")
    embedding_model: Optional[str] = Field(default=None, description="向量化模型")
    rerank_model: Optional[str] = Field(default=None, description="重排模型")
    save_to_env: bool = Field(default=False, description="是否写入 AutoMind/.env 持久化保存")


class ModelTestRequest(BaseModel):
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    model: Optional[str] = None


class AdminVerifyRequest(BaseModel):
    passcode: str = Field(..., min_length=1, description="管理员模式密钥")


@router.post("/admin/verify", summary="校验管理员模式密钥")
def verify_admin_passcode(req: AdminVerifyRequest):
    expected = settings.admin_passcode or "123456"
    ok = hmac.compare_digest(req.passcode.strip(), expected)
    return {
        "code": 200,
        "msg": "ok",
        "data": {
            "authorized": ok,
            "message": "管理员模式已解锁" if ok else "管理员密钥错误，请重新输入",
        },
    }


@router.get("/model", summary="获取当前模型与密钥脱敏状态（绝不返回明文 Key）")
def get_model_config():
    return {
        "code": 200,
        "msg": "ok",
        "data": {
            **settings.safe_summary(),
            "presets": MODEL_PRESETS,
            "agent_revision": "dialogue-review-v2",
        },
    }


@router.post("/model", summary="运行时更新 API Key 与模型配置并重置客户端缓存")
def update_model_config(req: ModelConfigUpdateRequest):
    prev_embed = settings.embedding_model
    prev_base = settings.base_url
    prev_key = settings.api_key

    summary = settings.update_runtime(
        api_key=req.api_key,
        base_url=req.base_url,
        llm_model=req.llm_model,
        thinking_model=req.thinking_model,
        deep_thinking_enabled=req.deep_thinking_enabled,
        embedding_model=req.embedding_model,
        rerank_model=req.rerank_model,
        save_to_env=req.save_to_env,
    )

    reset_agent_cache()
    if (
        settings.embedding_model != prev_embed
        or settings.base_url != prev_base
        or settings.api_key != prev_key
    ):
        reset_vector_store_handle()
        clear_embedding_cache()

    return {
        "code": 200,
        "msg": "配置已更新并生效",
        "data": {
            **summary,
            "presets": MODEL_PRESETS,
            "agent_revision": "dialogue-review-v2",
        },
    }


@router.post("/test", summary="测试模型接口连通性与密钥有效性")
def test_model_connectivity(req: ModelTestRequest):
    base_url = (req.base_url or settings.base_url).strip().rstrip("/")
    api_key = (req.api_key or "").strip() or settings.api_key
    model = (req.model or settings.llm_model).strip()

    is_local = any(h in base_url.lower() for h in ("localhost", "127.0.0.1", "0.0.0.0", "ollama"))
    if not is_local and (not api_key or len(api_key) <= 8):
        return {
            "code": 200,
            "msg": "ok",
            "data": {
                "ok": False,
                "status_code": 401,
                "latency_ms": 0,
                "model_checked": model,
                "message": "尚未填写有效的 API Key，请先填入密钥或切换本地 Ollama 模式。",
            },
        }

    t0 = time.perf_counter()
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    try:
        resp = httpx.post(
            f"{base_url}/chat/completions",
            headers=headers,
            json={
                "model": model,
                "messages": [{"role": "user", "content": "ok"}],
                "max_tokens": 8,
            },
            timeout=15.0,
        )
        latency_ms = int((time.perf_counter() - t0) * 1000)
        if resp.status_code == 200:
            return {
                "code": 200,
                "msg": "ok",
                "data": {
                    "ok": True,
                    "status_code": 200,
                    "latency_ms": latency_ms,
                    "model_checked": model,
                    "message": f"连接成功！模型 {model} 响应正常（耗时 {latency_ms}ms）。",
                },
            }
        err_preview = resp.text[:160].replace("\n", " ")
        return {
            "code": 200,
            "msg": "ok",
            "data": {
                "ok": False,
                "status_code": resp.status_code,
                "latency_ms": latency_ms,
                "model_checked": model,
                "message": f"接口返回 HTTP {resp.status_code}：{err_preview}",
            },
        }
    except Exception as exc:
        latency_ms = int((time.perf_counter() - t0) * 1000)
        return {
            "code": 200,
            "msg": "ok",
            "data": {
                "ok": False,
                "status_code": 0,
                "latency_ms": latency_ms,
                "model_checked": model,
                "message": f"无法连接到 {base_url}：{exc}",
            },
        }
