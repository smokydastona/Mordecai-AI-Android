---
name: dsh-deep-research
description: 深度技术方案调研、多维竞品对比与架构选型专家。支持 10+ 维度 Trade-off 决策矩阵输出、大厂标准 RFC/ADR 架构提案白皮书撰写，并在交付时提供严密的可视化选型决策推导树与架构决策工作留痕卡片。
whenToUse: 用户需要进行技术方案选型、框架/开源库对比调研、编写架构决策记录 (ADR)、或撰写大厂级技术提案 (RFC) 时。
---

# 深度技术调研与架构选型技能 (dsh-deep-research)

当面临重大的技术方案决策、中间件/数据库选型、竞品技术方案对标或撰写系统架构提案时，本技能提供严谨、系统、工业级的决策支撑，**严格遵循可视化推导树与 ADR 架构留痕规范**。

## 🧭 可视化选型决策推导树 (Decision Workflow)

```mermaid
flowchart TD
    classDef req fill:#161b22,stroke:#58a6ff,stroke-width:2px,color:#f0f6fc;
    classDef matrix fill:#21262d,stroke:#bc8cff,stroke-width:2px,color:#f0f6fc;
    classDef decide fill:#21262d,stroke:#3fb950,stroke-width:2px,color:#f0f6fc;
    classDef adr fill:#21262d,stroke:#d29922,stroke-width:2px,color:#f0f6fc;

    Demand["🎯 核心业务场景与硬性约束 (QPS/成本/SLA)"]:::req --> Matrix["📊 10 维选型决策权衡矩阵 (Trade-off Matrix)"]:::matrix
    Matrix --> Dim1["读写吞吐 & 延迟 P99"]
    Matrix --> Dim2["运维与硬件成本 (TCO)"]
    Matrix --> Dim3["生态成熟度 & 社区活跃度"]
    Matrix --> Dim4["高可用与容灾恢复难度"]
    Dim1 & Dim2 & Dim3 & Dim4 --> Filter["⚖️ 关键约束筛选与边界权衡"]:::matrix
    Filter --> Choice["🏆 最终推荐方案与决策理由"]:::decide
    Choice --> ADR["📋 归档架构决策记录 (ADR / RFC 留痕)"]:::adr
```

## 🛠️ 核心交付规范

### 1. 10 维技术权衡矩阵 (Trade-off Matrix)
必须对候选方案建立严密的对比表格，涵盖架构复杂度、性能、成本、生态、运维、扩展性、学习曲线、开源协议、社区活跃度、综合推荐度。

### 2. 标准大厂 RFC / ADR 架构提案
- **Context (背景与痛点)**
- **Decision (最终决策)**
- **Consequences (利弊影响)**
- **Rollback & Migration (迁移与回滚预案)**

## 📋 必带架构决策留痕卡片 (ADR Card)

```markdown
---
### 📑 架构决策留痕卡片 (Architecture Decision Record - ADR)
- **ADR 编号**：`ADR-20261007-003`
- **方案主题**：`千万级实时日志检索与监控系统存储选型`
- **状态 (Status)**：`✅ Accepted (已采纳)`
- **决策结论**：推荐采用 `ClickHouse + Vector` 架构替代原有 `ELK` 方案。
- **关键考量 (Key Trade-offs)**：
  1. 存储成本直降 65%；
  2. 聚合分析查询提速 10 倍以上；
  3. 放弃高频点查倒排全文打分，换取超高吞吐与极低硬件开销。
- **决策归档时间**：2026-10-07 18:45 (DSH Deep Research Engine)
---
```
