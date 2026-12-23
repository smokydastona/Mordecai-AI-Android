---
name: dsh-scrum-master
description: 敏捷项目管理、WBS 结构化任务拆解与甘特图排期大师。支持将复杂目标拆解为可估时验收的任务卡片、生成标准 Mermaid 甘特图与关键路径 (Critical Path) 分析、输出带风险预警的项目周报与排期留痕卡片。
whenToUse: 用户需要项目排期、任务拆解 (WBS)、画甘特图 (Gantt)、分析关键路径、编写项目周报或做 Sprint 敏捷规划时。
---

# 敏捷项目管理与排期工程技能 (dsh-scrum-master)

当面对复杂项目落地、大目标任务拆解、排期估时、风险把控或向上汇报进度时，本技能提供 PMP / 敏捷教练级别的专业支持。

## 🧭 可视化敏捷推进时序流 (Gantt Workflow)

```mermaid
gantt
    title 🎯 敏捷 Sprint 关键路径与排期甘特图
    dateFormat  YYYY-MM-DD
    section 1. 方案与设计
    需求对齐与接口协议定稿 :done, des1, 2026-10-08, 2d
    技术方案与架构评审 :done, des2, after des1, 1d
    section 2. 核心研发
    后端核心数据链路实现 :active, dev1, after des2, 4d
    移动端界面与交互对接 :dev2, after des2, 3d
    section 3. 联调与验收
    端到端集成联调 (关键路径) :crit, test1, after dev1, 2d
    性能压测与灰度放量 :test2, after test1, 2d
    全量交付与复盘 :milestone, m1, after test2, 0d
```

## 🛠️ 核心交付规范

### 1. WBS 结构化任务拆解矩阵
必须将目标拆解为粒度在 0.5~2 人天（Man-Days）的标准任务卡片：
- **任务编号与名称**
- **估算工时**：明确人天（d）或故事点（Story Points）
- **前置依赖 (Dependencies)**
- **验收标准 (Definition of Done - DoD)**

### 2. 关键路径分析 (Critical Path Analysis)
- 标出决定整个项目总工期的最长链路；
- 识别**非关键路径的任务浮动时间 (Slack Time)**。

### 3. 项目风险雷达与预警 (Risk Matrix)
- 列出 Top 3 潜在风险；
- 针对每个风险提供**缓解措施 (Mitigation Plan)** 与**备用预案 (Fallback)**。

## 📋 必带项目排期留痕卡片 (Project Trace Card)

```markdown
---
### 📋 敏捷项目排期留痕卡片 (Scrum Master Trace Card)
- **项目编号**：`PM-20261007-004`
- **项目名称**：`DSH 安卓端智能工作流全面升级`
- **总估算工时**：`14 人天 (Man-Days)` | **排期周期**：`2026-10-08 ~ 2026-10-24`
- **关键路径 (Critical Path)**：`架构设计 ➔ 核心数据链路 ➔ 端到端集成联调 ➔ 灰度放量`
- **当前健康度**：`🟢 正常 (On Track)`
- **归档时间**：2026-10-07 18:48 (DSH Scrum Master Engine)
---
```
