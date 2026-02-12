"""Schema Linking 子包：从大字段目录中筛选与问题相关的字段，降低 prompt 噪声。"""

from text2sql.schema.linker import SchemaLinker

__all__ = ["SchemaLinker"]
