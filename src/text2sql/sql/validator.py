"""SQL 安全校验器。

设计原则——纵深防御，不信任 LLM 输出：
  1) 语句类型白名单：只允许 SELECT / WITH 开头的只读查询；
  2) 危险关键字黑名单：DROP/DELETE/UPDATE/INSERT/ALTER/PRAGMA/ATTACH 等一律拒绝；
  3) 单语句约束：拒绝堆叠查询（防止 "SELECT 1; DROP TABLE ..." 注入）；
  4) 表级权限：解析 FROM/JOIN 表名，必须在注册表内且当前角色有权访问；
  5) 系统表防护：禁止访问 sqlite_* 内部表。

实现要点：先移除注释与字符串字面量再做关键字扫描，避免
"SELECT 'delete'" 这类合法内容误报；表名用正则从清洗后的 SQL 提取。
"""

from __future__ import annotations

import re

from text2sql.errors import PermissionDeniedError, UnsafeSQLError

# 危险关键字：出现即拒绝（词边界匹配）
_FORBIDDEN = (
    "DROP", "DELETE", "UPDATE", "INSERT", "ALTER", "CREATE", "TRUNCATE",
    "REPLACE", "ATTACH", "DETACH", "PRAGMA", "VACUUM", "GRANT", "REVOKE",
    "BEGIN", "COMMIT", "ROLLBACK", "SAVEPOINT", "REINDEX",
)
_FORBIDDEN_RE = re.compile(r"\b(" + "|".join(_FORBIDDEN) + r")\b", re.IGNORECASE)
_TABLE_RE = re.compile(r"\b(?:FROM|JOIN)\s+([a-zA-Z_][\w]*)", re.IGNORECASE)
_COMMENT_RE = re.compile(r"--[^\n]*|/\*.*?\*/", re.DOTALL)
_STRING_RE = re.compile(r"'(?:''|[^'])*'|\"(?:\"\"|[^\"])*\"")


def _strip_comments_and_strings(sql: str) -> str:
    """移除注释与字符串字面量，仅保留结构用于关键字/表名分析。"""
    cleaned = _COMMENT_RE.sub(" ", sql)
    cleaned = _STRING_RE.sub(" ", cleaned)
    return cleaned


class SQLValidator:
    """只读 + 表级权限的 SQL 校验器。"""

    def __init__(
        self,
        known_tables: set[str],
        role_permissions: dict[str, set[str]] | None = None,
    ) -> None:
        self.known_tables = {t.lower() for t in known_tables}
        # role -> 允许访问的表集合；未配置表示允许全部已知表。
        self.role_permissions = {
            role: {t.lower() for t in tables} for role, tables in (role_permissions or {}).items()
        }

    def validate(self, sql: str, user_role: str = "analyst") -> str:
        """校验通过返回去除尾部分号的规范化 SQL；否则抛类型化异常。"""
        if not sql or not sql.strip():
            raise UnsafeSQLError("SQL 为空")

        # 3) 单语句：去掉末尾一个分号后，任何残留分号都视为堆叠注入。
        core = sql.strip().rstrip(";").strip()
        if ";" in core:
            raise UnsafeSQLError("检测到多条语句（分号注入），已拒绝")

        cleaned = _strip_comments_and_strings(core)
        compact = re.sub(r"\s+", " ", cleaned).strip()
        if not compact:
            raise UnsafeSQLError("SQL 无有效内容")

        # 1) 只读语句白名单
        first_word = compact.split(" ", 1)[0].upper()
        if first_word not in {"SELECT", "WITH"}:
            raise UnsafeSQLError(f"只允许 SELECT/WITH 只读查询，实际以 {first_word} 开头")

        # 2) 危险关键字
        forbidden = _FORBIDDEN_RE.search(compact)
        if forbidden:
            raise UnsafeSQLError(f"检测到危险关键字：{forbidden.group(1).upper()}")

        # 4)+5) 表名与权限
        tables = {m.lower() for m in _TABLE_RE.findall(compact)}
        for table in tables:
            if table.startswith("sqlite_"):
                raise UnsafeSQLError("禁止访问 SQLite 系统表")
            if table not in self.known_tables:
                raise UnsafeSQLError(f"未知数据表：{table}（不在注册表白名单内）")
            allowed = self.role_permissions.get(user_role.lower())
            if allowed is not None and table not in allowed:
                raise PermissionDeniedError(f"角色 {user_role} 无权访问数据表 {table}")

        return core
