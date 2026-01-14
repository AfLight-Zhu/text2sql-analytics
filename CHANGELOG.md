# 变更记录

本项目遵循语义化版本（SemVer）。

## 0.1.0 (2026-03)

- feat: 完成 Text-to-SQL 全链路（Schema Linking → 语义层注入 → SQL 生成 → 安全校验 → 执行 → 解释）
- feat: 语义层支持字段别名归一、枚举值映射与同一指标多口径消歧
- feat: SQL 安全校验（只读白名单、危险语句拦截、堆叠注入防护、表级权限、系统表防护）
- feat: Schema Linking 多源打分 + Top-K 截断，降低大字段目录的 prompt 噪声
- test: 31 个离线单测，覆盖语义层、Schema Linking、安全校验、执行器、端到端与 API
- docs: 补充架构说明、快速开始、排障指南与示意图
