"""执行器测试：真实 SQLite 内存库查询、行数截断、只读保护。"""


import pytest

from text2sql.errors import SQLExecutionError
from text2sql.sql.executor import SQLExecutor


def test_execute_real_query(executor):
    cols, rows, truncated = executor.execute("SELECT COUNT(*) AS cnt FROM dwd_orders")
    assert cols == ["cnt"]
    assert rows[0][0] == 5
    assert truncated is False


def test_execute_truncation():
    ex = SQLExecutor.from_memory(
        "CREATE TABLE t (n INTEGER); " + "".join(f"INSERT INTO t VALUES ({i});" for i in range(10)),
        max_rows=3,
    )
    _cols, rows, truncated = ex.execute("SELECT n FROM t")
    assert len(rows) == 3
    assert truncated is True
    ex.close()


def test_executor_is_readonly(executor):
    with pytest.raises(SQLExecutionError):
        executor.execute("DROP TABLE dwd_orders")


def test_bad_sql_raises(executor):
    with pytest.raises(SQLExecutionError):
        executor.execute("SELECT * FROM no_such_table")
