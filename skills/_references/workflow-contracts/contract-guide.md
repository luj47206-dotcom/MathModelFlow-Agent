# 工作流结构化契约

## 目的

统一 `03model-solve`、外部绘图模型和 `04sci-plot` 的机器接口。JSON 文件必须先通过对应 Schema，再进入下一阶段。

## 文件

| 文件 | Schema | 责任方 |
|------|--------|--------|
| `solve/workflow_status.json` | `workflow_status.schema.json` | `03model-solve` |
| `solve/plot_tasks_baseline.json` | `plot_tasks.schema.json` | `03model-solve` |
| `solve/plot_tasks_outcome.json` | `plot_tasks.schema.json` | `03model-solve` |
| `solve/artifacts_manifest.json` | `artifacts_manifest.schema.json` | 求解与绘图共同登记 |
| `plot/**/charts_manifest.json` | `charts_manifest.schema.json` | `04sci-plot` |
| `Mind/<planning|outcome>/mind_manifest.json` | `mind-manifest.schema.json` | `04mind-plot` |
| `write/paper_plan.json` | `paper_plan.schema.json` | `05paper-write` |
| `write/REVISION_REQUEST.json` | `revision_request.schema.json` | `06paper-review` |

## 强制规则

1. 所有路径以项目根目录为基准，使用 `/` 作为 JSON 路径分隔符。
2. 所有哈希使用文件原始字节的 SHA-256，小写或大写十六进制均可。
3. `artifact_id` 和 `task_id` 在各自文件中必须唯一。
4. `plot_tasks` 的 `data_artifact_id` 必须指向 `artifacts_manifest` 中 `status=current` 的 CSV 或处理后数据。
5. `required_columns` 必须与 CSV 表头完全匹配。
6. 绘图不得改变 `workflow_status.stage`。
7. 输入哈希变化时不得删除旧文件；将受影响产物和问题状态标记为 `stale`。
8. 兼容投影文件只由上游主文件生成，禁止人工维护两套内容。
9. `workflow/stage_status.json` 是可变控制文件。它只能通过 `transition_global_stage.py` 或 `finalize_stage2.py` 修改（二者自动完成 `GLOBAL_STAGE_STATUS` 登记）；**禁止各 Skill 手工拼写该 JSON**。任何状态写入后必须立即登记哈希；不得重跑旧阶段的交接脚本冒充当前生产者。

### 全局阶段状态登记

`workflow/stage_status.json` 与普通冻结产物不同：它会被后续阶段持续更新，但在 `artifacts_manifest.json` 中始终以稳定 ID `GLOBAL_STAGE_STATUS` 表示当前版本。

写入顺序固定为：

```text
通过 transition_global_stage.py / finalize_stage2.py 原子写入 stage_status.json
→ 写入前校验旧状态与允许转换表
→ 写入后校验 Schema
→ 自动调用全局状态登记器（GLOBAL_STAGE_STATUS）
→ 运行对应严格校验配置（stage2-finalize / stage3-start / stage3-final）
```

各状态转换的唯一触发方见下表（`transition_global_stage.py` 子命令）：

| 转换 | 触发方 | 结果 |
|---|---|---|
| `start-stage2` | 02contest-analysis | 初始化全文件，`active_mode=undetermined` |
| `stage2` prepare / confirm | finalize_stage2.py prepare/confirm（唯一路径） | `stage2=review/passed`，current 仍 stage2 |
| `start-stage3` | 05paper-write（先过 stage3-start 门禁） | `current_stage=stage3`，`stage3=running` |
| `stage3-review` / `stage3-accept` | post-polish 06 / 用户 | `stage3=review/passed` |
| `reopen-stage2` / `resume-analysis` / `resume-solve` | 06/07 C 类问题 + 用户确认 | 项目级双状态事务 |

`active_mode` 只在 `prepare` 时由 `solution_basis` 唯一推导为 `baseline`/`outcome`；`confirm` 只复核不改写；`undetermined` 仅在阶段二未 prepare 时合法。

登记器（`register_global_stage_status.py`）由上述脚本自动调用，遵守以下规则：

- 不修改 `stage_status.json`；
- 当前记录继续使用 `GLOBAL_STAGE_STATUS`；
- 哈希变化时，将旧记录归档为 `GLOBAL_STAGE_STATUS_HISTORY_<旧哈希前12位>` 并标记 `stale`；
- 自动关联状态文件中引用且已登记为 `current` 的交接物；
- 使用临时文件和原子替换更新 `artifacts_manifest.json`；
- 相同哈希重复调用时保持幂等。

若状态写入成功但登记失败，本阶段不得宣告完成；事务命令会回滚到写入前状态，保留现场并报告登记错误。

### 产物角色

产物分为两类，在 `artifacts_manifest.json` 中均需登记 SHA-256：

| role | 含义 | 示例 | 被下游机器消费 |
|------|------|------|---------------|
| `pipeline` | 管线产物，下游 Skill 自动读取 | PNG、CSV、JSON | 是 |
| `deliverable` | 人工交付物，仅供人查看/编辑 | FIG（04sci-plot）、PPTX（04mind-plot） | 否 |

`kind=fig` 和思路图 PPTX 的产物默认为 `deliverable` 角色，不进入下游自动化流程，但仍需登记以确保可追溯。`04mind-plot` 的 `.mind.json` 是语义源，PNG 是 `05paper-write` 可引用的论文图。

### 目录命名约定

求解产物使用全小写目录名，收拢在 `solve/`（数值）和 `plot/`（图表）两级目录下。`Mind/`（04mind-plot 输出）保持既有命名。

### 全局三阶段

整个数学建模工作流分为三个全局阶段，由 `workflow/stage_status.json` 管理状态：

| 阶段 | 包含 Skills | 职责 | 交接物 |
|:---:|------------|------|--------|
| 阶段一 | 01contest-select | 选题与路线确认 | `handoff/stage1_to_stage2.md` |
| 阶段二 | 02contest-analysis + 03model-solve + 04sci-plot + 04mind-plot | 分析、求解、绘图 | `handoff/stage2_to_stage3.json`（指针合同）+ `handoff/stage2_to_stage3.md`（投影） |
| 阶段三 | 05paper-write + 06paper-review + 07paper-polish | 写作、编译、润色 | 终稿 PDF |

> 注意：01 和 03 的 SKILL.md 内部使用"第一步/第二步/…"或"数据准备/全问基线求解/…"等步骤命名，与全局三阶段无关。全局阶段状态仅通过 `stage_status.json` 中的 `current_stage` 字段判定。

### 阶段二收尾

阶段二进入阶段三前必须完整执行 [stage2-finalization.md](stage2-finalization.md)。该规范是 `handoff/stage2_to_stage3.json`、`HANDOFF_STAGE2_TO_STAGE3` 和 `GLOBAL_STAGE_STATUS` 的唯一正式收尾入口。

不得由 05paper-write 代替阶段二生成交接，不得在状态登记或完整契约校验失败时进入阶段三。

### 知识库

- **路径**：`VAULT_ROOT`
- **环境变量**：`VAULT_ROOT`（可选，未配置或不可读时跳过知识库）
- **使用指南**：`_references/vault/vault-knowledge-guide.md`

## workflow_status 完整示例

```json
{
  "schema_version": "1.1",
  "run_id": "2026-contest-B",
  "selected_problem": "B",
  "stage": "baseline_review",
  "questions": {
    "Q1": {
      "baseline": "passed",
      "main": "pending",
      "tests": "pending"
    }
  },
  "input_hashes": {
    "analysis/02_求解规格.md": "64位SHA-256"
  },
  "last_decision": null,
  "solution_basis": null,
  "optimality_classification": null,
  "blockers": [],
  "transition_history": [
    {
      "from": "ready",
      "to": "data_running",
      "decision": null,
      "at": "2026-01-01T08:00:00+08:00"
    },
    {
      "from": "data_running",
      "to": "baseline_running",
      "decision": null,
      "at": "2026-01-01T08:01:00+08:00"
    },
    {
      "from": "baseline_running",
      "to": "baseline_review",
      "decision": null,
      "at": "2026-01-01T10:00:00+08:00"
    }
  ],
  "updated_at": "2026-01-01T10:00:00+08:00"
}
```

实际哈希必须是文件原始字节的 64 位 SHA-256，示例占位文本不能直接用于校验。

## artifacts_manifest 完整示例

```json
{
  "schema_version": "1.0",
  "run_id": "2026-contest-B",
  "generated_at": "2026-01-01T10:00:00+08:00",
  "artifacts": [
    {
      "artifact_id": "Q1_BASELINE_T1_1",
      "kind": "csv",
      "phase": "baseline",
      "problem": "Q1",
      "path": "solve/q1/baseline/T1_1_result_baseline.csv",
      "sha256": "64位SHA-256",
      "producer": "solve/q1/problem1_baseline.py",
      "source_artifacts": ["GLOBAL_PROCESSED_DATA"],
      "created_at": "2026-01-01T10:00:00+08:00",
      "status": "current"
    }
  ]
}
```

## plot_tasks 完整示例

```json
{
  "schema_version": "1.0",
  "mode": "baseline",
  "generated_from": "solve/01_基线验收摘要.md",
  "generated_at": "2026-01-01T10:00:00+08:00",
  "tasks": [
    {
      "task_id": "Q1_F1",
      "chart_id": "F1_1",
      "problem": "Q1",
      "data_artifact_id": "Q1_BASELINE_T1_1",
      "data_file": "solve/q1/baseline/T1_1_result_baseline.csv",
      "required_columns": ["x", "actual", "predicted"],
      "recommended_chart": "actual_vs_predicted",
      "purpose": "展示实际值与基线预测值的偏差",
      "argument_role": "支持基线可靠性和偏差边界结论",
      "core_claim": "基线预测能跟随总体趋势，但在峰值附近存在系统性偏差。",
      "evidence_role": "validation",
      "data_semantics": {
        "observation_unit": "测试样本",
        "structure": "prediction",
        "x_field": "x",
        "y_fields": ["actual", "predicted"],
        "comparison_design": "none"
      },
      "width_hint": "wide",
      "comparison_scope": ["baseline"],
      "required": true,
      "output_dir": "plot/baseline/q1",
      "naming": {
        "subject": "实际值与基线预测值",
        "relation": "在测试样本上的一致性比较",
        "core_metric": "预测值",
        "caption": "实际值与基线预测值在测试样本上的一致性比较",
        "file_slug": "实际值与基线预测一致性"
      },
      "suggested_file": "F1_1_实际值与基线预测一致性_baseline.png"
    }
  ]
}
```

### 竞赛论文终稿可选字段

### 语义图题与命名字段（1.1 必填）

- `chart_id`：稳定图表身份；同一论证对象的基线与终稿必须相同。
- `naming.subject`、`naming.relation`、`naming.core_metric`：分别表示研究对象/影响因素、作用关系/分析目的、核心指标。
- `naming.caption`：正式论文图题，必须包含前三项；不写柱状图、折线图、热力图等实现方式。
- `naming.file_slug`：简短文件语义名。基线文件为 `chart_id_file_slug_baseline.png`，终稿为 `chart_id_file_slug.png`。
- `recommended_chart` 和 manifest 的 `type`：仅用于选图和实现，不得替代正式图题。

- `core_claim`：该图必须支持的一句结论；先写结论再选图型。
- `evidence_role`：`overview`、`comparison`、`relationship`、`validation` 或 `sensitivity`。
- `data_semantics`：可选描述观测单位、数据结构、x/y/分组/ID/不确定性字段和独立或配对设计；字段名必须存在于 CSV。它是选图的语义来源，CSV 自动画像只用于核对，不从列名推断因果含义。
- `panel_plan`：仅复合图使用；每项包含小写 `label` 和该 panel 独有的 `question`，不得把同一数据换图重复展示。
- `width_hint`：`half`、`wide`、`full`，表示最终单栏论文中的插图宽度，不是期刊双栏规格。
- `vector_export`：仅关键终稿图可设为 `true`，额外导出同名 PDF；默认 PNG + FIG，不默认 SVG。

## 校验命令

```powershell
python 03model-solve/scripts/validate_workflow_contracts.py status solve/workflow_status.json
python 03model-solve/scripts/validate_workflow_contracts.py artifacts solve/artifacts_manifest.json
python 03model-solve/scripts/validate_workflow_contracts.py plot solve/plot_tasks_baseline.json
python 03model-solve/scripts/validate_workflow_contracts.py all .
python 05paper-write/scripts/validate_paper_plan.py <项目根目录> write/paper_plan.json
```

技能目录不在项目内时，使用脚本绝对路径；必要时添加 `--project-root <项目根目录>`。绘图完成后使用 `plot ... --require-outputs` 检查必需 PNG 是否登记。

## 状态转换

```text
ready → data_running
data_running → baseline_running | paused
baseline_running → baseline_review | paused
baseline_review → main_running | baseline_running | solve_complete | paused
main_running → main_review | paused
main_review → solve_complete | main_running | paused
paused → ready | data_running | baseline_running | baseline_review | main_running | main_review
solve_complete → solve_complete
```

`transition_history` 的最后一项必须与当前 `stage` 一致。除初始化外，每次状态变化都追加记录。

## Schema v1.1 新增字段

### workflow_status 新增

| 字段 | 类型 | 说明 |
|------|------|------|
| `solution_basis` | enum or null | 最终采用方案：`full_main`（完整主方案）、`baseline_refined`（基线局部精修）、`baseline_only`（仅基线） |
| `decision_domain_audit` | object | 决策域审计结果：`audit_passed`、`fixed_by_inheritance`（被基线固定的项）、`reopened_for_main`（主方案重新开放的项）、`violations` |
| `optimality_classification` | enum or null | 最优性分类：`global_optimum`（全局最优）、`gap_bounded`（给定间隙内最优）、`multi_start_best`（多次独立运行最优）、`single_run_best`（单次运行最优）、`local_refinement`（局部改良） |
| `smoke_test` | object | 冒烟测试结果：`passed`、`artifact_id`、`failed_checks` |
| `initialization_runs` | array | 初始化运行记录：每项含 `init_type`（independent_random / structured / baseline_seed）、`run_count`、`best_objective` |
| `last_decision` | object or null | 现在可以是对象 `{code, label_zh, at}`，记录中文用户选项 |

### artifacts_manifest 新增

| 新增 kind | 说明 |
|-----------|------|
| `checkpoint` | 长时间运行的检查点文件，位于 `solve/qX/process/checkpoints/`，phase 为 `main` |
| `smoke_test` | 冒烟测试输出，位于 `solve/qX/process/`，phase 为 `main` |

新增字段 `role`：`pipeline`（管线产物，下游自动消费）或 `deliverable`（人工交付物）。

### paper_plan 新增

| 字段 | 类型 | 说明 |
|------|------|------|
| `metadata.solve_scope` | enum | 求解范围：`full_domain_independent`（完整决策域独立求解）、`baseline_local_refinement`（基线局部精修）、`baseline_only`（仅基线） |
| `metadata.solution_basis` | enum | 最终采用方案：`full_main`、`baseline_refined`、`baseline_only` |
| `metadata.optimality_classification` | enum | 最优性分类：`global_optimum`、`gap_bounded`、`multi_start_best`、`single_run_best`、`local_refinement`、`not_applicable`（仅 baseline_only 时使用） |
| `metadata.global_optimum_proven` | boolean | 是否已证明全局最优 |
| `chapters[].solution_basis` | enum | 可选，P2 章可独立标注：`full_main` → 标题"模型的建立与求解"；`baseline_refined` → 标题"模型的改进尝试" |

## 中文动作名称映射表

内部程序使用 `code` 存储，所有用户界面使用 `label_zh` + 后果说明。

### 基线验收后用户选项

| code | label_zh | 后果说明 |
|------|----------|----------|
| `main` | 进入主方案完整求解 | 根据主方案模型重新建立完整变量、目标和约束，并在完整决策域内求解。 |
| `plot_baseline` | 绘制基线方案结果图 | 保持基线验收状态，生成基线图后再决定后续路线。 |
| `revise_baseline` | 修改并重新求解基线方案 | 修改基线后重跑受影响问题。 |
| `accept_baseline_as_final` | 接受基线并完成求解 | 将基线确定为最终方案；状态转入 `solve_complete`，写入 `solution_basis: baseline_only`。适用于基线已充分验证或剩余时间不足。 |
| `pause` | 暂停工作流并保留当前进度 | 保存状态和已有产物，等待后续恢复。 |

### 主方案验收后用户选项

| code | label_zh | 后果说明 |
|------|----------|----------|
| `accept` | 接受主方案并完成求解阶段 | 确认当前主方案、基线对比和检验结果。 |
| `supplement_test` | 补充模型检验 | 保留主方案，增加稳定性、敏感性或边界情形检验。 |
| `revise_main` | 修改并重新求解主方案 | 修改主方案模型、算法或参数，重跑受影响部分。 |
| `pause` | 暂停工作流并保留当前进度 | 保存当前结果，暂不进入下一阶段。 |

### 主方案受阻时用户选项（名称不可变）

| 序号 | code | label_zh | 后果说明 |
|------|------|----------|----------|
| 1 | `retry_main` | 重新执行主方案完整求解 | 不改变已确认模型；调整初始化、运行参数、迭代预算或容差后，在完整决策域内重新求解（状态回到 `main_running`）。不得自动缩小搜索空间。 |
| 2 | `simplify_main` | 简化主方案模型后重新求解 | 状态转入 `paused`；返回分析阶段，删除或放宽导致求解困难的非核心机制；更新 `02_求解规格.md` 并重新通过门禁后，再执行完整求解。 |
| 3 | `downgrade_to_refined` | 降级为基线方案并进行局部精修 | 状态转入 `solve_complete`；经用户明确确认后，不再声称完成完整主方案；以基线为主体进行有限改良，并标注为基线局部精修结果。写入 `solution_basis: baseline_refined`、`optimality_classification: local_refinement`。 |
| 4 | `fallback_to_baseline` | 回退并采用基线方案 | 状态转入 `solve_complete`；放弃当前主方案作为正式结果；保留失败记录供复盘，后续绘图和写作基于基线方案。写入 `solution_basis: baseline_only`。 |
| 5 | `pause` | 暂停工作流并保留当前进度 | 状态转入 `paused`；保存日志、检查点和已有产物，不自动选择其他路线。 |

### 最终采用方案中文显示名

| code | label_zh | 含义 |
|------|----------|------|
| `full_main` | 完整主方案 | 主方案通过完整决策域审计并独立求解。 |
| `baseline_refined` | 基线局部精修方案 | 已经用户确认降级；结果只代表基线附近的有限改良。 |
| `baseline_only` | 基线方案 | 主方案未采用，正式结果为已验收基线。 |

## 输入失效

| 变化来源 | 标记 stale 的范围 |
|----------|------------------|
| 求解规格 | 全部问题及检验 |
| 原始附件数据 | 数据准备、全部问题及检验 |
| 数据清洗代码 | 处理数据、全部问题及检验 |
| QX 基线代码或结果 | QX 及依赖它的后续问题、主方案和检验 |
| QX 主方案代码或结果 | QX 主方案及对应检验 |
| 绘图文件 | 不影响求解状态，仅更新绘图产物 |

## 兼容投影元信息

兼容 Markdown 文件顶部使用：

```yaml
---
generated_projection: true
source_file: analysis/02_求解规格.md
source_sha256: "64位SHA-256"
generated_at: "ISO-8601时间"
manual_edit: forbidden
---
```

校验发现 `source_sha256` 与源文件不一致时，兼容投影必须重新生成。
