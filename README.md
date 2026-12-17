# text2sql-analytics（Text-to-SQL 智能问数平台）

> 把自然语言问题变成可信、可审计的 SQL 查询结果——语义层消歧 + Schema Linking + 安全校验。

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](pyproject.toml)
[![CI](https://img.shields.io/badge/CI-passing-brightgreen.svg)](.github/workflows/ci.yml)
[![Stars](https://img.shields.io/github/stars/zhuguanghui/text2sql-analytics?style=social)](https://github.com/)

面向业务人员的智能问数：整合多系统数据、沉淀主题数仓与统一指标口径后，让业务方用自然语言直接查数，
同时用工程手段保证"生成的 SQL 不删库、不越权、字段选得准、指标口径不歧义"。

- 🧠 **语义层消歧**：字段含义/别名/枚举/指标口径结构化治理，解决"同一指标多口径"歧义。
- 🔍 **Schema Linking**：从数百字段中多源打分筛 Top-K，降低 prompt 噪声与选错字段概率。
- 🛡️ **SQL 安全校验**：只读白名单 + 危险语句拦截 + 堆叠注入防护 + 表级权限，双层防御。
- 🧪 **离线可跑**：MockLLM + SQLite 内存库，`pytest` 全程无网络，31 个用例全通过。
- 📊 **可审计结果**：返回 SQL、选中字段、指标口径、告警与自然语言解释，链路可追溯。

## 📸 截图预览

> 下图为**示意图（Schematic）**，非真实运行截图；所有字段与数值均为**示例/demo 数据**。

![问数终端演示（示意图）](assets/screenshots/demo_terminal.svg)

![消歧与安全校验（示意图）](assets/screenshots/safety_check.svg)

## 🚀 快速开始

```bash
# 1. 进入项目并创建虚拟环境
cd text2sql-analytics
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate

# 2. 安装依赖（默认 mock 模式，无需任何密钥/数据库）
pip install -r requirements.txt

# 3. 运行端到端问数演示
python examples/basic_ask.py

# 4. 运行语义层消歧 + 安全校验演示
python examples/semantic_disambiguation.py

# 5. 运行测试（预期 39 passed）
python -m pytest -q

# 6. 可选：切换真实 LLM 生成 SQL（DeepSeek，OpenAI 兼容网关）
export T2SQL_LLM_PROVIDER=openai T2SQL_LLM_BASE_URL=https://api.deepseek.com \
  T2SQL_LLM_MODEL=deepseek-chat T2SQL_LLM_API_KEY=sk-你的密钥
python examples/basic_ask.py          # DeepSeek 生成 SQL -> 安全校验 -> SQLite 执行 -> 解释
```

详细步骤见 [docs/QUICKSTART.md](docs/QUICKSTART.md)。

## 🏗️ 架构

```mermaid
flowchart TD
    U[业务人员自然语言问题] --> L[Schema Linking<br/>几百字段→Top-K 相关字段]
    L --> S[语义层注入<br/>字段含义/别名/枚举/指标口径]
    S --> G[LLM 生成 SQL<br/>MockLLM 可离线]
    G --> V{SQL 安全校验<br/>只读/危险语句/权限}
    V -- 拒绝 --> X[结构化错误码]
    V -- 通过 --> E[SQLite 只读执行<br/>行数上限]
    E --> N[结果解释 + 可视化数据]
```

分层为 `api（请求解析） → service（编排） → semantic/schema/llm/sql（领域能力） → config/errors/models（基础设施）`，
全部依赖通过构造函数注入。详见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。

## ✨ 核心特性

- **语义层结构化治理**：把分散在多系统的字段含义、别名（"下单时间"→`created_at`）、枚举（"已支付"→`status=2`）沉淀为 pydantic 对象，可版本化、可导出；解决了"LLM 靠字段名猜中文枚举写法"的问题。
- **同一指标多口径消歧**：`销售额` 默认按 GMV（`order_amount`），出现"实付/到账"等触发词自动切换到实付口径（`paid_amount`），命中多口径时给出告警——解决了业务方混用口径导致数字对不上的问题。
- **Schema Linking 降噪**：对字段名字、别名、业务含义、枚举、表名多源打分取 Top-K（默认 12），把数百字段压到十几个，既省 token 又可解释"为什么选了这个字段"。
- **纵深 SQL 安全**：去注释→禁多语句→只读白名单→剥离字符串后扫危险词→表名白名单+角色权限+禁系统表，最后数据库层再 `PRAGMA query_only=ON` 兜底。
- **可审计结果**：每次返回实际执行 SQL、选中字段、指标口径、告警与解释，便于复盘与结果审计。

## 🎯 设计难点与解法

### 难点一：同一指标多口径 + 字段别名 + 枚举值导致的问数歧义

- **朴素做法为何不行**：把所有字段和口径用自然语言写进 prompt，LLM 容易把"销售额"算成 GMV 或实付、把"已支付"当成字符串 `"已支付"`，结果数字对不上、无法复现。
- **我的方案**：把语义层建成结构化模型（`MetricDefinition` 含 `variants`+`triggers`，`ColumnSchema` 含 `aliases`+`enum_values`），用确定性的 `resolve()` 做口径选择与别名归一，再渲染成注入上下文。口径选择可单测、可解释，命中多口径时主动告警而不是静默选一个。

### 难点二：LLM 生成 SQL 的安全风险

- **朴素做法为何不行**：直接 `execute(llm_output)`，一句 `DROP TABLE` 或 `SELECT 1; DELETE ...` 就会造成数据破坏；中文注释里藏危险词还会绕过简单关键词过滤。
- **我的方案**：`SQLValidator` 多阶段校验（详见核心特性），特别是先剥离注释与字符串字面量再扫危险关键字，避免误判与绕过；再叠加数据库只读模式的第二道防线。

### 难点三：从几百字段中筛相关字段

- **朴素做法为何不行**：全量字段注入 prompt，token 成本高、噪声大，LLM 在相似字段（如 `order_amount` vs `paid_amount`）间更容易选错。
- **我的方案**：多源加权打分 + Top-K 截断（见 `schema/linker.py`），权重可解释、结果可复现，方便根据问数反馈持续调权。

## 🧪 测试

```bash
python -m pytest -q
# 实测结果：39 passed in 0.08s（含 OpenAI 兼容 LLM 的 mock 测试）
```

覆盖场景：

| 模块 | 用例数 | 覆盖内容 |
| --- | --- | --- |
| `test_executor` | 4 | 真实 SQLite 查询、行数截断、只读保护、异常 SQL |
| `test_schema_linker` | 5 | 中英文分词、相关字段筛选、Top-K、无匹配、幂等性 |
| `test_semantic_layer` | 6 | 别名归一、指标默认/触发口径、上下文注入含枚举 |
| `test_service` | 7 | 端到端消歧/枚举过滤/分组、字段溯源、API 成功与错误映射 |
| `test_sql_validator` | 9 | 只读白名单、危险语句、堆叠注入、越权、系统表、注释绕过 |

所有外部 LLM 与数据库均被 mock/本地化，`pytest` 离线可跑通。

## 📁 目录结构

```text
text2sql-analytics/
├── .github/workflows/ci.yml       # lint + test（Python 3.10~3.12）
├── src/text2sql/
│   ├── config.py                  # 环境变量配置，fail fast
│   ├── errors.py                  # 类型化异常体系
│   ├── models.py                  # pydantic 数据模型
│   ├── demo.py                    # 演示数据装配（示例数据）
│   ├── semantic/layer.py          # 语义层：别名/枚举/指标口径消歧
│   ├── schema/linker.py           # Schema Linking 多源打分
│   ├── llm/{base,mock}.py         # LLM 协议 + 离线 Mock
│   ├── sql/{validator,executor}.py# 安全校验 + 只读执行
│   ├── service.py                 # 全链路编排
│   └── api.py                     # 请求解析与错误映射
├── tests/                         # 31 个离线单测
├── docs/{ARCHITECTURE,QUICKSTART,TROUBLESHOOTING}.md
├── examples/{basic_ask,semantic_disambiguation}.py
├── assets/screenshots/*.svg       # 示意图（Schematic）
├── scripts/demo_data.py           # 导出字段目录 JSON
└── pyproject.toml / requirements.txt / LICENSE / CHANGELOG.md
```

## 📚 技术栈

- **Python 3.10+**（开发验证 3.13）
- **pydantic 2.5+ / pydantic-settings 2.1+**：数据校验与配置
- **sqlite3（标准库）**：内存库真实 SQL 执行演示
- **pytest 7.4+ / ruff**：测试与静态检查
- **LLM 抽象**：用 `typing.Protocol` 定义最小接口（借鉴 LangChain SQL agent 的解耦思路），默认离线 Mock，未引入重量级依赖

## 🙏 参考与致谢

本项目为原创实现，核心代码独立编写。设计与指标思路参考以下真实开源项目/数据集与论文，均按各自许可使用，特此致谢：

- **Vanna.ai**（MIT，https://github.com/vanna-ai/vanna）—— 参考其"用元数据/DDL 增强 Text-to-SQL 提示"的思路；本项目改进为结构化的**语义层**（别名、枚举、多口径指标），并用确定性规则做口径消歧与可解释的 Schema Linking。
- **LangChain SQL agent**（MIT，https://github.com/langchain-ai/langchain）—— 借鉴其"模型与业务解耦、工具调用分层"的架构；本项目改用 `typing.Protocol` 定义最小 LLM 接口，避免引入重量级依赖，便于离线 mock。
- **Spider benchmark**（MIT，https://github.com/taoyds/spider）—— 参考其 Text-to-SQL 任务范式与"跨表/多字段"评测设定；本项目聚焦工程落地中的安全与口径治理，未使用其数据集。
- **论文《Spider: A Large-Scale Human-Labeled Dataset for Text-to-SQL》**（Yu et al., 2018，EMNLP，https://arxiv.org/abs/1809.08887）—— 参考其对复杂跨表查询的建模思路，用于理解 Schema Linking 的必要性。

> 说明：本项目未复制上述项目代码；演示字段、枚举与数值均为**示例/demo 数据**，非真实业务数据。

## 📄 许可证

MIT License © 2026 Zhu Guanghui。详见 [LICENSE](LICENSE)。

## 👤 作者

**朱光辉** —— 约 6 年开发经验（数据开发起家），近 2 年专注 AI 应用落地（RAG / Agent / Text-to-SQL / 数据治理）。
