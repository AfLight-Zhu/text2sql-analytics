"""SQLite 只读执行器：用内存库做真实 SQL 执行演示，限制最大返回行数。"""

from __future__ import annotations

import sqlite3
from typing import Any

from text2sql.errors import SQLExecutionError


class SQLExecutor:
    """封装 sqlite3 连接，强制 query_only 并提供行数上限。"""

    def __init__(self, connection: sqlite3.Connection, max_rows: int = 200) -> None:
        self.connection = connection
        self.max_rows = max_rows
        # 数据库级别再上一道保险：连接只能查询，不能写入。
        try:
            self.connection.execute("PRAGMA query_only = ON")
        except sqlite3.Error as exc:  # pragma: no cover - 兼容性分支
            raise SQLExecutionError(f"无法启用只读模式：{exc}") from exc

    @classmethod
    def from_memory(cls, seed_sql: str, max_rows: int = 200) -> "SQLExecutor":
        """创建内存库并执行建表/插入脚本。"""
        conn = sqlite3.connect(":memory:")
        try:
            conn.executescript(seed_sql)
        except sqlite3.Error as exc:
            raise SQLExecutionError(f"初始化演示数据失败：{exc}") from exc
        return cls(conn, max_rows=max_rows)

    def execute(self, sql: str) -> tuple[list[str], list[tuple[Any, ...]], bool]:
        """执行查询，返回 (列名, 数据行, 是否截断)。"""
        try:
            cursor = self.connection.execute(sql)
            columns = [desc[0] for desc in (cursor.description or [])]
            # fetchmany(max_rows+1) 用多取一行的方式判断是否被截断，避免额外 count 查询。
            rows = cursor.fetchmany(self.max_rows + 1)
        except sqlite3.Error as exc:
            raise SQLExecutionError(f"SQL 执行失败：{exc}") from exc

        truncated = len(rows) > self.max_rows
        return columns, rows[: self.max_rows], truncated

    def close(self) -> None:
        self.connection.close()
