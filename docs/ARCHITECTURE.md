# 架构设计

## 1. 分层结构

本项目采用「基础设施 → 领域能力 → 编排 → 接口」四层架构，依赖单向向下。

```mermaid
flowchart TD
    subgraph API["接口层 api.py"]
        A[Text2SQLAPI<br/>请求解析 / 错误映射]
    end
    subgraph SVC["编排层 service.py"]
        S[Text2SQLService<br/>全链路编排]
    end
    subgraph CORE["领域能力层"]
        SL[semantic/layer.py<br/>语义层]
        SK[schema/linker.py<br/>Schema Linking]
        LL[llm/*<br/>LLM 抽象与 Mock]
        VD[sql/validator.py<br/>安全校验]
        EX[sql/executor.py<br/>只读执行]
    end
    subgraph BASE["基础设施层"]
        CF[config.py]
        ER[errors.py]
        MO[models.py]
    end
    A --> S
    S --> SL & SK & LL & VD & EX
    CORE --> BASE
```

- **接口层**：只做请求校验与异常→错误码映射，不含业务逻辑，可直接挂 FastAPI。
- **编排层**：串联全链路，持有所有依赖（构造注入），是唯一理解「完整流程」的地方。
- **领域能力层**：语义层、Schema Linking、LLM、SQL 校验、执行器各自独立可测。
- **基础设施层**：配置（fail fast）、类型化异常、pydantic 模型。

## 2. 数据流

```mermaid
flowchart LR
    Q[自然语言问题] --> L[Schema Linking<br/>几百字段 → Top-K]
    L --> I[语义层注入<br/>含义/别名/枚举/口径]
    I --> G[LLM 生成 SQL]
    G --> V{安全校验}
    V -- 不通过 --> X[拒绝并返回错误码]
    V -- 通过 --> E[SQLite 只读执行]
    E --> N[结果解释 + 可视化数据]
```

一次 `ask()` 调用内部步骤（见 `service.py`）：

1. `link(question)` —— 从字段目录筛出相关字段；
2. `inject_context(selected, question)` —— 产出 schema 上下文与指标口径上下文；
3. `llm.generate_sql(GenerationRequest)` —— 生成 SQL（真实实现渲染 prompt，测试用 MockLLM）；
4. `validator.validate(sql, role)` —— 只读 / 危险语句 / 越权校验；
5. `executor.execute(sql)` —— 只读执行 + 行数上限；
6. `llm.explain(...)` —— 结果解释，连同选中字段、口径、告警组成可审计的 `QueryResult`。

## 3. 关键设计决策

### 决策一：语义层用数据定义而非硬编码 prompt

字段含义、别名、枚举、指标口径全部建模为 pydantic 对象（`ColumnSchema` / `MetricDefinition`），
可版本化、可校验、可导出 JSON。这样"同一指标多口径"不是散落在 prompt 里的自然语言，
而是带触发词的结构化定义，消歧逻辑在 `MetricDefinition.resolve()` 中可单测。

### 决策二：安全校验采用"白名单 + 归一化 + 多阶段"

`SQLValidator.validate()` 依次执行：

1. 去掉 SQL 注释（`--` 与 `/* */`），避免注释藏危险语句；
2. 检测多语句（分号后仍有内容），防堆叠注入；
3. 首关键字必须是 `SELECT` / `WITH`；
4. 剥离字符串字面量后扫描危险关键字，避免 `SELECT 'delete'` 误判；
5. 提取 `FROM` / `JOIN` 表名，校验表白名单 + 角色权限 + 禁止 `sqlite_*` 系统表。

即使校验被绕过，执行器仍用 `PRAGMA query_only=ON` 在数据库层面再上一道保险。

### 决策三：Schema Linking 可解释、可复现

对每个字段用多源信号打分（字段名/别名/含义/枚举/表名，权重不同），取 Top-K。
不使用不可解释的向量相似度，便于业务方理解"为什么选了这个字段"，也便于离线跑。

### 决策四：外部依赖全部可注入

LLM / 执行器 / 校验器都通过构造函数注入，`MockLLM` 让测试与演示完全离线、零网络。
接入真实模型只需实现 `llm.base.LLM` 协议，不改编排层。

> 说明：演示库为精简版（3 表 / 16 字段），真实业务场景梳理约 600+ 字段；
> 架构与算法一致，仅规模不同。所有演示数据均为示例数据。
