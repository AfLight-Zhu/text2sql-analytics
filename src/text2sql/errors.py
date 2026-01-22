"""类型化异常体系：便于 API 层统一映射为错误码，便于调用方精确捕获。"""

from __future__ import annotations


class Text2SQLError(Exception):
    """所有本项目异常的基类。"""

    code: str = "E_INTERNAL"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message

    def __str__(self) -> str:
        return f"[{self.code}] {self.message}"


class ConfigError(Text2SQLError):
    """配置缺失或非法。"""

    code = "E_CONFIG"


class InvalidRequestError(Text2SQLError):
    """输入请求不合法。"""

    code = "E_REQUEST"


class SemanticLayerError(Text2SQLError):
    """语义层定义冲突或缺失。"""

    code = "E_SEMANTIC"


class SchemaLinkError(Text2SQLError):
    """Schema Linking 阶段无法选出任何相关字段。"""

    code = "E_SCHEMA_LINK"


class SQLGenerationError(Text2SQLError):
    """LLM 未产出可解析的 SQL。"""

    code = "E_SQL_GEN"


class UnsafeSQLError(Text2SQLError):
    """SQL 未通过安全校验（危险语句、越权、注入等）。"""

    code = "E_SQL_UNSAFE"


class PermissionDeniedError(UnsafeSQLError):
    """角色无权访问涉及的数据表。"""

    code = "E_PERMISSION"


class SQLExecutionError(Text2SQLError):
    """SQL 执行阶段出错。"""

    code = "E_SQL_EXEC"
