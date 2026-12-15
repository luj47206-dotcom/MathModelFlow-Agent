---
name: 03model-solve
description: >
  数学建模竞赛模型求解与数值检验工作流。读取 02_求解规格.md 作为唯一建模事实源，
  分两轮连续完成全问基线和全问主方案，输出代码、CSV、结果报告、验收摘要和绘图任务清单。
  只负责数值计算，不绘图，不自动调用绘图或写作模块；基线完成后由人工决定后续路线。
---

# 数学建模模型求解工作流

## 职责边界

本 Skill 只负责：

- 数据读取、清洗和数值口径确认；
- 基线模型编码与全问求解；
- 主方案编码与全问求解；
- 可行性、敏感性、极端情况和对比检验；
- 输出可追溯的代码、CSV 和数值报告；
- 为外部绘图模型生成结构化绘图任务清单。

本 Skill 不负责：

- 编写绘图代码或生成图片；
- 自动调用 `04sci-plot`；
- 自动调用 `04mind-plot`；
- 自动调用 `05paper-write`、`06paper-review` 或其他写作模块；
- 未经用户确认从基线直接进入主方案。

## 前置条件

### 必须存在

- `select/02_选题路线与决策.md`，主选题状态为已确认；
- `analysis/02_求解规格.md` —— **唯一建模事实源**；
- 题目附件和规格引用的数据文件可读；
- `02contest-analysis` 五门禁全部通过。

### 条件读取（仅执行细节，不改变模型）

- `analysis/04_数据字典.md`（如存在）；
- `analysis/03_知识库参考与继承.md` 的"求解知识继承"（§3）和"验证知识继承"（§4）章节。

### 禁止作为建模依据

- `analysis/01_题目分析与建模路线.md`（人类总览，仅是 02 的概述，不是规格本身）；
- 任何未在 `02_求解规格.md` 中冻结的探索性材料。

### 强制参考

- `../_references/solving/coding-pitfalls.md` 和 `../_references/selection/engineering-gate.md`；
- `../_references/workflow-contracts/contract-guide.md` 及三个 JSON Schema。

### 模型冲突规则

- 发现代码实现与 `02_求解规格.md` 不一致时，以 02 规格为准；
- 若 02 规格确实存在错误，**返回 02 修改**并标记受影响下游产物为 `stale`，不得在 03 静默修改模型；
- 若 02 中存在未冻结项或模糊措辞（`可考虑`、`必要时`、`A 或 B` 等），03 应拒绝执行并报告具体位置。

前置条件不满足时停止并指出应修复的上游文件，不自行补写路线或修改模型。

## 总体状态机

```text
ready
  ↓
data_running
  ↓
baseline_running
  ↓
baseline_review                 人工闸门（中文选项见 §基线路由决策）
  ├── main → main_running
  ├── plot_baseline → 等待用户外部绘图，之后仍回到 baseline_review
  ├── revise_baseline → baseline_running
  ├── accept_baseline_as_final → solve_complete （条件：基线已充分验证或时间不足）
  └── pause → paused

main_running
  ↓
main_review                     人工闸门（中文选项见 §主方案统一验收）
  ├── accept → solve_complete
  ├── supplement_test → main_running
  ├── revise_main → main_running
  └── pause → paused

solve_complete
  ↓
reopened（仅由全局 reopen-stage2 项目级事务进入）     人工闸门（见 §恢复路线）
  ├── resume-solve → data_running / baseline_running / main_running（规格未变，按用户确认的 entry 重算）
  ├── resume-analysis → data/baseline/main_running（02 修订规格后直接按 entry 重算）
  └── paused
```

状态写入 `solve/workflow_status.json`。不要用多份 Markdown 猜测当前阶段。

只允许以下转换：

| 当前状态 | 允许进入 |
|----------|----------|
| `ready` | `data_running` |
| `data_running` | `baseline_running`、`paused` |
| `baseline_running` | `baseline_review`、`paused` |
| `baseline_review` | `main_running`、`baseline_running`、`solve_complete`、`paused` |
| `main_running` | `main_review`、`paused` |
| `main_review` | `solve_complete`、`main_running`、`paused` |
| `solve_complete` | `reopened`（仅经全局 reopen-stage2 事务）、`solve_complete` |
| `reopened` | `data_running`、`baseline_running`、`main_running`、`paused`（由 resume-solve/resume-analysis 驱动） |
| `paused` | 恢复前的有效阶段 |

每次转换追加 `transition_history`。绘图不得改变求解状态。非法转换必须拒绝。`(stage2=reopened, solve=solve_complete)` 为非法组合，由全局严格校验器拦截。

## 恢复路线

C 类问题（上游证据缺失）由 06/07 发现后经用户确认触发 `transition_global_stage.py` 项目级重开事务，恢复分三步：

```text
reopen-stage2 --target analysis|solve --confirmed-by <确认人> --confirmed-at <时间> --reason "<原因>"
  → stage2=reopened, stage3=blocked, solve=reopened, recovery_phase=awaiting_resume
  → 由用户显式选择恢复路线
```

| 路线 | 前置条件 | 恢复命令 | 效果 |
|------|----------|----------|------|
| 重求解（solve） | 仅修实现，规格不变 | `resume-solve --entry <data\|baseline\|main> --confirmed-by <确认人> --confirmed-at <时间>` | 校验规格哈希 == accepted_spec_sha256 后从 entry 重算 |
| 修订规格后重算（analysis） | 需改模型事实 → 02 定点修订 `02_求解规格.md` **完成后**调用 | `resume-analysis --entry <data\|baseline\|main>` | 校验新规格哈希 ≠ accepted 后直接从 entry 重算 |

- 两条路线均写 `stage2=running`、`stage3=blocked → pending`、`recovery_phase=recovery_running`；solve 侧仅共享 `reopen_id`，target/phase 由全局持有。
- 恢复完成后重新执行 `finalize_stage2.py prepare/confirm` 生成新 handoff 并登记 `GLOBAL_STAGE_STATUS`，再走 `start-stage3` 门禁。

## 输出目录

```text
solve/
├── workflow_status.json
├── artifacts_manifest.json
├── 01_基线验收摘要.md
├── 02_主方案验收摘要.md
├── plot_tasks_baseline.json
├── plot_tasks_outcome.json
│
├── data/                       # 全局数据准备
│   ├── process/                # 清洗代码、中间诊断数据
│   ├── shared/                 # 跨模式、跨问题复用的数据
│   ├── baseline/               # 仅基线方案专属的数据变换（条件生成）
│   └── outcome/                # 仅主方案专属的数据变换（条件生成）
│
├── q1/                         # 问题 1
│   ├── process/                # 过程数据、冒烟测试、checkpoint
│   │   └── checkpoints/
│   ├── baseline/               # 基线 CSV
│   ├── outcome/                # 主方案/对比 CSV
│   ├── problem1_baseline.py
│   ├── problem1_main.py
│   ├── 问题1基线结果.md
│   └── 问题1主方案结果.md
│
├── q2/                         # 问题 2（同上结构）
├── qN/
│
└── test/                       # 模型检验
    ├── process/
    ├── outcome/                # 检验 CSV
    └── 模型检验结果.md

plot/                           # 全部图表（由 04sci-plot 写入）
├── baseline/
│   ├── data/                   # 共享数据图（如数据分布概览）
│   ├── q1/
│   ├── q2/
│   └── qN/
└── outcome/
    ├── data/                   # 方案专属数据终稿图
    ├── q1/
    ├── q2/
    ├── qN/
    └── test/                   # 检验图
```

过程目录长期保留用于复盘。不要删除用户已有结果。

## 命名规则

- 基线结果表：`TX_Y_描述_baseline.csv`，写入 `solve/qX/baseline/`；
- 主方案结果表：`TX_Y_描述.csv`，写入 `solve/qX/outcome/`；
- 基线与主方案对比/贡献/归因表：按比较模式分别为 `TX_Y_baseline_vs_main.csv`（C0）、`TX_Y_model_contribution.csv`（C1）、`TX_Y_solver_comparison.csv`（C2）、`TX_Y_attribution_comparison.csv`（C3）；
- 共享数据准备表：`T0_Y_描述.csv`，写入 `solve/data/shared/`；仅方案专属时分别写入 `solve/data/baseline/` 或 `solve/data/outcome/`；
- 模型检验结果表：`TS_Y_描述.csv`，写入 `solve/test/outcome/`；
- CSV 使用 UTF-8 编码，字段名、单位和含义必须稳定；
- 结果报告只引用真实计算结果，不手工填写未经程序输出的数值；
- 图表 PNG/FIG 写入 `plot/<mode>/<target>/`，具体路径见下方绘图任务清单协议。

图片命名仅作为绘图任务建议，不在本 Skill 内创建图片。

JSON 内的项目路径统一使用 `/`，并以项目根目录为基准。

## 初始化状态

首次运行时按 `../_references/workflow-contracts/contract-guide.md` 和对应 Schema 创建 `workflow_status.json` 与空的 `artifacts_manifest.json`。不要在本文件复制或自行扩展 JSON 字段。

**deferred 补登闭环（全新项目）**：若 02 启动时输出了 `STAGE_STATUS_REGISTRATION_DEFERRED`（因当时尚无 `solve/artifacts_manifest.json`），03 首次初始化的第一项硬门禁是：

1. 创建空 `solve/artifacts_manifest.json`（符合 `artifacts_manifest.schema.json`）；
2. 立即补登 `GLOBAL_STAGE_STATUS`：

   ```powershell
   python <共享skill根>/_references/workflow-contracts/register_global_stage_status.py <项目根目录> --producer 03model-solve
   ```

3. 补登成功前，**不得创建任何求解产物、不得进入 `data_running`**；
4. 补登成功后，运行基础契约校验，再开始数据准备。

02 的 `start-stage2` 只允许产生一次 deferred 状态；03 是唯一允许补登的入口。

问题状态只使用 `pending`、`running`、`passed`、`failed`、`stale`；阶段状态和转换以状态机及 `workflow_status.schema.json` 为准。

每完成一个问题立即更新状态和产物清单。恢复任务时先执行契约校验，再跳过状态为 `passed` 且输入哈希未变化的步骤。

## 输入哈希与失效

使用文件原始字节的 SHA-256，至少登记：

- `analysis/02_求解规格.md`；
- 原始附件；
- 数据清洗代码和处理后数据；
- 每问基线代码及被后问继承的结果；
- 每问主方案代码和结果。

恢复时重新计算哈希：

| 变化来源 | 标记为 `stale` 的范围 |
|----------|------------------------|
| 求解规格 | 全部问题和检验 |
| 原始数据或清洗代码 | 数据准备、全部问题和检验 |
| QX 基线代码或结果 | QX、依赖 QX 的后续问题、对应主方案和检验 |
| QX 主方案代码或结果 | QX 主方案及对应检验 |
| 绘图文件 | 不影响求解状态 |

不得删除旧文件。将旧产物状态改为 `stale`，重新运行后登记新的 `current` 产物。

## 产物登记

每个输入、代码、CSV、报告、绘图任务和后续图片都登记到 `solve/artifacts_manifest.json`。完整字段、类型和示例读取 `contract-guide.md` 与 `artifacts_manifest.schema.json`。

硬规则：`artifact_id` 全局唯一；`source_artifacts` 指向已有产物；当前产物文件存在且 SHA-256 一致；报告中的来源文件可映射到产物 ID。

## 数据准备

先读取 `02_求解规格.md` 的 `paper_preparation.strategy`：若为 `none`，跳过全局共享数据准备，只执行各问题实际需要的专属输入处理；不得为写作强行创建 `solve/data/shared/` 资产。

1. 读取附件和 `analysis/04_数据字典.md`（如存在）。
2. 核对字段、单位、时间范围、主键、缺失值和异常值。
3. 将清洗规则写入可重复执行的 Python 代码。
4. 将跨模式复用的论文用数据表写入 `solve/data/shared/`，过程表写入 `solve/data/process/`；只有方案相关变换才写入 `solve/data/baseline/` 或 `solve/data/outcome/`。
5. 生成简短的数据口径记录，说明删除、填补、变换和单位换算。
6. 数据口径存在实质歧义时异常暂停；一般缺失值处理按 `02_求解规格.md` 执行。
7. 登记原始数据、清洗代码和处理后数据的哈希及依赖关系；并按 `02_求解规格.md` 的 `paper_preparation` 登记共享数据资产与跨问接口的真实来源。

不要在本阶段出图。

## 全问基线求解

按 `02_求解规格.md` §2 问题依赖顺序连续执行全部问题：

```text
Q1 基线 → Q2 基线 → ... → QN 基线 → 统一验收
```

单问正常完成后自动进入下一问，不逐问请求确认。

### 每问执行要求

1. 从 `02_求解规格.md` 对应问题的章节读取目标、变量、约束、数据映射、基线方法和完成判据。
2. 编写独立、可重复运行的 `problemX_baseline.py`。
3. 固定随机种子；记录关键库版本和参数。
4. 执行输入检查、维度检查、有限值检查和硬约束检查。
5. 输出基线 CSV 到 `solve/qX/baseline/`。
6. 生成 `问题X基线结果.md`，记录方法、参数、关键数值、约束满足情况、弱点和主方案需要改善的指标。
7. 将代码、CSV 和报告登记到 `solve/artifacts_manifest.json`。
8. 更新 `solve/workflow_status.json` 和相关输入哈希。

### 基线调优要求（按调优等级）

基线的调优深度由 `02_求解规格.md` 该问 §8（基线方案）的 `调优等级` 字段决定，不再对所有题目一刀切。三级定义如下：

| 等级 | 适用情形 | 最低要求 |
|------|---------|---------|
| `lite` | 确定性、简单方法 | 对无标准依据的关键参数检查 2—3 个合理值；若参数具有明确物理含义、题设规定或可靠文献标准值，可直接采用并说明依据；完成约束和必要敏感性检查 |
| `standard` | 大多数比赛模型 | 搜索关键参数候选值；比较至少两个合理变体；随机方法多次运行并报告均值和标准差 |
| `full` | 核心优化或算法比较 | 完整调参、多次独立运行、收敛分析、统一计算预算；必要时使用小规模精确解或下界校准 |

在 `问题X基线结果.md` 中增加"基线调优过程"小节，记录等级、搜索的参数、候选值、选择指标和最终取值。调优完成后重新检查自动继续条件，确认结果仍然满足硬约束和完成判据。

### 自动继续条件

- 程序退出码为 0；
- 结果不存在 NaN/Inf；
- 硬约束全部满足；
- 输出 CSV 存在且非空；
- 达到 `02_求解规格.md` 定义的最低完成判据。

以上任一项不满足时异常暂停，并在 `blockers` 中记录具体失败项。

- **收敛与稳定性**：含随机性的方法已完成多次独立运行，关键指标的标准差不超过均值的 10%（或 `02_求解规格.md` 指定的更严格阈值）；优化方法的目标函数或损失值在最后 N 次迭代中变化不超过 1%，且已展示收敛曲线；确定性方法已确认结果对输入微小扰动不敏感。

收敛与稳定性不满足时不暂停，自动调整参数（增加迭代次数、扩大随机运行轮次、缩小学习率/收敛容差等）重新求解，最多自动重试 3 次；3 次后仍不满足则异常暂停。

## 基线统一验收

全问基线完成后生成 `solve/01_基线验收摘要.md`：

```markdown
# 基线验收摘要

## 完成情况
| 问题 | 代码 | CSV | 硬约束 | 完成指标 | 状态 |

## 核心数值
| 问题 | 指标 | 数值 | 单位 | 来源文件 |

## 基线弱点
| 问题 | 弱点 | 主方案拟改善指标 |

## 阻塞与风险

## 可选后续路线
| 中文名称 | code |
|---------|------|
| 进入主方案完整求解 | main |
| 绘制基线方案结果图 | plot_baseline |
| 修改并重新求解基线方案 | revise_baseline |
| 接受基线并完成求解 | accept_baseline_as_final |
| 暂停工作流并保留当前进度 | pause |
```

同时生成并登记 `solve/plot_tasks_baseline.json`。运行契约校验，全部通过后将状态设为 `baseline_review` 并停止。

不得默认进入主方案，也不得自动绘图。

## 基线路由决策

仅接受用户明确选择。用户界面使用中文名称；内部通过 `contract-guide.md` 中文动作名称映射表解析为 `code` 后写入 `workflow_status.json` 的 `last_decision`。

| 中文名称 | code | 后果 |
|---------|------|------|
| 进入主方案完整求解 | `main` | 根据主方案模型重新建立完整变量、目标和约束，并在完整决策域内求解。 |
| 绘制基线方案结果图 | `plot_baseline` | 保持 `baseline_review`，允许用户调用任意绘图模型；绘图完成后仍等待用户决定是否进入主方案。 |
| 修改并重新求解基线方案 | `revise_baseline` | 记录修改原因，仅重跑受影响问题及其下游依赖。 |
| 暂停工作流并保留当前进度 | `pause` | 将状态设为 `paused`。 |

此外，当基线已充分验证、主方案预期收益不足或剩余时间紧张时，用户可选择"接受基线并完成求解"（code: `accept_baseline_as_final`），状态从 `baseline_review` 合法转入 `solve_complete`，写入 `solution_basis: baseline_only`。

**`accept_baseline_as_final` 前置条件**（方案 §6.2）：只有同时满足以下才显示该选项：
- 全问基线通过；
- 基线适用检验完成（`analysis/02_求解规格.md` 该问 §11 对基线适用的最低检验）；
- `solve/test/模型检验结果.md` 已生成并登记；
- 必需的 baseline 绘图任务已生成；
- 用户明确确认基线作为最终方案。

阶段二收尾按 `solution_basis` 条件检查（`baseline_only` 只需基线摘要 + baseline 检验 + baseline 绘图任务，不要求主方案 CSV 或 `plot_tasks_outcome.json`）。

绘图是否成功不应自动改变求解阶段。

## 全问主方案

只有用户选择 `main` 后才开始。按依赖顺序连续执行全部问题，不逐问暂停。

### 主方案执行顺序（每问固定）

```text
重新读取 `02_求解规格.md` 该问的 §9（主方案）、§9A（决策域审计表）
→ 独立创建完整变量、目标函数和约束
→ 审计完整决策域（对照 §9A 决策域审计表逐项检查）
→ 小规模冒烟测试（若失败则阻塞，不启动长时间求解）
→ 执行非基线初始化（至少一种独立初始化）
→ 可选加入基线初始解
→ 完整规模长时间求解与检查点保存
→ 从全部合法运行中选取最好可行结果
→ 可选局部精修（保留精修前后结果，复验硬约束）
→ 依证据标注最优性分类
→ 与基线同口径比较
```

### 每问执行要求

1. 从原始数据或已登记的共享预处理数据重新构建主方案输入、变量、目标和约束。允许复用公共函数，不允许将基线最终结果复用为固定决策。
2. 确需固定某项内容时，必须同时满足：`02_求解规格.md` 明确规定、有题面或理论依据、不是因为基线已经得到该结果、并在结果报告中说明对可行域的影响。
3. 编写独立的 `problemX_main.py`，不得覆盖基线代码。
4. 按当前问题的 `对比模式` 输出对应产物：C0 输出 `TX_Y_baseline_vs_main.csv`，C1 输出 `TX_Y_model_contribution.csv`，C2 输出 `TX_Y_solver_comparison.csv`，C3 输出 `TX_Y_attribution_comparison.csv`。详见下方"C0—C3 条件执行"表。
5. 检查硬约束、收敛状态、随机稳定性和指标改善。收敛与稳定性不满足时自动调整参数重新求解（同基线自动继续条件的重试规则），不暂停。
6. 生成 `问题X主方案结果.md`，明确哪些指标改善、哪些没有改善以及原因。
7. 登记主方案代码、结果、对比表和报告。
8. 更新状态及哈希后自动进入下一问。

主方案没有改善预定指标时不要伪造优势。记录结果，并在统一验收时提供继续使用、降级或返工建议。

### 冒烟测试（硬阻塞）

完整规模长时间运行前必须完成缩小规模或缩短预算的测试（建议 20% 数据量或 10% 迭代预算），验证以下 6 项：

1. 模型成功建立；
2. 全部决策变量实际进入求解；
3. 目标函数方向正确；
4. 硬约束确实生效；
5. 至少能生成一个可行解；
6. 基线中曾固定的对象在主方案中已经重新开放。

输出记录到 `solve/qX/process/problemX_main_smoke_test.json`，登记为 `kind=smoke_test`。若冒烟测试失败，不得直接启动长时间求解；作为硬阻塞记录到 `blockers`。

### 独立初始化与多起点

对随机或启发式算法：

1. 至少运行一种独立随机或结构化初始化；
2. 基线初始解仅为可选候选，不能成为唯一运行；
3. 所有初始化使用同一主方案模型、约束和评价指标；
4. 从所有合法运行中选择最优可行结果。

对确定性精确求解器（LP/MILP 等），不强制多起点，但必须满足完整模型重建和完整决策域要求。所有初始化运行记录写入 `workflow_status.json` 的 `initialization_runs`。

### 检查点与恢复

长时间运行的程序必须能够持续保存并恢复：

- 当前最好可行解与目标值；
- 迭代次数、累计运行时间与随机种子；
- 算法参数、约束违反情况与检查点时间。

建议目录结构：

```text
solve/qX/process/checkpoints/
├── main_latest.json
├── main_best.json
├── main_best_solution.csv
└── main_run_log.csv
```

每次发现更优可行解时应立即保存，不等待程序正常结束。检查点文件登记为 `kind=checkpoint`、`phase=main`，不纳入输入哈希追踪（避免频繁变更误标下游 stale）。

### 后台长任务守护

预计运行超过 30 分钟、需要脱离当前 Codex 会话或由后台持续执行的求解，完成冒烟测试后必须使用同级 `00longrun-guard` Skill 启动和监控。运行记录写入 `%LOCALAPPDATA%/ModelFlow/LongRun`，不得混入正式结果目录。

- 默认使用进程身份监控；目标程序已实现应用心跳时才启用 `external` 模式；
- `00longrun-guard` 的 `SUCCEEDED` 只表示程序退出码为 0，不改变 `workflow_status.json`；
- `STALLED` 或 `FAILED` 时保持当前求解阶段，读取日志和检查点后按本 Skill 的受阻处理与人工闸门决定；
- 默认不允许守护器自动重启；仅当任务提供显式恢复命令、有效检查点、声明恢复安全且命中临时故障白名单时，允许 `00longrun-guard` 自动恢复一次；
- 无论是否恢复成功，都不允许守护器自动修改代码、自动采用结果或自动进入下一阶段。

### 局部精修后置

局部精修仅在完整主方案已得到至少一个合法结果后允许执行。必须同时保留精修前后结果、改善幅度与硬约束复验结果；局部精修不能替代完整主方案求解。

### 最优性分类

主方案结果必须按证据分类标注，写入 `workflow_status.json` 的 `optimality_classification`：

| 分类 | code | 求解证据要求 |
|------|------|-------------|
| 全局最优 | `global_optimum` | 精确算法或理论证明最优 |
| 给定间隙内最优 | `gap_bounded` | 求解器给出最优性间隙 |
| 多次独立运行最优可行 | `multi_start_best` | 多起点或多次独立启发式运行 |
| 单次运行最优可行 | `single_run_best` | 单次启发式运行 |
| 局部改良 | `local_refinement` | 仅基于基线做局部调整 |

不得根据结果"看起来较好"自行使用更高级别。分类决定论文中的允许表述范围。

### 主方案调优要求

主方案的调优等级与基线相同，从 `02_求解规格.md` 该问 §8（基线方案）的 `调优等级` 字段读取。性能提升必须来源于方案创新而非基线未调优：

- 在 `问题X主方案结果.md` 中增加"主方案调优过程"小节
- 如果主方案在调优后仍未能显著优于基线，必须如实记录——这不一定是主方案的问题，可能意味着基线已经足够好，或问题本身对该方法不敏感
- 禁止通过"故意弱化基线调优"来制造虚假改善

### C0—C3 条件执行

每问运行前读取 `02_求解规格.md` 该问 §9 的 `对比模式` 字段，按模式执行不同运行集合并生成对应产物：

| 模式 | 必做运行 | 条件产物 | 报告限制 |
|------|---------|---------|---------|
| C0 | `M0+S0`、`M1+S1` | `TX_Y_baseline_vs_main.csv` | 只能评估整体方案，须注明未分离模型与算法贡献 |
| C1 | `M0+S0`、`M1+S0` | `TX_Y_model_contribution.csv` | 可归因于模型变化，不归因于算法变化 |
| C2 | `M1+S0`、`M1+S1` | `TX_Y_solver_comparison.csv` | 可归因于算法变化，不归因于模型变化 |
| C3 | `M0+S0`、`M1+S0`、`M1+S1` | `TX_Y_attribution_comparison.csv` | 可分别报告模型与算法贡献 |

对 C3，统一指标方向后计算路径增量：

```text
模型增量 = performance(M1, S0) - performance(M0, S0)
算法增量 = performance(M1, S1) - performance(M1, S0)
整体增量 = performance(M1, S1) - performance(M0, S0)
```

成本越低越好的指标必须先转换为统一的"越高越好"评分，避免误判正负。C3 的路径增量不自动等同于独立因果贡献——若需研究交互效应需额外运行 `M0+S1`（扩展研究，不作为竞赛默认要求）。

### 主方案未改善时的回退规则

- C1 未改善：说明新增机制可能未产生收益，或现实性提升伴随成本；按题意决定保留或回退
- C2 未改善：采用标准算法，不因算法名称更"现代"而保留复杂算法
- C3 中模型增量为正、算法增量为负：保留主方案模型，回退到标准求解算法
- 任意模式：不伪造优势，结果如实记录

## 模型检验

按 `02_求解规格.md` 各问 §11 执行适用检验：

- 硬约束和逻辑一致性；
- 基线与主方案同口径比较；
- 参数敏感性；
- 极端或边界情况；
- 留出、交叉验证或滚动验证；
- 随机算法多次运行稳定性。

输出检验 CSV 到 `solve/test/outcome/`，过程数据写入 `solve/test/process/`，并生成 `solve/test/模型检验结果.md`。

## 主方案统一验收

### 验收检查（4 项新增）

| # | 检查项 | 通过标准 |
|---|--------|----------|
| 1 | 完整模型重建 | 主方案代码独立创建完整变量、目标与约束，未将基线最终结果复用为固定决策。 |
| 2 | 完整决策域 | 未因继承基线而无依据缩小候选空间或变量范围；`02_求解规格.md` §9A 决策域审计表的所有"主方案是否重新开放"列已确认。 |
| 3 | 独立初始化 | 至少存在一种不依赖基线结果的求解起点（精确求解器除外）；`initialization_runs` 已登记。 |
| 4 | 最优性表述 | `optimality_classification` 与求解证据一致；结果名称和论文可用措辞均不超出分类允许范围。 |

发现"仅从基线结果读取后做局部调整，未重新构建完整模型"时，验收必须失败并标注"主方案受到基线结构限制，未完成完整求解"。

### 验收摘要模板

生成 `solve/02_主方案验收摘要.md`：

```markdown
# 主方案验收摘要

## 完成情况
| 问题 | 主方案代码 | 结果表 | 硬约束 | 与基线比较 | 状态 |

## 核心结果
| 问题 | 指标 | 基线 | 主方案 | 变化 | 单位 | 来源文件 |

## 检验结果
| 检验 | 范围 | 结果 | 是否支持核心结论 |

## 未改善指标与限制

## 求解后评估
| 问题 | 模型增量效果 | 算法增量效果 | 实现偏差 | 说明 |
|------|-------------|-------------|---------|------|

`模型增量效果` / `算法增量效果` 取值：`positive`（正向改善）、`neutral`（无明显变化）、`negative`（负向）、`inconclusive`（无法判断）、`not_tested`（未单独测试）。`实现偏差` 仅记录代码实现与 `02_求解规格.md` 计划的不一致（算法替换、约束未实现等），不记录"效果不如预期"（那是 effect 字段的职责）。

## 验收检查
| 检查项 | 是否通过 | 说明 |
|--------|---------|------|
| 完整模型重建 | | |
| 完整决策域 | | |
| 独立初始化 | | |
| 最优性表述 | | |

## 最优性分类
- 分类：[从 optimality_classification 取值]
- 允许表述：
- 禁止表述：

## 可选后续路线
| 中文名称 | code |
|---------|------|
| 接受主方案并完成求解阶段 | accept |
| 补充模型检验 | supplement_test |
| 修改并重新求解主方案 | revise_main |
| 暂停工作流并保留当前进度 | pause |
```

### 受阻处理

当主方案在完整求解中遇到阻塞（无可行解、运行预算耗尽仍未收敛、检查点损坏等）时，报告应说明受影响问题、是否成功建立完整模型、可行解情况、当前最好结果、阻塞原因和已执行修复。同时提供以下 5 个选项供用户选择（名称固定，不可变更）：

| 序号 | 中文名称 | code | 实际后果 |
|------|---------|------|----------|
| 1 | 重新执行主方案完整求解 | `retry_main` | 状态回到 `main_running`；不改变已确认模型；调整初始化、运行参数、迭代预算或容差后，在完整决策域内重新求解。不得自动缩小搜索空间。 |
| 2 | 简化主方案模型后重新求解 | `simplify_main` | 状态转入 `paused`；返回分析阶段，删除或放宽导致求解困难的非核心机制；更新 `02_求解规格.md` 并重新通过门禁后，再执行完整求解。 |
| 3 | 降级为基线方案并进行局部精修 | `downgrade_to_refined` | 经用户明确确认后，不再声称完成完整主方案；以基线为主体进行有限改良，并标注为基线局部精修结果。状态转入 `solve_complete`，写入 `solution_basis: baseline_refined`、`optimality_classification: local_refinement`。 |
| 4 | 回退并采用基线方案 | `fallback_to_baseline` | 放弃当前主方案作为正式结果；保留失败记录供复盘，后续绘图和写作基于基线方案。状态转入 `solve_complete`，写入 `solution_basis: baseline_only`。 |
| 5 | 暂停工作流并保留当前进度 | `pause` | 保存日志、检查点和已有产物，不自动选择其他路线。 |

出现阻塞时应提示"请回复选项序号或中文名称"。

### 最终采用方案中文显示名

| 中文显示名 | code | 含义 |
|-----------|------|------|
| 完整主方案 | `full_main` | 主方案通过完整决策域审计并独立求解。 |
| 基线局部精修方案 | `baseline_refined` | 已经用户确认降级；结果只代表基线附近的有限改良。 |
| 基线方案 | `baseline_only` | 主方案未采用，正式结果为已验收基线。 |

同时生成并登记 `solve/plot_tasks_outcome.json`。运行契约校验，全部通过后将状态设为 `main_review` 并停止。

用户选择 `accept` 后将状态设为 `solve_complete`，写入 `solution_basis` 和 `optimality_classification`。即使求解完成，也不自动调用绘图或写作；用户可在 `04sci-plot` 成功后显式调用 `04mind-plot`，再进入 `05paper-write`。

## 绘图任务清单协议

两个任务文件使用 `plot_tasks.schema.json`。完整字段和示例读取 `contract-guide.md`，本 Skill 不复制 JSON 模板。

任务清单只描述数据、必需列、建议图型、论证角色、比较范围、语义图题和输出位置，不规定配色或绘图库。生成任务清单前，读取当前问题在 `02_求解规格.md` §13 的“结果—证据需求”：将“要证明的结论”映射为 `core_claim`，将“证据角色”映射为 `evidence_role`，将“观测单位与比较设计”映射为可选 `data_semantics`，将“必须产出的数据或指标”落实为 CSV 与 `required_columns`，将“对比/验证依据”落实为 `comparison_scope` 和 `argument_role`。新任务必须写入稳定 `chart_id` 与 `naming`：以”研究对象/影响因素 + 作用关系/分析目的 + 核心指标”生成正式 `caption`，并以简短 `file_slug` 生成文件名。

**跨模式 chart_id 不变式：** 同一论证对象（相同的 `core_claim` + `evidence_role` + 研究对象）在基线任务（`plot_tasks_baseline.json`）和终稿任务（`plot_tasks_outcome.json`）中必须使用相同的 `chart_id`。生成终稿任务清单时，先检索基线任务清单中已有的 `chart_id`，匹配到相同论证对象则复用；终稿独有的新图分配新 `chart_id`。违反此不变式将导致 `04sci-plot` 无法跨模式复用颜色、样式和论证角色。`recommended_chart` 只写图型家族建议，不得进入图题；最终是否采用及其布局由 `04sci-plot` 根据真实数据决定。`outcome` 模式还应包含基线对比和检验任务。

对论文终稿图，必须补充 `core_claim`、`evidence_role`、`width_hint`、`chart_id` 与 `naming`。复合图再补充 `panel_plan`，其中每个 panel 必须回答不同问题。仅当该图会作为关键通栏图插入论文时才设 `vector_export=true`；默认不写该字段，不要求 PDF 或 SVG。

任务文件必须通过 `plot_tasks.schema.json`。`data_artifact_id` 必须指向当前产物，`required_columns` 必须与 CSV 表头完全一致。

## 契约校验

使用 `scripts/validate_workflow_contracts.py`。具体子命令和调用示例读取 `contract-guide.md`；如果技能目录不在项目内，使用脚本绝对路径并指定项目根目录。

任何 Schema、哈希、路径、CSV 列名或状态转换错误都必须修复后再跨越人工闸门。

## 异常暂停条件

只有以下情况在固定闸门之外暂停：

- 题意或数据口径无法可靠确定；
- 数据文件缺失或字段与 `02_求解规格.md` 不一致；
- 模型不存在可行解；
- 关键硬约束无法满足；
- 程序反复失败或结果包含非法数值；
- 优化方法或随机方法经 3 次自动重试后仍未收敛/不稳定；
- 当前处理会改变已确认的核心路线。

主方案改善有限不是自动阻塞条件，应如实记录并交给主方案验收闸门决定。

## 完成条件

- `workflow_status.json` 为 `solve_complete`，且 `solution_basis` 已设置（`full_main` / `baseline_refined` / `baseline_only`）；
- 若 `solution_basis = full_main`：`decision_domain_audit.audit_passed = true`，`optimality_classification` 已标注；
- 所有主方案代码可以独立运行；
- 基线、主方案和检验 CSV 完整且可追溯；
- 三类报告不存在手工编造数值；
- `plot_tasks_outcome.json` 可供外部绘图模型直接读取；
- `artifacts_manifest.json` 中所有 `current` 产物存在且哈希一致；
- `validate_workflow_contracts.py all .` 返回成功。

完成后停止。
