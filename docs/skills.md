# 技能与产物速查

[返回首页](../README.md) · [操作步骤](getting-started.md) · [排查问题](faq.md)

表中的产物路径相对于比赛目录。点击技能名可查阅该模块的完整执行规则。两个 04 分别处理数据图和思路图，按需要调用。

| 技能 | 什么时候用 | 重点检查 |
|---|---|---|
| [00doctor](../skills/00doctor/SKILL.md) | 首次安装或换电脑 | Python 路径及各项能力的检查结果 |
| [00longrun-guard](../skills/00longrun-guard/SKILL.md) | 预计超过 30 分钟或脱离会话运行的任务 | Windows 监控记录、进度和异常通知 |
| [01contest-select](../skills/01contest-select/SKILL.md) | 比较赛题、记录团队决策 | `select/selection_handoff.json` |
| [02contest-analysis](../skills/02contest-analysis/SKILL.md) | 确定各问目标、数据处理和验证口径 | `analysis/02_求解规格.md` |
| [03model-solve](../skills/03model-solve/SKILL.md) | 运行基线、比较主方案、记录检验 | `solve/workflow_status.json` 和 `solve/artifacts_manifest.json` |
| [04sci-plot](../skills/04sci-plot/SKILL.md) | 把计算结果绘成科研图 | `plot/` 下的 PNG、FIG 和 `charts_manifest.json` |
| [04mind-plot](../skills/04mind-plot/SKILL.md) | 表达问题依赖、建模路线或算法流程 | `Mind/` 下的 PPTX、PNG 和 `mind_manifest.json` |
| [05paper-write](../skills/05paper-write/SKILL.md) | 根据确认的结果安排论文结构和正文 | `write/main.tex` 与各章节 |
| [06paper-review](../skills/06paper-review/SKILL.md) | 润色前初审、润色后复核 | `write/COMPILE_REPORT.md` 和对应的 JSON |
| [07paper-polish](../skills/07paper-polish/SKILL.md) | 逐条审阅并应用语言修改 | `write/main_polished.tex` 与 `write/POLISH_REPORT.json` |

## 队友接手时先看什么

**选题交给建模队员**　打开 `handoff/stage1_to_stage2.md`，核对题号、路线、已知限制和待解决问题。

**求解交给论文队员**　打开 `handoff/stage2_to_stage3.md`，核对各问最终采用的方案和证据来源。交接 JSON 记录文件指向及哈希，随意替换数据或图表会导致后续校验失败。

**终稿交给提交人**　对照 `write/COMPILE_REPORT.md` 查看 `write/main_polished.pdf`。阶段状态以 `workflow/stage_status.json` 为准。传递项目时保留完整目录结构，不要只发一份 PDF 给下一位需要继续运行工作流的队友。

## 维护者检查

普通用户运行[核心测试](installation.md)即可。仅当本机另有 `.agent-skills` 共享安装源，且 Claude、Codex、Qoder、WorkBuddy 四端均已连接时，才在仓库根目录额外执行以下命令。

```powershell
& .\.venv\Scripts\python.exe skills/_references/workflow-contracts/release_check.py --check-junctions
```

这项附加检查读取当前用户目录下的安装链接。仓库测试验证当前源码，两者均不能替代具体论文的验收。
