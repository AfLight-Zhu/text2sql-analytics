"""Text-to-SQL 智能问数平台。

将自然语言问题经过 Schema Linking、语义层注入、LLM 生成 SQL、安全校验、
执行与结果解释，转换为可信、可审计的数据查询结果。

分层结构：
    config/errors/models  -> 基础设施
    semantic/             -> 语义层（字段含义/别名/枚举/指标口径）
    schema/               -> Schema Linking（从大字段目录中筛选相关字段）
    llm/                  -> LLM 抽象与离线 mock
    sql/                  -> SQL 生成、安全校验、执行
    service/api           -> 业务编排与请求解析
"""

__version__ = "0.1.0"
