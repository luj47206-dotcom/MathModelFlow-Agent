---
name: 04mind-plot
description: 为数学建模竞赛论文生成问题分析与求解思路图。读取人类总览、求解规格和按需的实际求解报告，以 Schema 2.1 模块语义 JSON 为事实源，生成原生可编辑 PPTX、论文用 PNG、布局检查文件和 mind_manifest.json。支持总览、问题依赖、方案演化、机理抽象、算法流程和同口径比较六类论文语义图；仅在用户明确要求思路图、流程图或问题分析图时执行，不绘制数值科研图。
---

# 04mind-plot

## 目标

把“解题思维”组织成可读、可编辑、可追溯的论文流程图。PPTX 是人工调整载体，PNG 是论文使用文件，`.mind.json` 是机器可重建的语义事实源。

## 边界

- `planning`：仅可读取 `analysis/01_题目分析与建模路线.md`、`analysis/02_求解规格.md` 及其已登记依赖；用于表达计划路线。运行门槛为 `baseline_review`。
- `outcome`：在上述文件之外，可读取已完成的基线/主方案结果报告；用于表达实际采用、比较和验证链。运行门槛为 `main_review` 或 `solve_complete`。
- 不改变模型、约束、目标、阈值和工作流状态。
- 不把计划节点伪装成已完成事实，不把实际结果回写到冻结的 `02_求解规格.md`。
- 不绘制折线、柱状、热力、回归等数值科研图；这属于 `04sci-plot`。

## 固定输出

每个模式生成一个 PPTX，每张图占一页：

```text
Mind/
├─ source/
│  ├─ planning/*.mind.json
│  └─ outcome/*.mind.json
├─ planning/
│  ├─ planning_mind_diagrams.pptx
│  ├─ M*.png
│  ├─ M*.layout.json
│  ├─ edit_baseline.json
│  ├─ manual_edit_audit.md
│  └─ mind_manifest.json
└─ outcome/
   └─ 同结构
```

PPTX 内的节点、文字、分区和连接线必须是原生对象；不得把整张图作为位图铺进幻灯片。

## 执行流程

1. 读取 `solve/workflow_status.json` 与 `solve/artifacts_manifest.json`，确认模式门槛和输入权威性。
2. 先画“语义结构”，再选择布局。不得先套模板再塞内容。
3. 在 `Mind/source/<mode>/` 编写一个或多个 `.mind.json`，固定使用 `schema_version: "2.1"`、`visual_profile: "paper_modules_v1"` 与 `layout: {"profile": "auto"}`，按 `references/mind-spec.schema.json` 校验。其他版本、字符串布局和自选布局名称一律拒绝。
4. 先选择图的语义，再组织研究模块：
   - `overview`：回答整篇论文如何完成求解。
   - `problem_dependency`：回答各子问题为何依赖、传递什么；节点必须有 `method + product`，关键边必须有 `label + relation`。
   - `solution_evolution`：回答最终模型或求解方案为何形成；用 `evolution_mode=upgrade_chain|parallel_compare` 表示结构，用 `evolution_subject=model|solver|mixed` 表示升级对象。
   - `mechanism_map`：用 `mechanism_mode=abstraction_chain|causal_layered` 表达现实对象、机制、变量、方程与可观测结果。
   - `algorithm_flow`：用 `algorithm_mode=linear_pipeline|iterative_optimization|branching_decision` 表达算法内部流程；迭代型必须有判断、循环和终止出口。
   - `comparison`：用 `comparison_mode=parallel_evidence|criteria_matrix|tradeoff_decision` 表达共同口径、方案证据与唯一综合结论。
5. 由模块数量自动确定几何骨架：2 模块左右并列、3 模块上二下一、4 模块 2×2、5 模块上二下三、6 模块 2×3。图型语义和 `relation_pattern` 决定连线关系，作者不得绕过模块语义直接指定几何布局。
6. 运行生成、校验并检查 PNG：

```powershell
node scripts/build.mjs --project-root <项目目录> --mode planning
python scripts/validate_mind_contracts.py <项目目录> planning
```

7. 人工调整 PPTX 后运行：

```powershell
node scripts/audit-edits.mjs --project-root <项目目录> --mode planning
```

仅移动、缩放和样式变化可直接刷新 PNG；文本变化会进入 `content_review_required`。确认语义变化后再加 `--approve-content`。
8. 视觉验收通过后登记：

```powershell
node scripts/register.mjs <项目目录> planning
```

## 设计门槛

- 核心设计顺序固定为：先划分研究模块，再确定模块层级，再表达模块间的信息传递，最后选择几何布局。
- 大问题必须模块化；模块内部只保留必要的方法、判断和产物，并用紧凑实框表达内部流程。模块边界优先使用低饱和虚线框。
- 重点表达模块之间的依赖、输入输出、分支汇合和思维转换，不得把复杂研究框架退化为单一执行顺序。
- 优先呈现“现实问题 → 评价指标 → 数学模型 → 评价结果 → 策略”的建模认知转换；核心模型名可作为视觉中心。
- 存在并行分析、多方案比较或前问输出进入后问时，优先使用分支—汇合结构。
- 同一图应同时说明主要方法和对应产物，但不要求每个细节都有独立方框。
- 配色服务于模块区分；模块内部保持同色系，跨模块使用蓝、浅蓝、橙、绿、灰区分。
- 在保证 16pt 正文可读的前提下提高信息密度，优先使用方形、折返、环形或分支汇合布局压缩无效留白。
- 一张图只承担一个论证任务；全局总览、分问题路线、方案对比应拆页。
- `diagram_id` 只是产物编号，不决定图类型。
- `problem_dependency` 不得仅以 Q1→Q2→Q3 表示顺序；存在分支或汇合时必须按真实依赖表达，并标注主要传递内容。
- `solution_evolution` 不得把求解器增强误写成模型升级；必须依据实际记录分别选择 `evolution_mode` 与 `evolution_subject`，并保留唯一最终选择节点。
- `mechanism_map` 必须从现实对象追踪到数学机制和可观测输出，不得退化为普通“数据—建模—结果”流程。
- `algorithm_flow` 必须只有一个起点；判断节点至少有两条带标签的出边，迭代型必须存在可终止循环。
- `comparison` 必须至少包含两个方案、共同评价口径、各方案证据和唯一结论；不同目标、数据或约束不得直接比较。
- 节点按 `role` 配色：输入/共享为灰，建模/基线为蓝，优化/改进为橙，验证/增强为绿。
- 页面内部不得显示总标题、副标题、模式标签或脚注；`spec.title` 写入 manifest 的 `caption`，由论文 `figure` 环境显示图注。
- 每页建议 4–12 个节点，硬上限 16；分区不超过 6。
- 标题不是节点复述；节点标题表达动作或判断，细节表达方法、输入或验证。
- 不使用“第一泳道承载全部内容”的布局。分区必须对应真实阶段、任务、路线或比较维度。
- 优先保持 16pt 以上节点标题；不得通过无限缩小字体来容纳内容。
- 六类语义图的节点正文固定使用 16pt；卡片尺寸应贴合标题与正文，内容过长时应精简文字或适度扩大节点，不得缩小正文或用大面积卡片留白。
- 六类语义图的节点标题和正文统一使用黑色；模块标签可使用白字，连线短标签可使用中性灰。
- 模块图中的节点正文统一按“方法｜…”与“产物｜…”分行显示；模块标题色块使用短标签，不延伸成横跨模块的长条。
- `paper_modules_v1` 必须包含 2–6 个非空模块；每个节点必须显式指定 `region`、`method` 和 1–2 项 `product`，不得再用 `detail/task/output` 拼接正文。
- 生成前必须通过语义契约；生成后必须通过 `visual_qa.json` 的字号、边界、模块归属、标签宽度和标签—正文避让检查。任何硬检查失败均不得导出最终 PPTX/PNG。
- 连线表达依赖、反馈或比较关系；装饰性线条不计为关系。
- 节点按阶段轮换 `04sci-plot` 的蓝、橙、绿、浅蓝色系，避免整页单色；颜色用于区分语义，不作为唯一编码。

完整规范见 [references/paper-flow-style.md](references/paper-flow-style.md)。
视觉回归以当前 Schema 2.1 六类模块化 smoke test、`visual_qa.json` 和真实项目回归为准，不读取旧版 PPTX/PNG 金样。

## 失败处理

- 缺少权威输入、阶段不符、语义规范无效或边引用不存在：停止，不生成。
- PPTX 文本被人工修改但未确认：保留审计报告，不刷新 PNG，不登记。
- 视觉检查出现溢出、遮挡、节点拥挤或关系不可读：调整语义拆分或布局后重新生成。
- 旧产物被替换时由登记脚本标记为 `stale`，不得静默覆盖登记记录。
