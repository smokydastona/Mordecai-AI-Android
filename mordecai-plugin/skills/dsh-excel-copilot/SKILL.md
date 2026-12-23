---
name: dsh-excel-copilot
description: Excel 复杂多表批量对齐、公式自动化与智能母表生成专家。支持跨部门/多渠道表格智能对齐、异构字段合并、SUM/AVG 动态公式注入与标准高颜值 .xlsx 导出，带可视化数据流向图与对账留痕卡片。
whenToUse: 用户需要合并多个 Excel/CSV 表格、对齐异构字段、批量生成带计算公式的 .xlsx 文件、或做复杂表格数据自动化时。
---

# Excel 多表对齐与公式自动化技能 (dsh-excel-copilot)

在手机端处理财务对账表、跨部门销售报表或异构数据汇总时，本技能提供**零依赖、自动化合并异构表格、自动注入 Excel 公式并生成大厂级高颜值 `.xlsx` 文件**的能力。

## 🧭 可视化数据合并与对齐工作流 (Visual Excel Pipeline)

```mermaid
flowchart TD
    classDef input fill:#161b22,stroke:#58a6ff,stroke-width:2px,color:#f0f6fc;
    classDef align fill:#21262d,stroke:#bc8cff,stroke-width:2px,color:#f0f6fc;
    classDef xlsx fill:#21262d,stroke:#3fb950,stroke-width:2px,color:#f0f6fc;
    classDef audit fill:#21262d,stroke:#d29922,stroke-width:2px,color:#f0f6fc;

    Files["📥 多个异构 CSV/XLSX 输入"]:::input --> Header["🔍 智能表头语义对齐"]:::align
    Header --> Clean["🧹 空值填充、类型校验与去重合并"]:::align
    Clean --> Formula["📐 SUM / AVERAGE / IF 动态公式注入"]:::align
    Formula --> Build["⚙️ excel_copilot.py 零依赖构建标准 XLSX"]:::xlsx
    Build --> Card["📦 呈递 .xlsx 文件卡片 (present)"]:::xlsx
    Card --> Trace["📋 输出多表合并对账留痕卡片"]:::audit
```

## 🛠️ 核心交付规范

### 1. 多表智能对齐与清洗
- 自动识别异构表头同义词；
- 自动补齐缺失列，防止行错位；
- 统计清洗掉的空行与异常格式数量。

### 2. 标准 Excel 样式与公式规范
- **表头风格**：商务科技蓝底色 (`#0969DA`)、白色加粗字体、居中对齐；
- **自适应列宽**：根据内容长度设置合理列宽；
- **原生公式注入**：汇总行必须使用标准 Excel 动态公式。

### 3. 生成与呈递
调用 `excel_copilot.py` 生成表格，并通过 `present` 工具将文件卡片呈递给用户。
