---
name: 06paper-review
description: >
  数学建模竞赛论文编译与版面验收工作流。读取 05paper-write 生成的 LaTeX 正文，
  完成编译、技术修复、资产校验和视觉检查。不得从 paper_plan.json 重新生成
  或覆盖正文，不得改写科学含义。
---

# 论文编译与验收工作流

## 定位

> 本 Skill 是 LaTeX 编译与版面验收工程师。它读取 05 已生成的 LaTeX 正文并完成编译、技术修复和视觉检查；不得从 paper_plan.json 重新生成或覆盖正文，不得改写科学解释、模型含义、数值或结论。

负责：

- LaTeX 编译、引用解析和参考文献生成；
- 资产路径、图片插入、交叉引用、宏包与语法修复；
- 浮动体、表格、公式、分页、字体、行距等纯技术排版修复；
- PDF 渲染和逐页视觉验收；
- 按技术（A 类）、内容（B 类）、上游证据（C 类）三类问题生成报告与返工请求。

不负责：

- 从 JSON 重新生成整篇论文或覆盖 `sections/*.tex`；
- 改写科学解释、补写薄弱段落、添加图表解释或公式说明；
- 擅自改变 claim 的科学含义；
- 新增模型、公式、数值、图表或参考文献。

## 前置条件与输入

必须存在：

| 文件 | 来源 | 必须 | 用途 |
|------|------|------|------|
| `<共享skill根>/05paper-write/templates/latex/main.tex` | 05paper-write 模板 | ✅ | LaTeX 强制模板（导言区、章节结构、排版样式基准） |
| `workflow/stage_status.json` | 阶段二收尾 | ✅ | 确认 `stage2.status = passed` |
| `write/paper_plan.json` | 05paper-write | ✅ | 结构、资产和声明合同 |
| `write/main.tex` | 05paper-write | ✅ | LaTeX 入口 |
| `write/sections/*.tex` | 05paper-write | ✅ | 各章节正文 |
| `write/references.bib` | 05paper-write | ✅ | 参考文献 |
| `write/CONTENT_REVIEW.md` | 05paper-write | ✅ | 内容门禁状态 |
| 所有被引用的 PNG / CSV | 03/04 | ✅ | 图表和数据资产 |

前置条件：`workflow/stage_status.json` 满足 Step 0 定义的双场景之一——`(current_stage == "stage2" 且 stage2.status == "passed")`（阶段二确认后、05 启动前）或 `(current_stage == "stage3" 且 stage3.status == "running")`（05 已启动阶段三）；post-polish 模式下额外要求润色前 passed 报告与当前 TeX/PDF 哈希一致。05 内容门禁已通过（CONTENT_REVIEW.md 无阻塞项）、无占位符、资产存在。

## 输出

```text
write/
├── main.pdf
├── COMPILE_REPORT.json            # 机器事实源（compile_report.schema.json）
├── COMPILE_REPORT.md              # 人工投影（由 COMPILE_REPORT.json 渲染）
├── REVISION_REQUEST.json          # 条件生成（存在 severity=high 的 B 类问题时）
└── preview/
    └── page_*.png                 # PDF 逐页预览（供视觉检查）
```

---

## Step 0：阶段校验

读取 `workflow/stage_status.json`，确认阶段二已确认（`stage2.status == "passed"`），且处于合法运行场景：
- `(current_stage == "stage2" 且 stage2=passed)`：阶段二确认后、05 启动前，06 可对初稿编译；
- `(current_stage == "stage3" 且 stage3.status == "running")`：05 已启动阶段三，06 作为阶段三内部模块编译。
- 若 `stage_status.json` 不存在：**BLOCK**。该项目未走 01 初始化与 `start-stage2` 流程，**不得以散落产物为素材**；提示用户先完成 01→start-stage2，再重新执行阶段二收尾后回到本步。
- 若 `stage2.status != passed`：停止并报告"阶段二尚未确认，无法进入编译验收"。

**模式说明**：06 有两种验收模式，由调用参数区分：
- `pre-polish`（默认）：对 05 初稿编译与验收；通过后**保持 `stage3=running`**，不改变阶段状态。
- `post-polish`：仅在 07 应用润色后由用户显式调用（`06paper-review --mode post-polish`）。必须重新编译最终源码、核验资产并逐页视觉检查，输出 `COMPILE_REPORT.json`（机器事实源，按 `compile_report.schema.json`：`mode`/`status`/`source_tex_sha256`/`final_tex_sha256`/`pdf_sha256`/`visual_review_status`）与 `COMPILE_REPORT.md`（人工投影）。所有哈希均为当前文件实算 SHA-256。只有 post-polish passed 的当前报告才能触发 `stage3-review`。

06 编译通过不自动推进阶段状态；`stage3=review` 的唯一生产者是 post-polish 06 通过后执行的 `transition_global_stage.py stage3-review`，`stage3=passed` 由用户最终确认后执行 `stage3-accept`。

---

## Step 1：校验文件与资产

0. **模板合规检查**——确认 `main.tex` 基于强制模板 `<共享skill根>/05paper-write/templates/latex/main.tex`：
   - 文档类为 `ctexart`（`\documentclass[zihao=-4, a4paper]{ctexart}`）
   - 包含必需宏包：`geometry`、`setspace`、`fontspec`、`amsmath`、`amssymb`、`graphicx`、`booktabs`、`longtable`、`float`、`caption`、`fancyhdr`、`enumitem`、`titling`、`titlesec`
   - 章节顺序与模板一致（重述→分析→假设→符号→准备→各问→检验→评价→参考文献→附录）
   - 模板骨架无占位提示（`main.tex` 中的 `（1）`、`（2）`、`（3）` 等编号占位符须已替换或删除；正文内容中的占位符由 B 类 `template_placeholder` 检查，见 Step 6）
   任一不符 → 记录到 `COMPILE_REPORT.md`，标记为 `blocked`，返回 05。
1. 校验 `paper_plan.json` 通过 `validate_paper_plan.py`；
2. 确认 `main.tex` 中所有 `\input{}` 引用的章节文件存在且非空；
3. 确认所有 `\includegraphics` 引用的图片文件存在；
4. 确认 `references.bib` 存在；
5. 确认 `CONTENT_REVIEW.md` 无阻塞项。
6. **数学表达覆盖率检查**——根据 02 §1A 声明的任务类型（规划），按 `../_references/writing/paper-writing/writing-rules.md` §2.3 的题型规范核对正文是否覆盖必要数学对象：

**优化类**：决策变量及定义域 / 目标函数 / 全部硬约束 / 核心子模型 / 主方案增量 / 最终标准模型汇总 / 最优性表述与证据一致

**评价类**：评价对象与指标 / 指标方向和标准化 / 权重机制（完整推导链+中间结果） / 综合评价机制 / 排序或等级 / 稳健性检查

**分类/预测类**：观测单位和特征定义 / 实际使用的特征处理 / 模型完整数学形式 / 损失或目标 / 训练/估计 / 预测或分类规则 / 评价指标 / 验证设计（无数据泄漏）

**关系分析/机理分析类**：核心变量 / 基础关系 / 关键子模型 / 参数估计 / 必要时的模型联立 / 验证与结论边界

**混合类**：组合对应类型的检查项，不重复检查同一数学对象

```text
覆盖率不足 → 记录为 B 类问题（mathematical_expression_coverage_gap），写入 REVISION_REQUEST.json
覆盖率完整但公式数量偏少 → 按下方 W 类告警流程处理
```

任一项（1-5）不满足 → 返回 05。项 6 按上述分类处理。

---

## Step 2：XeLaTeX 编译

模板通过 `\bibliography{references}` 接入 `references.bib`。编译流程按引用情况分档。**编译目标由模式决定**：

- `pre-polish`（默认）：编译 `write/main.tex`（引用 `sections/*.tex`），输出 `write/main.pdf`；
- `post-polish`：编译 `write/main_polished.tex`（引用 `sections_polished/*.tex`），输出 `write/main_polished.pdf`。07 润色后必须先复制/确认 `main_polished.tex` 的 `\input` 指向 `sections_polished/`，06 才能正确编译。

```bash
# 编译目标文件（按模式选择）
TEXFILE=main.tex          # pre-polish
TEXFILE=main_polished.tex # post-polish

# 优先由 latexmk 统一驱动（若可用）
latexmk -xelatex -interaction=nonstopmode "$TEXFILE"

# 否则显式序列：
# 无引用：两遍 xelatex
xelatex -interaction=nonstopmode "$TEXFILE"
xelatex -interaction=nonstopmode "$TEXFILE"

# 有 biblatex：xelatex → biber → xelatex ×2
# 有传统 BibTeX：xelatex → bibtex → xelatex ×2
xelatex -interaction=nonstopmode "$TEXFILE"
bibtex "${TEXFILE%.tex}"
xelatex -interaction=nonstopmode "$TEXFILE"
xelatex -interaction=nonstopmode "$TEXFILE"
```

保证交叉引用、`\cite` 与 `\bibliography` 完整解析。post-polish 模式下记录 `source_tex_sha256`/`final_tex_sha256`/`pdf_sha256` 到 `COMPILE_REPORT.json`（当前文件实算 SHA-256）。

---

## Step 3：自动修复 A 类问题（技术排版）

以下问题 06 可自行修复，最多自动重试 3 次：

- LaTeX 语法错误（缺失括号、环境未闭合等）；
- 宏包缺失或冲突（补充或调整 `\usepackage`）；
- 图片路径错误（修正相对路径）；
- `\ref` 引用未定义（检查标签拼写）；
- 表格越界（调整列宽，见 `../_references/writing/paper-writing/writing-rules.md` §8.3）；
- 公式换行不当（添加 `aligned` 或断行）；
- 浮动体位置异常（调整 `[htbp]` 参数）；
- 字体或字符缺失；
- 页边距或行距异常。

每次修复后重新编译。自动重试 3 次后仍有 Error → 记录到 COMPILE_REPORT 并标记为 `blocked`。

## Step 4：再次编译与引用解析

确认：
- 无未解析的 `\ref` 引用；
- 无未解析的 `\cite` 引用；
- 无 `Overfull hbox` 严重越界（按 `../_references/writing/paper-writing/writing-rules.md` §8.3 列宽公式检查）；
- 无 `\bottomrule` 违规（可运行 `lint_longtable.py` 检查）。

---

## Step 5：PDF 逐页视觉检查

两种模式共用同一标准。编译成功仅表示生成 PDF。无可用渲染方式、页数不全或尚未逐页复核时，记录 status=blocked、visual_review_status=not_run。已复核发现未解决的版面问题时记录 blocked 和 failed。修复后从最新 PDF 重新渲染并复核所有页。仅零编译错误、资产校验通过、视觉复核 passed 且无阻断或 high 问题时才允许 passed。缺失产物时只在 COMPILE_REPORT.md 记录阻断及原因，禁止伪造哈希或沿用旧通过报告。

使用 `pdftoppm` 或等效工具渲染 PDF 为逐页 PNG，检查：

- 无空白页；
- 无文字裁切或越界；
- 图表完整、清晰、无遮挡；
- 中文字符正常渲染无乱码；
- 标题层次、字体、行距一致；
- 页码连续且正确；
- 摘要页数为 1 页。

---

## Step 6：问题分类（A / B / C）

### A 类：技术排版（06 自行修复）

纯 LaTeX 技术问题：见 Step 3 列表。06 直接修复并重新编译。

### B 类：正文与论证（返回 05 定点修订）

检测标准（规则量化，不做语义理解）。每个 issue_type 有默认 `severity`：

- **`high`（阻塞返修）**：事实错误、格式违禁或核心结构缺失，可机械验证、误报率低。存在 high 问题才生成 REVISION_REQUEST 并消耗返修轮次。
- **`medium`（建议，不阻塞）**：语义判断或阈值近似类，06 不做语义理解故误报风险高。05 的 15 项自检门禁已覆盖其语义检查，medium 仅作建议记录，不触发返修轮次。
- **`low`**：保留备用，当前无默认 low 的 issue_type。

**默认 severity=high（阻塞返修）：**

| 触发条件 | issue_type |
|----------|------------|
| 摘要数值与正文不一致 | `abstract_mismatch` |
| 模板提示语残留（正文中出现 `（1）`、`（2）` 等编号占位符） | `template_placeholder` |
| 正文出现分点符号（`1.`、`2.`、`●` 等，假设列表和模型评价除外） | `forbidden_bullet_points` |
| 违规加粗（`\textbf{}` 出现在建模、求解、结果、评价章节） | `forbidden_bold` |
| 缺少必要数学对象（变量/目标/约束等未正式表达） | `mathematical_expression_coverage_gap` |
| 关键公式使用行内显示（`$...$` 代替独立 `equation` 环境） | `inline_key_formula` |
| 图片宽度非 `0.7\textwidth`（浮动体排版异常除外） | `nonstandard_image_width` |
| 结果显示段无数字（连续 5 句不含数字） | `result_laundry_list` |
| Claim 证据链断裂（正文声称结论但未引用对应图表） | `claim_evidence_gap` |

**默认 severity=medium（建议，不阻塞）：**

| 触发条件 | issue_type |
|----------|------------|
| 图表后正文段落数 < 3（引导缺、观察缺或结论缺） | `missing_figure_interpretation` |
| 某小节正文 < 100 字（排除表格和公式环境） | `thin_section` |
| 核心公式后符号解释段缺失（公式后直接进入下一个 `\subsection`） | `missing_formula_context` |
| 问题特异性检查失败（替换题目名称后正文不变） | `generic_content` |
| 推导链中断（跳过改变模型语义的步骤） | `broken_derivation_chain` |
| 正文依赖附录才能成立（核心定义移入附录） | `body_appendix_dependency` |
| 两问之间无衔接句 | `missing_transition` |
| 某问结论段无直接答案载体（数值/排序/判定/方案），仅"建立了模型/求解完成" | `missing_direct_answer` |
| 出现声明强度禁词（首次提出/完美解决/彻底消除/极高精度/广泛应用等） | `overclaim_statement` |
| 影响结论的关键假设在正文检验或评价章节无对应回指 | `assumption_without_evidence` |

**severity 对流程的影响**：

- 存在 high 问题 → 生成 `REVISION_REQUEST.json`（含全部 high 与 medium issues，逐条带默认 severity），`status=revision_required`，触发返修轮次；
- 仅存在 medium/low 问题 → 不生成 REVISION_REQUEST，medium 记录到 `COMPILE_REPORT.md` 的"建议改进项"，`status=passed`（通过但含建议）。

B 类问题结构化输出为 `REVISION_REQUEST.json`（Schema 见 `revision_request.schema.json`）。

### W 类：公式数量软告警（不阻塞，不生成 REVISION_REQUEST）

公式数量异常偏少或偏多时，记录 W 类软告警到 `COMPILE_REPORT.md`：

```yaml
warning_type: low_formula_count | high_formula_count
blocking: false
```

**处理流程：**

```text
检测到公式数量异常
→ 读取 02 §1A 的 L1/L2/L3 分类（若 §1A 不存在，降级为直接读取 05 门禁状态，公式数量告警按 L2 默认处理）
→ 读取 05 的数学表达完整性门禁状态

L1 + 数学对象覆盖完整
→ resolution: accepted_by_complexity_and_coverage
→ 在 COMPILE_REPORT.md 标记为已解释的非阻塞告警

L2/L3 + 覆盖完整、推导连续
→ 保留软告警，不阻塞

存在数学对象缺失或推导断裂
→ 升级为 B 类内容问题（issue_type 见上表，按其默认 severity 分流）
→ 升级为 high（如 mathematical_expression_coverage_gap）→ 写入 REVISION_REQUEST.json
→ 升级为 medium（如 broken_derivation_chain）→ 记录 COMPILE_REPORT 建议，不生成 REVISION_REQUEST
```

公式数量不得仅因低于某个统一值判失败。

### C 类：上游证据（触发阶段二 reopened）

以下问题不由 05 也不由 06 解决：

- 正文引用的 CSV 不存在或字段不匹配；
- 图表无法支持其绑定的 claim；
- 求解结果报告中的指标与 CSV 不一致；
- 主方案的 contrast/attribution 数据缺失；
- 必需的检验结果（敏感性、交叉验证等）未完成。

C 类问题记录到 `COMPILE_REPORT.md`，标记为 `blocked`。**06 不手工修改 `stage_status.json`**——回退通过项目级事务命令完成：

1. 在报告中列出问题、受影响 artifact、是否涉及 `analysis/02_求解规格.md` 的数学事实，并给出推荐 target（`analysis` = 需改规格；`solve` = 仅修实现/数据/检验/图表）。
2. 由用户显式确认 target 后执行：

   ```powershell
   python <共享skill根>/_references/workflow-contracts/transition_global_stage.py <项目根目录> reopen-stage2 --target analysis|solve --confirmed-by <确认人> --confirmed-at <时间> --reason "<重开原因>"
   ```

   该命令作为项目级事务，同时把全局 `stage2=reopened`、`stage3=blocked` 与求解 `solve_complete → reopened` 一并提交（共享 `reopen_id` 与 target），并把旧 `HANDOFF_STAGE2_TO_STAGE3` 标记为 stale。`(stage2=reopened, solve=solve_complete)` 为非法组合，严格校验器会拦截。

3. 回退后**不自动启动 02/03**。恢复路线由用户显式选择：`resume-analysis --entry <data|baseline|main>`（02 修订规格**完成后**直接触发重算，无需 confirmed 参数）或 `resume-solve --entry <data|baseline|main> --confirmed-by <确认人> --confirmed-at <时间>`（03 在规格不变下重求解，需人工确认）；两条恢复命令均把 `stage3=blocked` 恢复为 `pending`、`stage2=running`。完成后重新 `finalize_stage2.py prepare/confirm` 生成新 handoff。

禁止在论文中通过空泛解释、删改事实或补造数值来掩盖证据缺失。

---

## Step 7：生成报告

### COMPILE_REPORT.json（机器事实源）+ COMPILE_REPORT.md（投影）

`COMPILE_REPORT.json` 是编译验收报告的**机器事实源**，必须按 `compile_report.schema.json` 校验，必填：`schema_version`、`mode`、`status`、`generated_by`（`06paper-review`）、`generated_at`、`source_tex_sha256`、`final_tex_sha256`、`pdf_sha256`、`visual_review_status`。post-polish 模式验收通过时 `mode` 必须为 `post-polish`，`status` 必须为 `passed`，`visual_review_status` 必须为 `passed`（逐页视觉复核完成）。

三个哈希均为**当前文件实算 SHA-256**：

- `source_tex_sha256`：编译前源 TeX 的 SHA-256（post-polish 模式下为 `main_polished.tex`，须与 `write/POLISH_REPORT.json.polished_tex_sha256` 交叉一致——compile↔polish 链式不变量）；
- `final_tex_sha256`：编译后（可能经 A 类修复）`main_polished.tex` 的 SHA-256；
- `pdf_sha256`：最终 PDF `main_polished.pdf` 的 SHA-256。

其余字段：`technical_fix_log`（A 类自动修复记录）、`suggestions`（medium 建议改进项）、`error_count`/`warning_count`（XeLaTeX 编译日志摘要）、B 类内容问题清单（引用 `REVISION_REQUEST.json` 的 issue_id）、C 类上游证据问题。

`COMPILE_REPORT.md` 是同一份 JSON 的人工投影，仅作人工审阅，不单独作为校验输入。

post-polish 模式的成功编译、资产校验和逐页视觉复核后，必须由 06 的**唯一验收写入器**把 07 生成的 `POLISH_REPORT.json.post_polish_validation` 从 `pending` 原子标记为 `passed`。写入器会先对 pending 状态执行完整证据预校验、记录当前 `COMPILE_REPORT.json` 的 SHA-256 与验收时间，写后再运行严格校验；任一步失败均保持/恢复 `pending`。它不推进阶段状态：

```powershell
python <共享skill根>/06paper-review/scripts/mark_post_polish_validated.py <项目根目录>
```

写入器成功后，必须通过正式校验器，才可触发 `stage3-review`：

```powershell
python <共享skill根>/03model-solve/scripts/check_post_polish_report.py <项目根目录>
```

### REVISION_REQUEST.json

仅在存在 `severity=high` 的 B 类问题时生成（见 Step 6 severity 语义）。使用 `revision_request.schema.json` 校验。

---

## 返工协议

返修轮次仅由 `severity=high` 的 B 类问题驱动；仅含 medium 的问题不进入返修循环（记录为 COMPILE_REPORT"建议改进项"）。

```text
05 生成初稿 (draft_v1)
→ 06 编译验收 → 存在 high B 类问题 → REVISION_REQUEST.json (round=1)
→ 05 定点修订（优先修 high，medium 可自愿）→ (draft_v2)
→ 06 再次验收 → 仍有 high → REVISION_REQUEST.json (round=2)
→ 05 定点修订 → (draft_v3)
→ 06 再次验收 → 仍有 high → 停止自动循环，交人工决定
```

- 最多自动往返 3 次（以 high 问题为准）
- 第 3 次仍有 high 阻塞项时停止，输出完整报告
- 人工可选择：`accept`（接受当前状态）、`revise_content`（返回 05）、`revise_layout`（06 修复）、`return_upstream`（返回 03/04）、`pause`

---

## 完成条件

- XeLaTeX 编译无 Error；
- 引用与参考文献成功解析；
- 图片、表格、公式不越界；
- PDF 页面可读，无明显视觉问题；
- 不泄露内部路径、JSON 字段、Vault 或工作流状态；
- `COMPILE_REPORT.json` 的 mode 与本轮一致，status 和 visual_review_status 均为 passed；
- 编译产物已生成：pre-polish 模式为 `main.pdf`，post-polish 模式为 `main_polished.pdf`；
- post-polish 模式下先运行 `mark_post_polish_validated.py` 成功；随后 `COMPILE_REPORT.json` 通过 `check_post_polish_report.py` 校验（`mode=post-polish`、`status=passed`、`visual_review_status=passed`，三个哈希与当前文件实算一致，compile↔polish 链式不变量成立，且 `POLISH_REPORT.json` 的验收时间与 compile-report SHA-256 均已登记）。
- 若本轮修改过 `workflow/stage_status.json`，全局状态登记已通过，且完整工作流契约校验无哈希漂移。

完成后停止，不自动启动 07。post-polish 模式通过后由用户执行 `transition_global_stage.py stage3-review`。
