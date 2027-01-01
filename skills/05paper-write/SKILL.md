---
name: 05paper-write
description: >
  数学建模竞赛论文写作工作流。将已确认的模型、求解结果和图表证据写成完整、
  连贯、可编译的数学建模竞赛论文。负责论文规划、证据组织、完整正文写作和
  LaTeX 源文件生成。不做编译验收，不做最终语言润色。
---

# 论文写作工作流

## 定位

> 本 Skill 是论文主笔。它必须将已确认的模型、真实求解结果、检验结果和图表证据写成完整、连贯、可编译的数学建模竞赛论文。论文框架只是内部步骤，不能以 JSON、Markdown 提纲、章节标题或简短字段代替正文。

负责：

- 论文叙事主线与章节规划；
- claim—evidence 证据映射与 `paper_plan.json` 合同；
- 摘要、问题重述、问题分析、假设、符号说明；
- 每问的完整模型、求解、结果、比较、检验与小结；
- 公式上下文、图表论证与跨问衔接；
- `main.tex`、`sections/*.tex`、参考文献入口及内容审查报告。

不负责：

- 修改上游模型、公式、数值、CSV 或图表；
- 虚构结果、来源或参考文献；
- LaTeX 编译、宏包冲突和纯版面问题修复；
- 最终语言润色（那是 07 的职责）。

## 强制参考

本 Skill 不包含完整写作规范。以下文件是强制执行参考，不得跳过：

| 步骤 | 必须完整读取 | 内容 |
|------|-------------|------|
| 阶段校验前 | `../_references/workflow-contracts/stage2-finalization.md` | 阶段二完成条件、交接登记、状态哈希和失败边界 |
| 完整正文写作前 | `../_references/writing/paper-writing/writing-rules.md` §1–§7 | 反提纲规则、公式五段式、图表闭环、归因措辞、逐问直接回答、关键假设后验、内容门禁 |
| 生成 LaTeX 源文件前 | `../_references/writing/paper-writing/writing-rules.md` §8 | LaTeX 源码生成规范 |

不得仅依据本 SKILL.md 中的摘要规则完成写作。

## 必读输入

- `workflow/stage_status.json`（确认 `stage2.status = passed`，从中读取 `active_mode` 确定写作模式）；
- `handoff/stage2_to_stage3.json`（指针合同，机器事实源——`claims[]`/`plots[]`/`tests[]`/`interfaces[]`/`stage_state`/`counts` 内联，纯 Markdown 内容以 `sources[]` 指针指向权威文件；优先于遍历散落产物）；
- `select/02_选题路线与决策.md`（主选题状态必须为已确认）；
- `analysis/02_求解规格.md`（数学事实、声明边界、paper_preparation、各问建模规格）；
- `analysis/01_题目分析与建模路线.md`（全文叙事、推进逻辑、风险与兜底）；
- `analysis/03_知识库参考与继承.md`（写作/验证/解释结构）；
- 如需补查，只按[检索指南](../_references/vault/vault-knowledge-guide.md)使用 `--round 3 --track writing_structure`。人工确认后才可借鉴写作结构，保留原求解结论，正文不附内部路径。
- `solve/workflow_status.json`（读取 `solution_basis`、`optimality_classification`、`decision_domain_audit` 以写入 paper_plan 的 metadata）；
- 当前模式全部 `charts_manifest.json`、CSV、结果报告与 `solve/artifacts_manifest.json`；
- `templates/latex/main.tex`（**强制** LaTeX 模板——导言区、章节结构、排版样式均由此模板定义，不得自行重写）；
- `../_references/paper-contracts/paper_plan.schema.json`；
- 可选读取 `Mind/planning/mind_manifest.json` 和当前实际模式的 `Mind/outcome/mind_manifest.json`；
- 返修时读取 `write/REVISION_REQUEST.json`。

## 输出目录

```text
write/
├── paper_plan.json                   # 结构、证据与声明合同（v2.0，不含正文）
├── 01_论文写作方案.md                 # paper_plan.json 的人工审阅投影
├── main.tex                          # LaTeX 入口（文档类、宏包、\input{}）
├── sections/
│   ├── 01_abstract.tex
│   ├── 02_restatement.tex
│   ├── 03_analysis.tex
│   ├── 04_assumptions.tex
│   ├── 05_symbols.tex
│   ├── 06_preparation.tex            # 条件生成（仅 preparation.chapter_enabled=true）
│   ├── 07_problem1.tex
│   ├── 08_problem2.tex
│   ├── ...
│   ├── validation.tex
│   └── evaluation.tex
├── references.bib
├── CONTENT_REVIEW.md
└── history/
    ├── draft_v1/
    ├── draft_v2/
    └── draft_v3/
```

`01_论文写作方案.md` 是 `paper_plan.json` 的人工审阅投影，不是正文替代品。

---

## Step 0：阶段校验与证据入口

1. **启动门禁（stage3-start）**：读取 `workflow/stage_status.json`，确认 `current_stage == "stage2"` 且 `stage2.status == "passed"`（阶段二已人工确认但尚未启动写作）。
   - 若 `stage_status.json` 不存在：**BLOCK**。该项目未走 01 初始化与 `start-stage2` 流程，**不得以散落产物为素材**；提示用户先完成 01→start-stage2，再重新执行阶段二收尾（`stage2-finalization`）后回到本步。
   - 若文件存在：运行 `stage3-start` 严格校验，确认人工确认后的阶段二状态、handoff、`GLOBAL_STAGE_STATUS` 登记和哈希全部有效；失败则停止，不得由 05 修复阶段二登记。

   ```powershell
   python <共享skill根>/03model-solve/scripts/validate_workflow_contracts.py stage3-start <项目根目录>
   ```

   `stage3-start` 不接受 `active_mode=undetermined`，也不接受 `solution_basis` 与 `active_mode` 映射不一致。

2. **切换到 stage3**：`stage3-start` 通过后，才由用户显式调用 `transition_global_stage.py start-stage3` 切换到 `current_stage=stage3`、`stage3=running`：

   ```powershell
   python <共享skill根>/_references/workflow-contracts/transition_global_stage.py <项目根目录> start-stage3
   ```

   未通过 `stage3-start` 门禁时 `start-stage3` 会被拒绝。切换成功后继续 Step 1。**05 不手工拼写 `stage_status.json`。**

3. 读取 `handoff/stage2_to_stage3.json`（指针合同），建立证据全景：
   - `stage_state.optimality_boundary`：允许/禁止的结果表述，决定论文中可以写什么、不能写什么；
   - `claims[]`：核心声明、证据角色与论证角色；
   - `plots[]`：图表资产清单、论证角色与 SHA-256；
   - `tests[]`、`interfaces[]`、`counts`：检验结论、跨问接口与数量摘要；
   - 每问最终采用方案、核心结果、未改善指标与局限不在 JSON 内联，以 `sources[]` 指针指向权威 Markdown 文件——**使用前必须对每条 `sources[]` 实算 `SHA-256(文件)` 并与指针哈希比对，全部一致才可读取**；任一不一致即视为证据被篡改，停止并重新执行阶段二收尾，不得回退到散落产物或自行推断。
   - 若 `stage_status.json` 引用了交接文件但文件不存在、未登记为 `HANDOFF_STAGE2_TO_STAGE3`、schema 校验失败或哈希不一致：停止并要求重新执行阶段二收尾；不得回退到散落产物。
4. 从 `stage_status.json` 的 `active_mode` 确定写作模式：`outcome` → 终稿，`baseline` → 基线初稿。

本 Skill 修改 `workflow/stage_status.json` 一律通过 `transition_global_stage.py`/`finalize_stage2.py` 完成（自动登记 `GLOBAL_STAGE_STATUS`），**禁止手工修改 JSON 或单独调用 `register_global_stage_status.py`**。登记失败时不得宣告写作阶段完成；不得用阶段二交接脚本刷新哈希。

此后 Step 2 建立证据账本时，优先从 `stage2_to_stage3.json` 的 `claims[]`/`plots[]` 提取，而非从散落 CSV 和结果报告自行推断。

---

## Step 1：确定写作模式

写作模式 = Step 0 中 `stage_status.json` 的 `active_mode`：`outcome` → 终稿，`baseline` → 基线初稿。`stage3-start` 门禁已拒绝 `active_mode=undetermined` 且已校验 `solution_basis` 与 `active_mode` 映射一致，此处**不存在回退到上游求解状态的分支**；若读到 `undetermined`，停止并重新执行阶段二收尾，不得按散落产物自行推断模式。

- 基线初稿只能使用 baseline 与 shared 资产，不得引用 outcome 专属资产
- 终稿可使用 baseline、outcome 和 shared 全部资产
- 该步骤完成后不暂停

---

## Step 2：建立证据账本

对每条核心 claim 建立内部映射：

| claim_id | 允许结论 | 强度边界 | 数值来源（CSV） | 图表来源 | 检验证据 | 对应章节 |

账本同时登记写作完整性记录（不写入论文正文）：

- 问题—答案—证据—边界矩阵（每问直接答案载体，见 writing-rules §1.3）；
- 符号接口冻结表（复用接口不得改名，见 writing-rules §8.3 与 §5）；
- 关键假设依据/后验登记（见 writing-rules §1.5）；
- 基线—候选—主方案对比记录（见 writing-rules §4.1）；
- 模型—代码—结果三方一致性审计记录（见 writing-rules §7.2）。

- 没有证据的结论不得通过写作补造
- "全局最优""显著优于""因果归因"等措辞必须匹配求解证据（见 `../_references/writing/paper-writing/writing-rules.md` §4.2）

---

## Step 3：生成 paper_plan.json

生成 v2.0 结构合同。确定：

- 论文叙事主线；
- 章节顺序和每章目标（`writing_contract.chapter_goal`）；
- 核心 claim、公式、图表和检验资产；
- 基线—主方案比较边界；
- 跨问数据或模型接口（`question_interfaces`）；
- 是否需要"模型的准备"章节（`preparation.chapter_enabled`）；
- 每章的 `required_claims`、`required_assets`、`required_formulas`、`required_narrative_elements`。

校验 paper_plan.json 通过 `validate_paper_plan.py`。

生成人工审阅投影 `write/01_论文写作方案.md`：

```powershell
python scripts/render_paper_plan_summary.py <项目根目录> <write/paper_plan.json>
```

**此步骤完成后不暂停，立即进入 Step 4。**

---

## Step 4：完整正文写作

1. **强制读取** `../_references/writing/paper-writing/writing-rules.md` §1–§6。
2. 按 §1.1 反提纲规则和 §1.2 叙事要求，逐问完成正文。
3. 核心公式按 §2.1 五段式展开（引入→公式→符号解释→含义→用途）。
4. 入文图表按 §3.1 闭环完整（引导→图表→观察→解释→结论）。
5. 结果分析按 §3.2 要求，每条至少覆盖 3 项（数值变化/可能机制/代价/稳定性/实际意义）。
6. 基线与主方案比较按 §4.1 同口径；归因措辞按 §4.3 C0-C3 禁区。
7. 跨问衔接按 §5 规则，每问章首写明继承和新增。
8. 每写完一问立即检查是否仍为泛化内容（§1.1 反提纲测试）。

建议写作顺序：

```text
全局章节（重述、分析、假设、符号、条件性准备章）
→ 问题一至问题 N
→ 模型检验与模型评价
→ 摘要（最后写，按 §6 规则）
```

---

## Step 5：内容门禁

按 `../_references/writing/paper-writing/writing-rules.md` §7 的 15 项门禁表逐项自检。生成 `CONTENT_REVIEW.md`，每项标注 `通过` 或 `阻塞` 及具体位置。

任一项不通过，05 不得交给 06。全部通过后进入 Step 6。

---

## Step 6：生成 LaTeX 源文件

### 6.0 强制模板

**必须使用** `templates/latex/main.tex` 作为 LaTeX 入口模板。该模板提供了：

- 符合竞赛规范的完整导言区（ctexart 文档类、页面布局、中英文字体、数学宏包、图表浮动体、标题格式、页眉页脚）
- 固定的章节结构（重述→分析→假设→符号→准备→各问→检验→评价→参考文献→附录）
- 统一的排版样式（1.5 倍行距、段首缩进、黑体标题、三线表、页码格式）

**执行方式**：用 `render_main_tex.py` 从 `paper_plan.json` 生成 `write/main.tex`（模板是入口骨架，脚本按 `question_count` 和 `preparation.chapter_enabled` 填充允许的 `\input` 列表），再按 §6.1 将内容写入 `sections/*.tex`。不得自行重写导言区、改变章节顺序或替换文档类。

```powershell
python scripts/render_main_tex.py <项目根目录> <write/paper_plan.json>
```

同时用 `render_paper_plan_summary.py` 生成人工审阅投影 `write/01_论文写作方案.md`：

```powershell
python scripts/render_paper_plan_summary.py <项目根目录> <write/paper_plan.json>
```

`main.tex` 通过 `\bibliographystyle{unsrt}` + `\bibliography{references}` 接入 `references.bib`，由 06 编译时按"有引用则 XeLaTeX → BibTeX → XeLaTeX ×2"流程驱动。

### 6.1 内容填充

1. **强制读取** `../_references/writing/paper-writing/writing-rules.md` §8。
2. 按 §8.1 分工：`main.tex` 保持模板导言区和 `\input{}` 结构不变，内容写入 `sections/*.tex`。
3. 按 §8.2 命名章节文件。
4. 公式/表格/图片按 §8.3 规范。
5. 图表路径按 §8.4 规则。
6. 各章节内容按 §8.5 边界约束。
7. 按 §8.6 检查无内部路径、JSON 字段、工作流状态泄露。
8. 按 §8.7 确认最低完整性——所有 `\input{}`、`\includegraphics`、`\ref`、`\cite` 目标存在。

### 6.2 正文排版禁止项

以下行为在正文写作中**严格禁止**：

**禁止模板提示语残留**：模板中的 `（1）`、`（2）`、`（3）` 等编号占位符必须替换为实际内容或删除，不得以任何形式出现在终稿中。

**禁止分点符号**：正文一律使用自然段落叙述。不得使用 `1.`、`2.`、`3.` 等编号列表或 `●`、`○` 等符号分点。例外：模型假设的 `\begin{enumerate}` 编号列表、模型评价的优缺点列举、以及代码/算法步骤的编号行属于合理使用。

**禁止正文加粗**：`\textbf{}` 仅允许在两处使用——问题分析中的"`\textbf{对问题X的分析：}`"和问题重述中的"`\textbf{问题N：}`"。建模、求解、结果分析、检验、评价章节的正文均不得使用 `\textbf{}`。

05 生成的是可编译初稿，不负责实际编译验证（那是 06 的职责）。

### 6.3 数学表达完整性与推导规范

**12 项核心规则：**

1. 每问必须覆盖其任务类型要求的关键数学对象（优化类三要素、评价类完整公式链等）。
2. 核心模型从基本定义、一般形式或上游冻结公式推进到题目特定最终可计算形式。
3. 不得用泛化文字代替变量、目标、约束、权重、状态关系、损失函数或预测规则。
4. 凡改变模型语义、可行域、估计方法、计算形式或结论边界的步骤必须展开。
5. 简单移项、常数提取、机械展开和无语义变化的符号替换可以省略。
6. 每个核心公式必须有引入、符号解释、现实或数学含义及后续用途（五段式），且关键公式必须使用独立行 `equation` / `align` 环境，禁止用行内 `$...$` 显示。
7. 公式数量仅按 L1/L2/L3 分级（定义见 `../_references/writing/paper-writing/writing-rules.md` §2.3）作为规划参考和异常告警，不作为单一硬门禁。
8. 禁止人为拆分公式、重复公式或堆叠标准定义以满足数量。
9. 只为实际采用的方法写公式；不得默认使用特定方法组合。
10. 正文保留核心定义、关键推导和最终模型；附录不能代替正文独立成立。
11. 写作模块不得新增或修改上游未确认的模型事实。
12. 公式必须与代码、参数、CSV 和结果报告一致。

**公式数量异常处理（W 类软告警）：**

公式数量异常不直接阻塞，按以下流程处理：

```text
异常偏少 → 回查：是否用文字替代公式？是否缺少题目特定转换？
         是否缺少主方案增量？是否核心推导全部移入附录？
异常偏多 → 回查：是否拆分恒等变形？是否重复同一公式？
         是否展开无关算法？是否加入未实际使用的方法？
```

告警记录到 `CONTENT_REVIEW.md`，标记为 `warning`、`blocking: false`。仅当回查发现实际数学对象缺失或推导断裂时，升级为阻塞项。

---

## Step 7：版本归档

每次提交 06 或收到返修请求前，归档当前 `write/` 到 `write/history/draft_v{N}/`。保留完整的 `paper_plan.json`、`main.tex`、`sections/*.tex` 和 `CONTENT_REVIEW.md`。

旧产物在 `artifacts_manifest.json` 中标记为 `stale`，新版本登记为 `current`。

---

## 返修处理

收到 `write/REVISION_REQUEST.json` 后：

1. 只读取并处理 `issues[]` 中指定的问题；
2. **优先处理 `severity=high` 的 issue**（阻塞项，必须修改）；`severity=medium` 为建议项，05 自检门禁已覆盖其语义检查，可自愿处理（详见 06 的 severity 语义）；
3. 只修改 `allowed_scope` 范围内的章节或段落；
4. 修改前归档当前草稿（Step 7）；
5. 若改动影响 claim、公式或资产关系，同步更新 `paper_plan.json`；
6. 重新执行 Step 5 内容门禁并更新 `CONTENT_REVIEW.md`（15 项门禁仍全部严格自检，不因 06 分层而放松）；
7. 重新提交 06。

禁止为了修复一个图表解释段落而无控制地重写整篇论文。

---

## 完成条件

- `paper_plan.json` v2.0 合同通过 `validate_paper_plan.py`；
- `main.tex` 与全部章节 `sections/*.tex` 存在且非空；
- 每问完整回答题面（12 个功能节点全覆盖）；
- 核心公式具备完整上下文（五段式）；
- 所有入文图表具备论证闭环；
- 基线—主方案比较完整且同口径；
- claim 均有证据；
- 无占位内容；
- `CONTENT_REVIEW.md` 15 项全部通过。
- 若本轮修改过 `workflow/stage_status.json`，`GLOBAL_STAGE_STATUS` 的登记哈希与文件当前哈希一致。

完成后停止。不自动交给 06——由用户显式调用。
