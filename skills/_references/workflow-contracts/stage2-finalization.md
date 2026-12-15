# 阶段二收尾规范

本规范不是独立 Skill。阶段二的分析、求解和必需绘图完成后，按本文完成阶段二到阶段三的唯一正式交接。不得由 05paper-write 自行补造交接事实。

## 目录

1. 触发条件
2. 完成条件
3. 生成阶段二交接
4. 更新全局阶段状态
5. 登记与校验
6. 人工确认
7. 阶段二 checkpoint

## 1. 触发条件

仅在求解出口经用户确认后执行（`solve/workflow_status.json.stage == "solve_complete"`，`solution_basis` 已设置）：

- `full_main` / `baseline_refined`：主方案或精修完成，`main_review` 中用户选择 `accept`；
- `baseline_only`：基线路由中用户选择"接受基线并完成求解"（`accept_baseline_as_final`），基线适用检验已完成。

阶段二包括 `02contest-analysis → 03model-solve → 04sci-plot → 04mind-plot`。其中绘图按任务清单和用户要求执行；未要求的思路图不得被伪装成缺失产物。

## 2. 完成条件

任何一项不满足都停止并报告，不写交接文件和阶段状态：

- [ ] `solve/workflow_status.json.stage == "solve_complete"`；
- [ ] `solution_basis` 已设置；
- [ ] `solve/artifacts_manifest.json` 中所有 `current` 产物存在且 SHA-256 一致；
- [ ] 所有 `required=true` 的科研图已生成，且对应 `charts_manifest.json` 通过 Schema；
- [ ] `solve/01_基线验收摘要.md` 存在；
- [ ] 采用主方案时，`solve/02_主方案验收摘要.md` 存在；
- [ ] `solve/test/模型检验结果.md` 存在；
- [ ] 若已执行 04mind-plot，对应的 `Mind/planning/mind_manifest.json` 或 `Mind/outcome/mind_manifest.json` 通过契约校验；
- [ ] 完整工作流契约校验在写入前通过。

写入前校验：

```powershell
python <共享skill根>/03model-solve/scripts/validate_workflow_contracts.py stage2-finalize <项目根目录>
```

（阶段二收尾走严格 `stage2-finalize` 配置，而非宽松的 `all`；要求求解出口、检验、正式模式必需图表与交接前置全部满足。）

## 3. 生成阶段二交接（指针合同）

阶段二→三交接是一份**指针合同**，由 `finalize_stage2.py prepare` 从权威文件确定性生成，禁止从论文草稿反推结果、禁止补造数值。合同结构由 `_references/workflow-contracts/stage2_handoff.schema.json` 约束：

- **JSON 为机器事实源**：`handoff/stage2_to_stage3.json`。机器可读证据内联（`claims[]`/`plots[]`/`tests[]`/`interfaces[]`/`stage_state`/`counts`），纯 Markdown 内容（每问方案/核心结果/未改善指标/局限/检验叙述）以 `sources[]` 指针承载——每条为 `{purpose, path, sha256}`，指向权威文件并携带实算 SHA-256。
- **Markdown 仅作人工投影**：`handoff/stage2_to_stage3.md` 由 JSON 渲染，供人阅读；机器读取一律以 JSON 为准。MD 投影不单独登记。

合同字段来源：

- `stage_state` ← `solve/workflow_status.json`（`solution_basis`/`optimality_classification`/`decision_domain_audit`/`smoke_test`）+ `analysis/02_求解规格.md` §最优性说明（`optimality_boundary.allowed_phrasings`/`banned_phrasings`）；
- `claims[]`/`plots[]` ← `plot/**/charts_manifest.json`（`core_claim`/`evidence_role`/`argument_role`/`asset_id`）+ `solve/artifacts_manifest.json`；
- `tests[]` ← `workflow_status.smoke_test` + `solve/qX/process/problemX_main_smoke_test.json`；检验叙述以 `sources[]` 指针指向 `solve/test/模型检验结果.md`；
- `interfaces[]` ← `analysis/02_求解规格.md` 末尾 `paper_preparation:` YAML 块的 `question_interfaces[]`（块缺失则 `interfaces: []`，跨问信息退化为 `sources[]` 指针）；
- `sources[]` ← `solve/01_基线验收摘要.md`、`solve/02_主方案验收摘要.md`（如存在）、`solve/qX/问题X*结果.md`、`analysis/03_知识库参考与继承.md` 等，每条带权威路径 + SHA-256。

消费者约束：05paper-write 及任何下游在读取上述纯 Markdown 权威文件前，必须先读 JSON 合同并核验 `sources[]` 中对应文件的 SHA-256 与磁盘实算一致；不一致即 BLOCK，不得回退到散落产物或自行推断。

交接写入后，在 `solve/artifacts_manifest.json` 中以稳定 ID `HANDOFF_STAGE2_TO_STAGE3` 登记为：

- `kind: report`
- `phase: main`
- `problem: GLOBAL`
- `path: handoff/stage2_to_stage3.json`
- `producer: stage2-finalization`
- `status: current`
- `role: pipeline`

若稳定 ID 已存在且哈希改变，先将旧记录复制为 `HANDOFF_STAGE2_TO_STAGE3_HISTORY_<旧哈希前12位>` 并标记 `stale`，再更新稳定记录；不得保留两个同 ID 条目。

## 4. 更新全局阶段状态

阶段二收尾由 `finalize_stage2.py` 的 `prepare`/`confirm` 两个不可合并动作驱动（自包含：内置原子写入与 `GLOBAL_STAGE_STATUS` 登记，机制与 `transition_global_stage.py` 同套契约）。**人工确认前不进入阶段三，`current_stage` 保持 `stage2`。**

### 4.1 prepare（生成交接，stage2=review）

```powershell
python <共享skill根>/_references/workflow-contracts/finalize_stage2.py prepare <项目根目录> --expected-spec-sha256 <SHA256>
```

`--expected-spec-sha256` 为必填，取自求解开始时的规格冻结值；prepare 内部做三方核对：`analysis/02_求解规格.md` 当前实算哈希 == `--expected-spec-sha256` == `artifacts_manifest.json` current 记录哈希，任一缺失或不一致即拒绝。

固定顺序：

```text
严格前置校验（validate_workflow_contracts.py stage2-finalize：非空摘要/检验/plot_tasks、Schema、manifest current 哈希一致性等）
→ 三方核对规格哈希（当前实算 == expected == manifest current）
→ 原子生成 handoff/stage2_to_stage3.json（指针合同）并渲染 handoff/stage2_to_stage3.md（人工投影）
→ 登记 HANDOFF_STAGE2_TO_STAGE3（旧版归档为 _HISTORY_）
→ stage2.status=review（current_stage 仍为 stage2）
→ 推导并写入稳定 active_mode（baseline/outcome）
→ 登记 GLOBAL_STAGE_STATUS
→ 输出计数摘要（核心声明数/图表资产数/未改善指标数/局限条数/接口数/检验数）与 handoff SHA-256
→ 停止
```

`active_mode` 只按 `solution_basis` 推导：

- `full_main`、`baseline_refined` → `outcome`
- `baseline_only` → `baseline`

### 4.2 confirm（人工确认，stage2=passed）

```powershell
python <共享skill根>/_references/workflow-contracts/finalize_stage2.py confirm <项目根目录> --expected-handoff-sha256 <SHA256> --expected-spec-sha256 <SHA256> --confirmed-by <确认人> --confirmed-at <时间>
```

固定顺序：

```text
严格前置校验（与 prepare 同一验证器，二次复验非空摘要/检验/plot_tasks、Schema、manifest current 哈希）
→ 三方核对规格哈希（当前实算 == expected == manifest current）
→ 核对 expected handoff SHA-256 与磁盘实算一致
→ 复核 active_mode 与 solution_basis 映射一致
→ stage2.status=passed
→ stage3.status=pending
→ current_stage 保持 stage2
→ 登记 GLOBAL_STAGE_STATUS
→ 停止，不调用 05
```

`confirm` 要求 `active_mode` 已稳定（非 `undetermined`），且携带显式 `--confirmed-by`/`--confirmed-at`。**AI 不得自行 confirm。**

### 4.3 进入阶段三

`confirm` 后 `current_stage` 仍为 `stage2`、`stage3=pending`。只有用户显式调用 `05paper-write`，且通过 `stage3-start` 严格校验（WP-2）后，才由 `transition_global_stage.py start-stage3` 切换到 `current_stage=stage3`、`stage3=running`。

## 5. 登记与校验

状态登记统一由 `transition_global_stage.py`/`finalize_stage2.py` 自动完成（生产者固定为 `stage2-finalization`），不要求 Agent 手工执行 `register_global_stage_status.py`。严格校验在 WP-2 提供 `stage2-finalize` 配置：

```powershell
python <共享skill根>/03model-solve/scripts/validate_workflow_contracts.py stage2-finalize <项目根目录>
```

状态登记或严格校验失败时，不得宣告阶段二完成，不得启动 05paper-write。保留现场并报告失败步骤。

## 6. 人工确认

`prepare` 后输出采用模式、主方案验收状态、核心声明数、图表资产数、未改善指标数、局限条数、接口数与检验数，并给出交接文件路径与 handoff SHA-256。人工确认通过后，用户显式执行 `confirm`（携带该 SHA-256 与规格 SHA-256）。**人工确认前不进入阶段三；确认后也不自动启动 05。**

## 7. 阶段二 checkpoint

阶段二尚未满足收尾条件但需要跨对话续作时，写入 `handoff/stage2_checkpoint.md`，至少记录：

- 当前求解状态；
- 已完成求解与检验；
- 下一步任务；
- 当前权威文件；
- 已放弃且不得重新引入的旧方案。

checkpoint 仅用于同阶段续作，不改变 `workflow/stage_status.json.current_stage`。
