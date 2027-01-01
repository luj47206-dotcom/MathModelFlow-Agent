---
name: 01contest-select
description: >
  数学建模竞赛选题与候选路线审计工作流。作为独立前置工作流，用于国赛、美赛等多道题的快速比较、
  候选路线设计和人工最终选题。强调路线可执行性、数据可得性、完赛概率与差异化，
  输出到 select/，并在人工确定主选题后生成 selection_handoff.json 移交 02contest-analysis。
  选题阶段与主工作流在生命周期和状态机上分离，通过结构化交接契约保持连续。
---

# 数学建模选题工作流

## 目标

回答两个问题：

1. 哪些题值得进入候选？
2. 哪道题具有最强的可执行路线？

本阶段只做到候选路线粒度。不要展开数学公式、参数选择、求解器配置、详细验证链或精确图表设计，这些内容交给 `02contest-analysis`。

选题阶段是**独立前置工作流**，与主工作流（02→07）在生命周期和状态机上分离。用户应在选题完成后，在新对话中启动主工作流。

## 执行原则

1. 读取全部题目原文和附件概况，不根据题号先验代替题面判断。
2. 不编造题目没有给出的条件；不确定内容必须标注。
3. **用户是团队与 AI 之间的唯一接口**。团队内部自行沟通，共同疑问由用户统一向 AI 提问。AI 不得代填队友意见，不得在团队讨论完成前给出确定性最终推荐。
4. 以路线可执行性为核心，而不是以题型熟悉度选题。
5. 每道候选题保留基线、主方案、兜底三个方向，但只写到选题所需粒度。
6. 快筛和候选路线设计连续执行，不在中间暂停。
7. 只在 Gate A（团队讨论完成）和 Gate B（最终选题确认）两处暂停。
8. 用户确认后立即回写最终决策，生成 selection_handoff.json。
9. Vault 仅用于结构参考。状态统一使用：`正常参考`、`标注单源`、`标注单组件`、`跳过`。
10. 01 的方法生态输出只到任务类型和路线类别，禁止锁定具体模型。具体方法选择是 02 的职责。
11. 不得将复杂检索、证据库、多轮搜索设为 01 的必经步骤。仅允许在 5 种触发条件下进行一次定向查询。可按[本地检索指南](../_references/vault/vault-knowledge-guide.md)用 `--round 1` 查询一次，命中只供人工参考。
12. 不得通过加权总分自动选题；不得因多数意见忽略致命风险或少数异议。
13. 不得在未经人工确认时写入 `confirmed` 状态。

## 状态机

选题阶段以 `select/workflow_status.json` 为唯一状态记录。禁止通过散落 Markdown 内容推断流程进度。

```text
initialized
  ↓
problem_screening
  ↓
quick_assessment
  ↓
team_discussion          ← Gate A：用户确认团队讨论完成
  ↓
decision_ready
  ↓
human_confirmed          ← Gate B：人工最终确认（AI 不得自行写入）
  ↓
handoff_complete
```

补充状态：`blocked`、`abandoned`、`reopened`。

### workflow_status.json

```json
{
  "workflow": "01contest-select",
  "run_id": "select_YYYYMMDD_001",
  "status": "initialized",
  "candidate_problems": [],
  "unresolved_critical_questions": [],
  "updated_at": "YYYY-MM-DDTHH:MM:SS+08:00"
}
```

- `status`：当前状态，取上述状态机中的值
- `candidate_problems`：当前保留的候选题编号列表（如 `["A", "B"]`）
- `unresolved_critical_questions`：影响选题决策但尚未解决的开放问题

每次状态转换必须更新 `updated_at`，并追加 `transition_history`：

```json
"transition_history": [
  {"from": "initialized", "to": "problem_screening", "at": "...", "reason": "开始拆解候选题"}
]
```

### 状态转移规则

| 当前状态 | 允许进入 |
|----------|----------|
| `initialized` | `problem_screening`、`abandoned` |
| `problem_screening` | `quick_assessment`、`blocked` |
| `quick_assessment` | `team_discussion`、`blocked` |
| `team_discussion` | `decision_ready`、`quick_assessment`、`blocked` |
| `decision_ready` | `human_confirmed`、`quick_assessment`、`blocked` |
| `human_confirmed` | `handoff_complete`、`reopened` |
| `handoff_complete` | `reopened` |
| `reopened` | `quick_assessment` |
| `blocked` | （无——需人工介入解除阻塞） |
| `abandoned` | （无——永久终止） |

## 输出

```text
select/
├── workflow_status.json
├── 01_候选题比较.md
├── 02_选题路线与决策.md
├── 03_人工选题决策.md       # 自动兼容投影，供未修改的写作模块读取
└── selection_handoff.json    # 与 02 的正式交接契约

handoff/
└── stage1_to_stage2.md       # 人类可读的交接文档（从 JSON + Markdown 渲染）

# 注意：01 不创建 workflow/stage_status.json。全局阶段状态由 02 启动时
# 通过 transition_global_stage.py start-stage2 一次性初始化（见 §全局阶段状态）。
```

如果目录不存在则创建。`03_人工选题决策.md` 不是独立分析阶段，不增加暂停点；只在用户确认选题后从 `02_选题路线与决策.md` 的最终决策和移交字段自动提取。

## 第一步：候选题快速拆解与比较

启动时先创建 `select/workflow_status.json`，状态设为 `initialized`。开始阅读全部题目后转入 `problem_screening`，开始五维度分析后转入 `quick_assessment`。

### 输入

- 全部题目文件；
- 附件文件及字段概况；
- 需要时读取 `../_references/selection/problem-taxonomy.md`、`../_references/selection/method-map.md` 和 `../_references/vault/vault-knowledge-guide.md`。

### 五个快速观察维度

对每道题按以下五个维度快速判断，每个维度一句话结论即可。不做复杂检索、不生成检索任务、不建立证据库。

| 维度 | 01 只需回答的问题 | 深入工作由谁承担 |
|------|------------------|-----------------|
| 背景 | 题目对象、核心任务、术语与明显专业门槛是什么？ | 02 深入问题重构 |
| 数据 | 题目附件是否可用？核心数据是否明显缺失或难以获得？ | 02 核实字段、口径、清洗与替代方案 |
| 方法生态 | 属于哪些任务类型？是否能描述一个简洁基线？ | 02 从知识库选取具体方法 |
| 类似问题 | 是否存在明显成熟套路或高度同质化风险？ | 02 进行正式方法适配与差异化设计 |
| 风险 | 最可能导致无法完赛或无法验证的事项是什么？ | 02 制定风险缓解与验证方案 |

方法生态维度只输出任务类型（预测/评价/分类/优化/仿真等）和路线类别（如"传统统计预测路线""带约束的多目标优化路线"），禁止写入"最终采用随机森林 / TOPSIS / 遗传算法"等具体模型结论。

### 定向查询的例外规则

01 不做复杂、系统或多轮检索。只有以下问题会直接影响是否选择某题时，才允许进行**一次简短定向查询或人工核实**：

- 核心数据是否真实存在或可访问；
- 某个必要专业条件是否明显不具备；
- 基线能否在比赛时间内建立；
- 关键结果是否存在任何合理的验证方式；
- 题意是否有会改变理解的重大歧义。

查询结果以"已确认 / 未确认 / 高风险"写入候选题比较。若一次核实后仍无结论，应作为风险交由团队判断，不得无限继续搜索。

### 输出

生成 `select/01_候选题比较.md`。

### 固定结构

```markdown
# 01 候选题比较

## 1. 题目速览

### 题目 A
- 题型：
- 核心交付物：
- 数据与参数：
- 主要约束：
- 最大风险：
- 方法拥挤度：
- 差异化空间：
- Vault 状态：（仅记录匹配情况，不参与拥挤度或差异化空间判断）

（其他题目同结构）

## 2. 五维度快速判断
| 题目 | 背景 | 数据 | 方法生态 | 类似问题 | 风险 |
|------|------|------|---------|---------|------|

## 3. 综合比较
| 题目 | 数据可得性 | 路线清晰度 | 完赛概率 | 差异化 | 工作量 | 综合判断 |
|------|-----------:|-----------:|---------:|-------:|-------:|----------|

## 4. 淘汰与候选
- 淘汰题目及理由：
- 进入候选的题目：
- 仍需确认的信息：
```

评分采用 1--5 分，必须同时给出文字依据。若题目接近，不得强行淘汰。

第一步完成后，更新 `workflow_status.json` 状态为 `team_discussion`。

## Gate A：团队讨论

`quick_assessment` 完成后进入 `team_discussion` 状态。AI 提示用户与队友讨论以下事项：

- 各队员对候选题的倾向与理由；
- 最大担忧与仍需确认的问题；
- 各队员可承担的工作与风险接受程度；
- 是否已形成共识或仍存在分歧。

用户确认团队讨论完成后，AI 汇总共识、分歧和风险，状态转移至 `decision_ready`（Gate A 通过）。Gate A 是人工确认闸门——不要求队友分别提交文件，不预设 `select/team/` 目录。

讨论时 AI 应区分：

| 类型 | 示例 | 处理方式 |
|------|------|---------|
| 共识 | 团队一致认为 A 的基线最明确 | 记录共同理由 |
| 事实分歧 | 是否存在可用数据 | 一次定向核实或标为未确认风险 |
| 判断分歧 | 某方案能否在比赛时间完成 | 团队基于经验与分工评估 |
| 偏好分歧 | 稳妥完赛还是尝试高创新 | 团队明确作价值选择 |
| 责任分歧 | 无人愿意承担关键任务 | 调整分工或降低适配度 |

AI 至少应提出一次反方意见：对当前热门选题说明最强反对理由、失败条件和剩余风险。

## 第二步：候选路线与 Gate B 人工决策

### 输入

- 题目原文和附件；
- `select/01_候选题比较.md`；
- 按需读取 `../_references/selection/candidate-model-catalog.md`、`../_references/selection/baseline-template.md`、`../_references/selection/anti-homogenization.md` 和 `../_references/vault/vault-knowledge-guide.md`。

### 第一次写入

选题阶段不确定具体算法、参数、迭代次数或完整实验设计；只用于判断题目路线是否可能依赖算法创新。若无法可靠判断是否需要算法对比，必须填"待确认"，由 `02contest-analysis` 最终判定；不得仅因题目表面上属于优化题就预设启用现代算法对比。

为每道候选题生成路线摘要，写入 `select/02_选题路线与决策.md`：

```markdown
# 02 选题路线与决策

## 1. 候选路线

### 候选题 A
- 核心目标：
- 核心思路：
- 基线模型方向：
- 主方案方向：
- 兜底方向：
- 各问关系：
- 关键数据：
- 最大难点：
- 预计工作量：
- 差异化来源：
- 完赛概率：
- Vault 状态及可继承启示：
- 主方案主要改进层级：模型 / 求解算法 / 混合 / 待分析阶段确认
- 是否预计需要算法对比：是 / 否 / 待确认
- 知识库检索主题：（如"小样本场景下的预测方法选择""带现实约束的多目标资源分配"）

（其他候选题同结构）

## 2. 路线比较
| 题目 | 基线可运行性 | 主方案价值 | 兜底可靠性 | 数据风险 | 时间风险 | 推荐结论 |
|------|-------------|-----------|-----------|---------|---------|----------|

## 3. 最终选题决策
- 状态：待人工确认
```

完成候选路线后（当前状态为 `decision_ready`），向用户展示核心差异并请求选择主选题。

### Gate B：最终选题确认

进入 `decision_ready` 的最低条件：

- 保留候选题均完成快速拆解；
- 已知致命风险被排除、接受或明确标记；
- 团队意见与主要分歧已记录；
- 已有可描述的基线、主方向与兜底方向；
- AI 已完成反方审查；
- 团队认为信息已足以作出人类决策。

**AI 不得自行将状态改为 `human_confirmed`。** 必须由用户明确确认。

### 第二次写入

用户确认后先更新 `workflow_status.json` 状态为 `human_confirmed`，再更新同一主文件：

```markdown
## 3. 最终选题决策
- 状态：已确认
- 主选题：
- 备选题：
- 选择理由：
- 放弃其他题目的原因：
- 确认的基线方向：
- 确认的主方案方向：
- 关键风险：
- Vault 状态：（仅记录匹配情况，不参与拥挤度或差异化空间判断）
- 决策时间：

## 4. 向 02contest-analysis 移交
- 必须保留的题面约束：
- 需要进一步数学化的问题：
- 数据缺口：
- 路线边界：
- 可继承的结构参考：
- 知识库检索主题：
```

随后自动生成兼容文件 `select/03_人工选题决策.md`：

```markdown
---
generated_projection: true
source_file: select/02_选题路线与决策.md
source_sha256: "源文件原始字节的64位SHA-256"
generated_at: "ISO-8601时间"
manual_edit: forbidden
---

# 03 人工选题决策
- 状态：已确认
- 竞赛类型：
- 论文语言：
- 主选题：
- 备选题：
- 子题数量：
- 选择理由：
- 基线方向：
- 主方案方向：
- 关键风险：
- Vault 状态：（仅记录匹配情况，不参与拥挤度或差异化空间判断）
- 决策时间：
```

该文件当前无活跃消费方（05/06/07 已迁移至直接读取 `select/02_选题路线与决策.md`）。保留生成仅用于可能的旧版本写作模块兼容。不要在其中重复候选题比较和完整路线。

每次 `02_选题路线与决策.md` 发生变化都必须重新生成兼容文件并更新 `source_sha256`。禁止单独修改兼容文件；发现哈希不一致时，将其视为过期而不是继续向下游传递。

## 第三步：生成交接契约

Gate B 通过且状态为 `human_confirmed` 后，生成 `select/selection_handoff.json`：

```json
{
  "schema_version": "1.0",
  "selection_run_id": "select_YYYYMMDD_001",
  "selection_status": "human_confirmed",
  "handoff_status": "ready",
  "selected_problem": {"problem_id": "B", "problem_title": "..."},
  "human_confirmation": {
    "confirmed": true,
    "confirmed_by": ["用户"],
    "confirmed_at": "YYYY-MM-DDTHH:MM:SS+08:00"
  },
  "selection_rationale": ["理由1", "理由2"],
  "method_ecology": {
    "task_types": ["优化", "预测"],
    "baseline_feasibility": "基线可基于题给数据直接建立",
    "homogeneity_risk": "中等——该题常见套路为贪心+局部搜索",
    "knowledge_queries": [
      "小样本场景下的预测方法选择",
      "带现实约束的多目标资源分配"
    ]
  },
  "baseline_direction": {"objective": "…", "route_summary": "…"},
  "main_direction_candidates": [{"objective": "…", "route_summary": "…"}],
  "fallback_direction": {"trigger": "…", "route_summary": "…"},
  "known_risks": ["核心数据存在少量缺失值"],
  "unverified_assumptions": ["假设各指标相互独立"],
  "analysis_mandatory_checks": [
    "核实附件中字段 X 的单位和口径",
    "确认约束 Y 的优先级顺序"
  ],
  "rejected_problems": [
    {"problem_id": "A", "reason": "核心数据无法获取"}
  ]
}
```

交接包不得包含 `selected_model` 或等效的提前锁定模型字段。具体模型由 02 选择。

### Markdown 与 JSON 的一致性

`01_候选题比较.md`、`02_选题路线与决策.md`、`03_人工选题决策.md` 和 `selection_handoff.json` 的关键字段必须一致。若发现不一致：流程进入 `blocked`，不得移交 02；以已冻结的 JSON 作为机器侧正式交接结论。需要变更时，必须重开选题运行（`reopened`）、重新人工确认并生成新 handoff，不得直接修改单个文件。

### 冻结

handoff 生成后，更新 `workflow_status.json` 状态为 `handoff_complete`。关键选题文件视为已冻结。后续如需修改，必须将状态转为 `reopened`，旧文件标记 `stale` 或 `superseded`，记录修改原因；禁止无痕覆盖。

### 生成人类可读交接文档

`selection_handoff.json` 生成后，从 JSON + `select/02_选题路线与决策.md` 的移交章节（§4）自动渲染 `handoff/stage1_to_stage2.md`。目录 `handoff/` 不存在时自动创建。

```markdown
# 阶段一→二移交

## 最终决策
- 主选题：（来自 selected_problem）
- 备选题：（来自 selection_rationale 上下文）
- 决策状态：已确认

## 已确认路线
- 基线方向：（来自 baseline_direction）
- 主方案方向：（来自 main_direction_candidates）
- 兜底方向：（来自 fallback_direction）
- 各问基本关系：（来自 02_选题路线与决策.md §4）

## 知识库检索主题
- （来自 method_ecology.knowledge_queries）

## 必须保留的题面约束
（来自 02_选题路线与决策.md §4 "必须保留的题面约束"）

## 路线边界
- 阶段二可以细化：（来自 02_选题路线与决策.md §4 "路线边界"）
- 阶段二不得擅自改变：
- 已明确放弃的路线：（来自 rejected_problems）

## 关键题意判断
（来自 02_选题路线与决策.md §4 "需要进一步数学化的问题"）

## 数据与资料
- 已有数据：
- 仍缺数据：（来自 02_选题路线与决策.md §4 "数据缺口"）
- 外部资料与可信度限制：

## 阶段二待完成事项
- 待数学化内容：
- 待验证假设：（来自 unverified_assumptions）
- 待确认数据口径：
- 待设计检验：

## 权威文件
- select/selection_handoff.json（机器校验锚点——不一致时以此为准）
- select/02_选题路线与决策.md
- select/01_候选题比较.md
```

两者信息同源——Markdown handoff 从 JSON 和现有 Markdown 的移交章节自动渲染，不引入新的信息源。不一致时以 JSON 为准。

### 全局阶段状态：01 不接触

**01 不创建、不修改 `workflow/stage_status.json`。** 选题是独立前置工作流，全局阶段状态由阶段二启动时（`02contest-analysis` 的 `start-stage2`）一次性初始化。01 完成后项目中的 `workflow/stage_status.json` 应不存在，这属于预期行为。

`workflow/` 目录、`stage_status.json` 及其 `GLOBAL_STAGE_STATUS` 登记，全部由阶段二/阶段三的确定性脚本负责：

- `start-stage2`（02 启动）：初始化 `stage1=passed`、`current_stage=stage2`、`stage2=running`、`stage3=pending`、`active_mode=undetermined`；
- `finalize_stage2.py prepare/confirm`（阶段二收尾）：写 `stage2=review/passed` 并推导稳定 `active_mode`；
- `transition_global_stage.py`（阶段三切换与 reopen/resume）。

若 01 检测到项目已存在 `workflow/stage_status.json`（如恢复旧项目），不得修改或删除它，仅将其作为"阶段二可能已启动"的提示。

## 选题边界

本阶段不要输出以下内容：

- 完整决策变量、目标函数和约束公式；
- 参数默认值和候选值；
- 具体程序库、求解器和算法配置；
- 每问详细执行步骤；
- 精确图表数量和文件名；
- 完整模型检验方案；
- 风险的具体触发阈值和截止时间。

## 完成条件

- [ ] `workflow_status.json` 状态为 `handoff_complete`；
- [ ] 三份 Markdown 文件存在且字段完整；
- [ ] 兼容文件 `03_人工选题决策.md` 已从最终决策自动生成；
- [ ] 候选路线均包含基线、主方案和兜底方向；
- [ ] Gate A（团队讨论）和 Gate B（人工选题确认）均已通过；
- [ ] `selection_handoff.json` 存在且字段完整，不含 `selected_model`；
- [ ] Markdown 与 handoff JSON 关键内容一致；
- [ ] `handoff/stage1_to_stage2.md` 已生成；
- [ ] 未创建或修改 `workflow/stage_status.json`（01 不接触全局阶段状态，由 02 启动时初始化）；
- [ ] AI 反方审查已完成并记录。

完成后输出移交摘要并停止。**不再自动启动 `02contest-analysis`。** 用户应在独立对话中，以 `selection_handoff.json` 为输入手动触发主工作流。

## 重新选题

主工作流尚未启动时：状态转为 `reopened`，旧 handoff 标记 `stale`，重新讨论并生成新 handoff。

主工作流已启动后：重新选题属于异常操作。必须保留原 MainFlow run 并标记 `abandoned`（不删除），新建 Selection Run，重新确认并生成新 handoff，再创建新 MainFlow Run。不得覆盖原题的分析、代码、图表或论文产物。
