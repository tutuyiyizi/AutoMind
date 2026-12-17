"""AutoMind 核心配置管理模块。

自动加载 AutoMind/.env；若不存在则回退加载上级 FinRAG/.env，
复用经过验证的模型接口配置，严禁向前端或日志输出 API_KEY。
"""

from __future__ import annotations

import os
import threading
from dataclasses import dataclass, field
from pathlib import Path
from dotenv import load_dotenv

# 项目根目录：.../FinRAG/AutoMind
AUTOMIND_ROOT = Path(__file__).resolve().parent.parent
FINRAG_ROOT = AUTOMIND_ROOT.parent

# 优先加载 AutoMind/.env，未配置时自动复用 FinRAG/.env
_local_env = AUTOMIND_ROOT / ".env"
_parent_env = FINRAG_ROOT / ".env"
_INITIAL_CONFIG_SOURCE = "default"
if _local_env.exists():
    load_dotenv(_local_env, override=False)
    _INITIAL_CONFIG_SOURCE = "AutoMind/.env"
if _parent_env.exists():
    load_dotenv(_parent_env, override=False)
    if _INITIAL_CONFIG_SOURCE == "default":
        _INITIAL_CONFIG_SOURCE = "FinRAG/.env"

_CONFIG_LOCK = threading.Lock()


def _mask_secret(secret: str) -> str:
    s = (secret or "").strip()
    if not s:
        return ""
    if len(s) <= 8:
        return "*" * len(s)
    prefix = s[:4] if s.startswith("sk-") else s[:3]
    return f"{prefix}****{s[-4:]}"


@dataclass
class Settings:
    """支持运行时热更新的配置单例（严禁向前端或日志输出 API_KEY 明文）。"""

    project_root: Path = AUTOMIND_ROOT
    data_dir: Path = AUTOMIND_ROOT / "data"
    documents_dir: Path = AUTOMIND_ROOT / "data" / "documents"
    vehicles_dir: Path = AUTOMIND_ROOT / "data" / "vehicles"
    images_dir: Path = AUTOMIND_ROOT / "data" / "vehicles" / "images"
    vector_dir: Path = AUTOMIND_ROOT / "data" / "vector"
    database_dir: Path = AUTOMIND_ROOT / "data" / "database"
    db_path: Path = AUTOMIND_ROOT / "data" / "database" / "automind.db"

    api_key: str = field(default_factory=lambda: os.getenv("API_KEY", "").strip())
    base_url: str = field(
        default_factory=lambda: os.getenv("BASE_URL", "https://api.siliconflow.cn/v1").strip().rstrip("/")
    )
    llm_model: str = field(
        default_factory=lambda: os.getenv("LLM_MODEL", "Qwen/Qwen3-30B-A3B-Instruct-2507").strip()
    )
    thinking_model: str = field(
        default_factory=lambda: os.getenv("THINKING_MODEL", "Qwen/Qwen3-32B").strip()
    )
    deep_thinking_enabled: bool = field(
        default_factory=lambda: os.getenv("DEEP_THINKING_ENABLED", "true").strip().lower() not in ("0", "false", "no")
    )
    embedding_model: str = field(
        default_factory=lambda: os.getenv("EMBEDDING_MODEL", "BAAI/bge-m3").strip()
    )
    rerank_model: str = field(
        default_factory=lambda: os.getenv("RERANK_MODEL", "BAAI/bge-reranker-v2-m3").strip()
    )
    config_source: str = field(default_factory=lambda: _INITIAL_CONFIG_SOURCE)

    chroma_collection: str = "automind_vehicle_docs"
    default_chunk_size: int = 500
    default_chunk_overlap: int = 80
    default_top_k: int = 10
    default_rerank_top_n: int = 4
    max_context_chars: int = 5500

    backend_host: str = field(default_factory=lambda: os.getenv("BACKEND_HOST", "127.0.0.1"))
    backend_port: int = field(default_factory=lambda: int(os.getenv("BACKEND_PORT", "8000")))
    admin_passcode: str = field(default_factory=lambda: os.getenv("ADMIN_PASSCODE", "123456").strip())

    def ensure_dirs(self) -> None:
        for d in (
            self.data_dir,
            self.documents_dir,
            self.vehicles_dir,
            self.images_dir,
            self.vector_dir,
            self.database_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)

    @property
    def is_local_provider(self) -> bool:
        low = (self.base_url or "").lower()
        return any(h in low for h in ("localhost", "127.0.0.1", "0.0.0.0", "ollama"))

    @property
    def api_key_configured(self) -> bool:
        if self.is_local_provider:
            return True
        return bool(self.api_key and len(self.api_key) > 8 and not self.api_key.startswith("sk-your"))

    def safe_summary(self) -> dict:
        """返回脱敏后的系统配置摘要（绝不包含 API_KEY 明文）。"""
        return {
            "base_url": self.base_url,
            "llm_model": self.llm_model,
            "thinking_model": self.thinking_model,
            "deep_thinking_enabled": self.deep_thinking_enabled,
            "embedding_model": self.embedding_model,
            "rerank_model": self.rerank_model,
            "api_key_configured": self.api_key_configured,
            "masked_key": _mask_secret(self.api_key),
            "is_local_provider": self.is_local_provider,
            "config_source": self.config_source,
            "chroma_collection": self.chroma_collection,
            "db_path": str(self.db_path),
            "vector_dir": str(self.vector_dir),
        }

    def update_runtime(
        self,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        llm_model: str | None = None,
        thinking_model: str | None = None,
        deep_thinking_enabled: bool | None = None,
        embedding_model: str | None = None,
        rerank_model: str | None = None,
        save_to_env: bool = False,
    ) -> dict:
        """线程安全地更新运行时模型配置，可选持久化到 AutoMind/.env（绝不触碰上级 FinRAG/.env）。"""
        with _CONFIG_LOCK:
            if api_key is not None and api_key.strip():
                self.api_key = api_key.strip()
            if base_url is not None and base_url.strip():
                self.base_url = base_url.strip().rstrip("/")
            if llm_model is not None and llm_model.strip():
                self.llm_model = llm_model.strip()
            if thinking_model is not None and thinking_model.strip():
                self.thinking_model = thinking_model.strip()
            if deep_thinking_enabled is not None:
                self.deep_thinking_enabled = bool(deep_thinking_enabled)
            if embedding_model is not None and embedding_model.strip():
                self.embedding_model = embedding_model.strip()
            if rerank_model is not None and rerank_model.strip():
                self.rerank_model = rerank_model.strip()

            if save_to_env:
                self._write_local_env()
                self.config_source = "AutoMind/.env (已保存)"
            else:
                self.config_source = "前端临时运行时配置"

            return self.safe_summary()

    def _write_local_env(self) -> None:
        env_path = self.project_root / ".env"
        kv = {
            "API_KEY": self.api_key,
            "BASE_URL": self.base_url,
            "LLM_MODEL": self.llm_model,
            "THINKING_MODEL": self.thinking_model,
            "DEEP_THINKING_ENABLED": "true" if self.deep_thinking_enabled else "false",
            "EMBEDDING_MODEL": self.embedding_model,
            "RERANK_MODEL": self.rerank_model,
            "BACKEND_HOST": self.backend_host,
            "BACKEND_PORT": str(self.backend_port),
        }
        lines = [
            "# AutoMind 独立环境配置（由前端模型配置面板生成，切勿提交到公开仓库）",
            *[f"{k}={v}" for k, v in kv.items()],
            "",
        ]
        env_path.write_text("\n".join(lines), encoding="utf-8")


settings = Settings()
settings.ensure_dirs()
