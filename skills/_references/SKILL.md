# _references

本文件夹是共享规范知识库，不是可独立执行的 skill。

其他 skills 在需要领域判断时会读取以下文件中的相关小节。请勿手动触发此 skill。

## 目录结构

参考文件按领域分组存放，各 skill 通过 `../_references/<目录>/<文件>` 相对路径按需读取。

```text
_references/
├── SKILL.md            # 本索引
├── selection/          # 选题与路线知识（01contest-select、02contest-analysis）
├── model-guides/       # 模型族防错指南（02contest-analysis、03model-solve）
├── solving/            # 求解工程（03model-solve）
├── writing/            # 论文写作与编译（05paper-write、06paper-review、07paper-polish）
├── vault/              # Obsidian Vault 知识库扫描（01/02/05）
├── maintenance/        # 维护脚本（手动执行）
├── paper-contracts/    # 论文写作 JSON Schema（05/06/07）
└── workflow-contracts/ # 工作流契约 JSON Schema 与登记脚本（跨阶段）
```

## selection/ — 选题与路线

| 文件 | 内容 | 主要使用方 |
|---|---|---|
| `problem-taxonomy.md` | 11 类题型识别信号、差异化杠杆、易栽坑 | 02contest-analysis |
| `method-map.md` | 问题症状 → Baseline → 强路线 → 求解 → 验证映射表 | 02contest-analysis, 01contest-select |
| `candidate-model-catalog.md` | 按题型快速圈定候选模型族 | 01contest-select |
| `baseline-template.md` | 基线方案设计模板——Day 1 可跑通的简化版 | 01contest-select, 02contest-analysis |
| `combat-sheet-template.md` | 作战单字段模板——每问 16 字段直接可执行 | 02contest-analysis, 03model-solve |
| `fallback-template.md` | 兜底方案三要素（触发条件+替代动作+截止时间）、翻转条件示例 | 01contest-select, 03model-solve |
| `engineering-gate.md` | 工程可行性 7 闸门、Day-One Baseline 要求 | 01contest-select, 03model-solve |
| `anti-homogenization.md` | 反同质化致命信号、治疗方案、各模型族证伪测试 | 01contest-select, 02contest-analysis |

## model-guides/ — 模型族防错

| 文件 | 内容 | 主要使用方 |
|---|---|---|
| `evaluation-model-guide.md` | 评价类模型选型、防错、验证 | 02contest-analysis, 03model-solve |
| `prediction-model-guide.md` | 预测类模型选型、防错、验证 | 02contest-analysis, 03model-solve |
| `optimization-model-guide.md` | 优化类模型选型、防错、验证 | 02contest-analysis, 03model-solve |
| `mechanism-model-guide.md` | 机理/动力学模型选型、防错、验证 | 02contest-analysis, 03model-solve |

## solving/ — 求解工程

| 文件 | 内容 | 主要使用方 |
|---|---|---|
| `coding-pitfalls.md` | 编码阶段常见错误与规避 | 03model-solve |

## writing/ — 论文写作与编译

| 文件 | 内容 | 主要使用方 |
|---|---|---|
| `chapter-guide.md` | 论文章节写作目的、字数、扣分原因 | 05paper-write, 06paper-review, 07paper-polish |
| `latex-structure.md` | LaTeX 命令速查、公式/图/表标准写法 | 05paper-write, 06paper-review |
| `paper-writing/writing-rules.md` | 写作质量规范：反提纲、公式五段式、图表闭环、归因措辞、LaTeX 源码生成 | 05paper-write(强制), 06paper-review(对照), 07paper-polish(检查) |

## vault/ — Vault 知识库扫描

| 文件 | 内容 | 主要使用方 |
|---|---|---|
| `vault-knowledge-guide.md` | 本地知识库路径、五道防重复闸门、四层扫描与人工确认 | 01contest-select, 02contest-analysis, 05paper-write |
| `vault/vault_search.py` | 离线检索、分轮复查与索引自检，详见[检索指南](vault/vault-knowledge-guide.md) | 00doctor, 01contest-select, 02contest-analysis, 05paper-write |

## maintenance/ — 维护脚本

| 文件 | 内容 | 主要使用方 |
|---|---|---|
| `check-vault-consistency.ps1` | 检查 Vault 目录、题型卡、方法映射覆盖状态和作战单字段版本 | 维护时手动执行 |

## paper-contracts/ — 论文写作契约

| 文件 | 内容 | 主要使用方 |
|---|---|---|
| `paper_plan.schema.json` | paper_plan.json（结构、证据与声明合同 v2.0，不含正文）Schema | 05paper-write |
| `revision_request.schema.json` | 返修请求 REVISION_REQUEST.json Schema（19 类 B 问题，1.0/1.1 兼容） | 05paper-write, 06paper-review |
| `compile_report.schema.json` | 06 编译与验收报告 Schema（pre/post-polish 模式，含 TeX/PDF 哈希与逐页视觉状态） | 06paper-review, 07paper-polish |
| `polish_report.schema.json` | 07 润色报告 Schema（source/polished TeX 哈希 + post-polish 验收状态） | 07paper-polish, 06paper-review |

## workflow-contracts/ — 工作流契约

| 文件 | 内容 | 主要使用方 |
|---|---|---|
| `selection_handoff.schema.json` | 01→02 选题交接契约 Schema——字段、类型、禁止提前锁定模型 | 01contest-select, 02contest-analysis |
| `stage_status.schema.json` | 全局三阶段状态 Schema——current_stage、各阶段状态枚举、active_mode | 01contest-select, 02contest-analysis, 05paper-write, 06paper-review, 07paper-polish |
| `workflow_status.schema.json` | 求解工作流状态 Schema | 03model-solve |
| `artifacts_manifest.schema.json` | 产物清单 Schema | 03model-solve, 04sci-plot |
| `plot_tasks.schema.json` | 绘图任务清单 Schema | 03model-solve, 04sci-plot |
| `charts_manifest.schema.json` | 图表清单 Schema | 04sci-plot |
| `contract-guide.md` | 契约总览、哈希与失效规则、中文动作名映射 | 03model-solve, 04sci-plot |
| `stage2-finalization.md` | 阶段二完成条件、二→三交接、状态登记和完整契约校验的唯一收尾规范 | 阶段二全局收尾、05paper-write 前置检查 |
| `register_global_stage_status.py` | 全局阶段状态变更后的哈希登记、旧版本归档与幂等更新 | 所有会写入 workflow/stage_status.json 的 skills |
| `transition_global_stage.py` | 全局阶段状态唯一通用变更入口：允许转换表、原子写入、双状态协调（reopen/resume）、自动登记 | 01contest-select, 02contest-analysis, 05paper-write, 06paper-review, 07paper-polish |
| `finalize_stage2.py` | 阶段二收尾：prepare（生成交接+登记+stage2=review）与 confirm（人工确认+stage2=passed）分离 | 阶段二收尾、05paper-write 前置 |
| `migrate_workflow_status_12.py` | workflow_status 1.1→1.2 显式迁移（加 reopened 枚举；reopen_context 仅保留关联 reopen_id，恢复上下文由全局持有），不改变状态 | 03model-solve（重开前迁移） |
| `smoke_register_global_stage_status.py` | 登记脚本的冒烟测试 | 维护时 |

## 使用约定

- 各 skill 通过 `../_references/<目录>/<文件>` 相对路径按需读取，不得在 SKILL.md 中复制本库内容。
- 新增参考文件时按领域放入对应子目录，并同步更新本索引。
- 模型族指南（`model-guides/`）引用 `../selection/candidate-model-catalog.md` 做候选族初筛；`candidate-model-catalog.md` 反向引用 `../model-guides/` 做深读。两目录互为上下游，移动任一文件时必须同步更新互引。
- 脚本类引用（如 `validate_workflow_contracts.py`、`validate_paper_plan.py`）使用共享 skill 根定位 `workflow-contracts/` 与 `paper-contracts/`，移动这两个目录会破坏脚本，需同步更新脚本内路径常量。
