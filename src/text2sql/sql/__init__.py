"""SQL 子包：生成请求封装、安全校验与只读执行。"""

from text2sql.sql.executor import SQLExecutor
from text2sql.sql.validator import SQLValidator

__all__ = ["SQLValidator", "SQLExecutor"]
