---
name: 04sci-plot
description: >
  用 MATLAB 为数学建模竞赛生成学术科研图表。适用于折线、柱状、热力图、相关矩阵、
  散点回归、箱线图、预测对比、聚类、3D 曲面、残差和敏感性图。读取 03model-solve
  生成的绘图任务与 CSV，输出 PNG、可编辑 FIG、charts_manifest.json 和产物登记。
  仅在用户明确要求绘图时执行，不由求解模块自动调用。
---

# MATLAB 科研绘图

## 调用边界

- 仅在用户明确要求绘图、可视化或调用本 Skill 时执行。
- 基线模式读取 `solve/plot_tasks_baseline.json`；终稿模式读取 `solve/plot_tasks_outcome.json`。
- 绘图完成后停止，不自动进入主方案或写作模块。
- 绘图不得修改 `solve/workflow_status.json`，连 `updated_at` 也不得改变。
- 读取 `../_references/workflow-contracts/contract-guide.md` 和相关 Schema。

## 按需读取参考

- 生成任何 MATLAB 绘图代码前，完整读取 `references/matlab-code-templates.md`。
- 选择或实现具体图型时，读取 `references/chart-examples.md` 中对应章节。
- 需要自行选图、数据结构不清或任务字段与 CSV 不一致时，完整读取 `references/chart-selection-rules.md`，并使用 `scripts/profile_plot_data.m` 与 `scripts/select_chart_family.m`。
- FIG 不可见、打不开、乱码或裁切时，读取 `references/fig-troubleshooting.md`。

## 输入

- 对应模式的 `solve/plot_tasks_*.json`；
- `solve/artifacts_manifest.json`；
- 任务引用的 CSV；
- 各问数值结果报告；
- `analysis/02_求解规格.md` 中”结果—证据需求”（§13）。

任务清单不存在时，可以根据 CSV 和结果报告设计图表，但必须先明确每张图的论证角色，并补齐兼容的绘图任务记录。

终稿任务读取 `core_claim`、`evidence_role`、`data_semantics`、`panel_plan`、`width_hint`、`vector_export` 与语义命名对象 `naming`。新 1.1 任务的正式图题为 `naming.caption`，必须符合”研究对象/影响因素 + 作用关系/分析目的 + 核心指标”；`recommended_chart` 和输出 `type` 仅表示实现图型，不得写入图题。旧 1.0 任务可回退使用 `caption_hint`，但必须在出图报告中记录迁移警告；复合图在缺少 `panel_plan` 时，必须在出图报告中补写各 panel 的独有问题。

比较类任务额外读取以下可选字段，用于确定归因范围和论证边界：

```json
{
  “comparison_level”: “overall | model | solver | attribution”,
  “claim_scope”: “overall_gain | model_gain | solver_gain”,
  “comparison_mode”: “C0 | C1 | C2 | C3”
}
```

- `comparison_level`：该图比较的层级——整体方案、模型、算法或分层归因
- `claim_scope`：该图支持的结论范围
- `comparison_mode`：产生该图数据的实验模式

出图时，图表标题、图例和配色应根据 `comparison_level` 区分比较对象（如基线用中性灰，主方案用蓝色系），且同一论证对象的 `chart_id` 在基线和终稿模式间保持不变。

## 强制视觉规范

- 使用 `sci_plot_style.m` 统一字体、配色、字号和尺寸。
- PNG 为 300 DPI、白底；MATLAB 模式同时输出同名 FIG。
- 基准字号 16 pt；轴标签 16 pt；刻度、图例和数据标注 14 pt；分区标签与必要的图内轴标题 18 pt。论文正式图题仍置于正文图注，不写入图片。
- 同一变量或类别跨图保持相同颜色。
- 不使用高饱和彩虹色，不依赖第三方主题包。
- 图内不写论文图名；只允许必要的 `(a)`、`(b)` 分区标签。
- 中文标签默认使用 MATLAB `tex`；纯公式确认正常后才使用 `latex`。
- 不依赖交互点击，所有图片必须由脚本重复生成。
- 非必要不引入额外 Toolbox；需要时说明依赖并提供基础 MATLAB 兜底。

### 竞赛终稿图规范

- 按最终单栏论文中的实际插入尺寸设计，不按屏幕大小或期刊双栏尺寸判断可读性。`width_hint` 为 `half`、`wide`、`full` 时，分别使用样式模板的对应画布尺寸。
- 先确定 `core_claim`，再选图型。复合图各 panel 必须分别回答总体格局、关键差异、变量关系或可信度验证中的不同问题；不因图型不同而重复同一证据。
- 主方案使用蓝色系，基线使用中性灰或低饱和对照色，正向改善使用绿色，风险或下降使用红色；同一对象跨图不换色。绿色和红色只表达有方向性的语义。
- 默认移除上、右边框并弱化网格线；图例放在空白区或独立区域。坐标范围贴近数据，避免无意义地扩至零或固定上限。
- 小样本比较图优先叠加原始点及误差线或置信区间；热图只用于矩阵或连续结构，表达正负偏离时使零点位于发散色带中心。
- 小写粗体 panel 标签位置统一。图内仅保留变量、单位、必要阈值和必要统计标记，不写论文图题或解释性段落。

## 路径与命名

| 模式 | 输入 CSV | 输出图表 | 文件名 |
|------|---------|---------|--------|
| 基线 | `solve/qX/baseline/*.csv` | `plot/baseline/qX/` | `chart_id_file_slug_baseline.fig/png` |
| 终稿 | `solve/qX/outcome/*.csv` | `plot/outcome/qX/` | `chart_id_file_slug.fig/png` |
| 共享数据准备 | `solve/data/shared/*.csv` | `plot/baseline/data/` | `chart_id_file_slug.fig/png` |
| 方案专属数据准备 | `solve/data/baseline/*.csv` / `solve/data/outcome/*.csv` | `plot/baseline/data/` / `plot/outcome/data/` | `chart_id_file_slug_baseline.fig/png` / `chart_id_file_slug.fig/png` |
| 模型检验 | `solve/test/outcome/*.csv` | `plot/outcome/test/` | `chart_id_file_slug.fig/png` |

FIG 与 PNG 同名、同目录。跨模型强制契约只有 PNG 和 `charts_manifest.json`；FIG 是 MATLAB Skill 的附加可编辑交付物。仅当终稿任务 `vector_export=true` 时，额外生成同名 PDF 并登记为可选产物；不默认生成 PDF 或 SVG。

`chart_id` 是稳定身份，基线与终稿同一论证对象必须复用；`file_slug` 仅为简短语义短语。图题不写”柱状图、折线图、热力图”等实现方式，相关矩阵、网络拓扑、空间分布等图型本身就是研究对象的例外除外。

## Manifest 契约

每个输出目录必须生成 `charts_manifest.json`：

- `file` 指向 PNG 文件名，不含目录；
- `data_source` 指向 CSV 文件名，不含目录；
- 新 1.1 manifest 必须通过 `charts_manifest.schema.json`，并包含 `chart_id`、`type`、`caption`、`argument_role`、`core_claim`、`evidence_role`、`width_hint` 与完整 `naming`；
- `caption` 是正式论文图题，必须等于 `naming.caption`；旧 manifest 的 `caption_hint` 只作兼容回退；
- 基线和终稿的同一张图保持相同 `chart_id`；
- FIG 不增加 `editable_file` 字段。
- 可选 PDF 不改变 `file` 字段，也不增加下游依赖；只在 `artifacts_manifest.json` 中以 `kind=pdf` 登记。

完整 MATLAB 写入方式见 `references/matlab-code-templates.md`。

## 执行流程

1. 确认用户明确调用，并判定基线、终稿、共享数据准备、方案专属数据准备或检验模式；`paper_preparation.strategy=none` 时不创建共享数据准备图。
2. 读取任务清单、产物清单、CSV 和结果报告。
3. 用 `validate_workflow_contracts.py plot` 验证 Schema、产物引用、路径和 CSV 必需列。
4. 对每个任务运行 `profile_plot_data.m`；将 `data_semantics` 作为科学语义来源，CSV 画像只作为结构核对。若二者冲突，停止自动定稿并记录警告。
5. 使用 `select_chart_family.m` 输出主选、候选和拒绝理由。根据 `purpose`、`argument_role`、`core_claim`、`evidence_role`、画像和规则选择图型；审核 `naming.caption` 是否说明对象、关系和核心指标，复合图先写 panel 分工。
6. 用 `write_plot_decisions.m` 在输出目录生成 `plot_decisions.json`，记录画像、候选、拒绝理由、图题、核心结论、警告和降级动作。
7. 读取所需参考文件，生成完整、独立、可由 `matlab -batch` 执行的代码，并按 `width_hint` 设定画布尺寸。
8. 创建目标目录，逐图生成 FIG 和 PNG；仅为 `vector_export=true` 的终稿图生成 PDF。
9. 对每对 PNG/FIG 运行 `validate_plot_output.m`，并检查中文、裁切、最终插入尺寸、灰度和语义边界。
10. 生成各目录 `charts_manifest.json` 和集中出图报告，并运行 `validate_workflow_contracts.py charts` 校验语义图题、稳定图号和 PNG 文件名。
11. 将脚本、PNG、FIG、可选 PDF、`plot_decisions.json`、报告和 manifest 登记到 `solve/artifacts_manifest.json`。
12. 使用 `--require-outputs` 验证所有 `required=true` 任务均有当前 PNG 产物。
13. 比较绘图前后的 `workflow_status.json`，确认内容完全未变。
14. 报告输出位置并停止。

如果共享校验脚本不在项目目录，使用其绝对路径并通过 `--project-root` 指定比赛项目根目录。

## 产物登记

- PNG：`kind=png`、`phase=plot`；
- FIG：`kind=fig`、`phase=plot`；
- PDF：仅 `vector_export=true` 时登记为 `kind=pdf`、`phase=plot`；
- MATLAB 脚本：`kind=code`、`phase=plot`；
- `charts_manifest.json`：`kind=manifest`、`phase=plot`；
- `plot_decisions.json`：`kind=report`、`phase=plot`；
- 出图报告：`kind=report`、`phase=plot`。

每个产物记录 SHA-256、producer、source_artifacts、created_at 和 status。重画时旧记录改为 `stale`，新版本登记为 `current`，不得删除旧记录。

## 基线与终稿规则

基线出图只在求解状态为 `baseline_review` 且用户明确选择绘图时进行。完成后状态仍为 `baseline_review`。

终稿出图只在主方案和检验完成且用户明确要求时进行。终稿复用基线的样式函数、变量颜色和 `chart_id`，不得另建一套视觉系统。

## 验收

- 所有 `required=true` 的任务均有图片；
- 每张 MATLAB 图存在同名 FIG 和 PNG；
- PNG 为 300 DPI、非空、可读、无乱码和裁切；
- FIG 可重新打开并显示完整；
- 按 `width_hint` 的最终单栏插入尺寸预览后，文字、刻度、图例和单位仍可读，且标签、标注、误差线和图例没有遮挡；
- 灰度预览下，类别仍可由线型、点型、纹理或明度区分，不能只依赖颜色；
- 每张图能直接支持 `core_claim`，且 `caption`、`core_claim`、正文论证角色不矛盾；复合图各 panel 的问题不重复；
- 每个输出目录存在 `plot_decisions.json`；其主选图型符合 `data_semantics` 与数据画像，冲突和降级已说明；
- 图内无论文图名；
- `charts_manifest.json` 与 PNG 数量、名称和 `chart_id_file_slug` 规则一致；
- 同一变量跨图颜色一致；
- MATLAB 脚本可无交互批量执行；
- 所有产物已登记且 SHA-256 一致；
- `workflow_status.json` 未被修改。

FIG 验收失败时读取 `references/fig-troubleshooting.md` 后修复并重新生成。

## 后续衔接

基线或终稿出图完成后只报告产物位置并停止。用户可另行决定继续求解、补图、暂停或启动写作模块。
