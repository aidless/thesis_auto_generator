"""
集中配置管理模块

职责：
- 从环境变量（.env）加载 API Key / Base URL
- 提供常量默认值
- 导出统一的 load_config() 函数

GenerationConfig 数据类定义在 core/models.py 中。

命名规范：
- 常量：UPPER_SNAKE_CASE
- 函数：snake_case
"""

import os

from dotenv import load_dotenv

# 延迟导入避免循环依赖
from core.models import GenerationConfig

# 加载 .env 文件（若存在）
load_dotenv()

# 单一版本字符串。README 标题、启动横幅和文档页眉都要和它一致。
APP_VERSION: str = "2.2"

# ── 默认常量 ──────────────────────────────────────────────
DEFAULT_WORD_COUNT: int = 15000
DEFAULT_DISCIPLINE: str = "软件工程"
DEFAULT_TEMPERATURE: float = 0.7
DEFAULT_MAX_TOKENS_PER_CHAPTER: int = 4096
DEFAULT_LLM_PROVIDER: str = "deepseek"
DEFAULT_LLM_MODEL: str = "deepseek-chat"
DEFAULT_LLM_API_BASE: str = "https://api.deepseek.com"

# 异步任务（P1 新增）
DEFAULT_ASYNC_MODE: bool = False
DEFAULT_REDIS_URL: str = ""
DEFAULT_CELERY_BROKER_URL: str = ""
DEFAULT_SEMANTIC_SCHOLAR_API_KEY: str = ""

# 引用配置（P1 新增）
MAX_REFS_PER_CHAPTER: int = 10
REF_CACHE_SIZE: int = 200

# 输出目录
OUTPUT_DIR: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "output")
TEMPLATE_DIR: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "templates")


def _env_int(name: str, default: int) -> int:
    """读整数环境变量；空串视作未设置。

    `.env` 里写 `KEY=`（或部署平台注入空值）以前会让 `int("")` 直接抛
    ValueError，把整个应用/测试套件带崩（2026-12-05 五问审计实测：9 个
    test_config 用例全红）。显式空值不等于「0」，这里回落默认值。
    """
    raw = (os.getenv(name) or "").strip()
    return int(raw) if raw else default


def _env_float(name: str, default: float) -> float:
    """读浮点环境变量；空串视作未设置（同 `_env_int`）。"""
    raw = (os.getenv(name) or "").strip()
    return float(raw) if raw else default


def _env_str(name: str, default: str) -> str:
    """读字符串环境变量；空串视作未设置（同 `_env_int`）。"""
    raw = (os.getenv(name) or "").strip()
    return raw if raw else default


def _env_bool(name: str, default: bool) -> bool:
    """读布尔环境变量；空串=未设置，未知取值=ValueError（不静默当 False）。

    2026-12-05 五问审计：`ASYNC_MODE` 之前是裸 `os.getenv(...).lower() in (...)`，
    `"on"`/`"yes"` 一半支持一半不支持，拼错则静默关闭异步，和同文件其他字段口径不一致。
    """
    raw = (os.getenv(name) or "").strip().lower()
    if not raw:
        return default
    if raw in ("1", "true", "yes", "on", "y", "t"):
        return True
    if raw in ("0", "false", "no", "off", "n", "f"):
        return False
    raise ValueError(f"{name} must be a boolean (got {raw!r}); use 1/0/true/false/on/off")


def load_config() -> GenerationConfig:
    """从环境变量加载配置，返回 GenerationConfig 实例

    优先级：环境变量 > 默认值

    Returns:
        GenerationConfig: 填充好所有字段的配置对象
    """
    provider = _env_str("LLM_PROVIDER", DEFAULT_LLM_PROVIDER)
    config = GenerationConfig(
        llm_provider=provider,
        llm_model=_env_str("LLM_MODEL", DEFAULT_LLM_MODEL),
        llm_api_key=os.getenv(
            "DEEPSEEK_API_KEY" if provider == "deepseek" else "OPENAI_API_KEY",
            ""
        ),
        llm_api_base=_env_str(
            "DEEPSEEK_API_BASE" if provider == "deepseek" else "OPENAI_API_BASE",
            DEFAULT_LLM_API_BASE,
        ),
        target_word_count=_env_int("DEFAULT_WORD_COUNT", DEFAULT_WORD_COUNT),
        discipline=_env_str("DEFAULT_DISCIPLINE", DEFAULT_DISCIPLINE),
        temperature=_env_float("DEFAULT_TEMPERATURE", DEFAULT_TEMPERATURE),
        max_tokens_per_chapter=_env_int("MAX_TOKENS_PER_CHAPTER", DEFAULT_MAX_TOKENS_PER_CHAPTER),
        # P1 新增
        async_mode=_env_bool("ASYNC_MODE", DEFAULT_ASYNC_MODE),
        redis_url=os.getenv("REDIS_URL", DEFAULT_REDIS_URL),
        celery_broker_url=os.getenv("CELERY_BROKER_URL", DEFAULT_CELERY_BROKER_URL),
        semantic_scholar_api_key=os.getenv("SEMANTIC_SCHOLAR_API_KEY", DEFAULT_SEMANTIC_SCHOLAR_API_KEY),
    )
    return config


def get_api_key(provider: str) -> str:
    """根据提供商名称获取对应的 API Key

    Args:
        provider: "deepseek" 或 "openai"

    Returns:
        str: API Key 字符串，未设置则返回空字符串
    """
    key_map = {
        "deepseek": os.getenv("DEEPSEEK_API_KEY", ""),
        "openai": os.getenv("OPENAI_API_KEY", ""),
    }
    return key_map.get(provider, "")
