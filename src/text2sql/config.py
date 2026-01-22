"""集中配置：从环境变量读取，启动即校验（fail fast）。

演示环境默认使用 mock LLM，无需任何密钥；接入真实模型时，
设置 T2SQL_LLM_PROVIDER=openai 后必须提供 T2SQL_LLM_API_KEY，否则启动报错。
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from text2sql.errors import ConfigError


class Settings(BaseSettings):
    """应用配置，环境变量前缀为 T2SQL_。"""

    model_config = SettingsConfigDict(
        env_prefix="T2SQL_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # LLM 相关
    llm_provider: str = Field(default="mock", description="LLM 提供方：mock 或 openai")
    llm_model: str = Field(default="mock-sql-v1", description="模型名称")
    llm_api_key: str = Field(default="", description="API Key，仅占位，禁止硬编码真实值")
    llm_base_url: str = Field(default="", description="可选：自定义 OpenAI 兼容端点")
    llm_temperature: float = Field(default=0.0, ge=0.0, le=2.0, description="生成温度，问数场景建议 0")

    # Schema Linking
    max_selected_columns: int = Field(default=12, ge=1, le=100, description="单次注入 prompt 的最大字段数")
    min_link_score: float = Field(default=0.0, ge=0.0, description="字段入选的最低相关分")

    # SQL 安全 / 执行
    max_result_rows: int = Field(default=200, ge=1, description="结果最大返回行数（防止拖库）")
    db_path: str = Field(default=":memory:", description="SQLite 数据库路径，:memory: 表示内存库")

    @field_validator("llm_provider")
    @classmethod
    def _check_provider(cls, value: str) -> str:
        provider = value.strip().lower()
        if provider not in {"mock", "openai"}:
            raise ConfigError(f"不支持的 LLM provider: {value}，可选 mock / openai")
        return provider

    def require_real_llm_ready(self) -> None:
        """接入真实模型前校验必要配置；mock 模式直接通过。"""
        if self.llm_provider == "openai" and not self.llm_api_key.strip():
            raise ConfigError("T2SQL_LLM_PROVIDER=openai 时必须设置 T2SQL_LLM_API_KEY")
        if self.llm_provider == "openai" and not self.llm_model.strip():
            raise ConfigError("接入真实模型时必须设置非空的 T2SQL_LLM_MODEL")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """返回全局唯一配置实例（缓存），便于测试内 monkeypatch 环境变量后重新加载。"""
    settings = Settings()
    settings.require_real_llm_ready()
    return settings
