# 技能与产物速查

[返回首页](../README.md) · [协作流程图](../assets/workflow.svg) · [操作步骤](getting-started.md) · [排查问题](faq.md)

下表以比赛目录为起点列出文件位置。点击技能名可查看详细说明。两个编号为 04 的技能可以按需选用，一个绘制数据图，另一个绘制思路图。

| 技能 | 什么时候用 | 重点检查 |
|---|---|---|
| [00doctor](../skills/00doctor/SKILL.md) | 首次安装或换电脑 | Python 路径及各项能力的检查结果 |
| [00longrun-guard](../skills/00longrun-guard/SKILL.md) | 预计超过 30 分钟或脱离会话运行的任务 | Windows 监控记录、进度和异常通知 |
| [01contest-select](../skills/01contest-select/SKILL.md) | 比较赛题、记录参赛队的选题理由 | `select/selection_handoff.json` |
| [02contest-analysis](../skills/02contest-analysis/SKILL.md) | 确定各问目标、数据处理和验证口径 | `analysis/02_求解规格.md` |
| [03model-solve](../skills/03model-solve/SKILL.md) | 先求解基线，经参赛队确认后再按需运行主方案 | `solve/workflow_status.json` 和 `solve/artifacts_manifest.json` |
| [04sci-plot](../skills/04sci-plot/SKILL.md) | 把计算结果绘成科研图 | `plot/` 下的 PNG、FIG 和 `charts_manifest.json` |
| [04mind-plot](../skills/04mind-plot/SKILL.md) | 表达问题依赖、建模路线或算法流程 | `Mind/` 下的 PPTX、PNG 和 `mind_manifest.json` |
| [05paper-write](../skills/05paper-write/SKILL.md) | 根据确认的结果拟定框架，撰写正文和摘要 | `write/main.tex` 与各章节 |
| [06paper-review](../skills/06paper-review/SKILL.md) | 润色前初审、润色后复核 | `write/COMPILE_REPORT.md` 和对应的 JSON |
| [07paper-polish](../skills/07paper-polish/SKILL.md) | 提出修改建议，逐条确认后润色 | `write/main_polished.tex` 与 `write/POLISH_REPORT.json` |

## 同一技能为什么会出现两次

- `03model-solve` 先完成基线求解。参赛队可以在检验通过后直接采用基线，也可以继续运行主方案。两次求解之间需要参赛队明确选择。
- `06paper-review` 第一次检查初稿 `main.pdf`，第二次在润色后检查 `main_polished.pdf`。初稿通过验收后，润色版仍需重新编译和逐页复核。

论文框架由 `05paper-write` 在写作过程中生成。若直接采用基线，写作时使用基线结果与共享数据。若完成主方案或基线精修，则根据确认后的结果和对比材料写作。

## 各阶段如何交接

**选题后**　打开 `handoff/stage1_to_stage2.md`，核对题号、路线、已知限制和待解决问题。

**写作前**　打开 `handoff/stage2_to_stage3.md`，核对各问最终采用的方案和证据来源。对应的 JSON 文件记录了数据和图表的路径及哈希。若替换过文件，请重新核对结果并更新交接记录。

**提交前**　对照 `write/COMPILE_REPORT.md` 查看 `write/main_polished.pdf`。阶段状态以 `workflow/stage_status.json` 为准。参赛队如需换电脑继续修改论文，请保留整个比赛目录，确保能找到源码、计算结果和引用的图表。

## 维护者检查

参赛队运行[核心测试](installation.md)即可。仅当本机另有 `.agent-skills` 共享安装源，且 Claude、Codex、Qoder、WorkBuddy 四端均已连接时，才在仓库根目录额外执行以下命令。

```powershell
& .\.venv\Scripts\python.exe skills/_references/workflow-contracts/release_check.py --check-junctions
```

这项附加检查会核对本机四个客户端的安装链接。仓库测试通过后，每篇论文仍需单独验收。
