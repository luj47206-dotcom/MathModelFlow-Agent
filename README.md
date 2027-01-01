# MathModelFlow-Agent

![公开测试阶段 Alpha](assets/status.svg) ![已测 Python 3.11](assets/python.svg) [![MIT 许可证](assets/license.svg)](LICENSE)

**MathModelFlow-Agent 是一套面向参赛队的数学建模辅助系统。** 智能体（Agent）阅读赛题和附件后，会结合比赛时限和参赛队熟悉的方法，比较各题的难点，判断现有数据能否支撑建模与验证，并给出选题建议。选定题目后，Agent 会逐问梳理解题思路，通过示例方案说明模型有哪些假设、需要哪些数据、如何检验结果。

**选哪道题、用什么方法、是否继续优化，都由参赛队决定。** Agent 先运行基线方案，参赛队审查结果后，再决定是否开展主方案求解。写作时，Agent 依据参赛队确认的结果整理图表、撰写正文并检查排版，最终由参赛队审定提交稿。

[完整案例](examples/microgrid/README.md) · [数学建模知识库](knowledge-base/README.md) · [协作流程](#参赛队与辅助系统如何协作) · [基线的作用](#为什么先做基线) · [项目安装](#项目安装) · [第一次使用](#第一次使用) · [分阶段操作指南](docs/getting-started.md) · [常见问题](docs/faq.md)

## 真实赛题案例

**光伏预报更准，微网就能少花钱吗？** 在 2026 年本科组 C 题《微网与外部电网电力调控策略》中，参赛队需要决定提前买多少电、何时给电池充放电，以及收到新预报后要不要调整购电计划。

为了看清新预报的作用，Agent 比较了两套都允许日内改购的策略。一套沿用零点预报，另一套接收后续预报。按固定电价回放 334 天，更新预报共节省 **3.27 万元**。但在预报误差下降的 303 天里，有 **111 天**反而多花了钱。

| 电池在什么时候充放电？ | 日前方案从 R2 改到 R4，哪些天多花了钱？ |
|:---:|:---:|
| [![重复日的充放电量和储电量](examples/microgrid/figures/storage.png)](examples/microgrid/figures/storage.png) | [![固定价日前方案逐日对照，285 天节费，49 天增费](examples/microgrid/figures/daily-savings.png)](examples/microgrid/figures/daily-savings.png) |
| **预报更准的那天，电费降了吗？** | **预报持续偏低，结果会怎样？** |
| [![红色三角表示预报更准但电费更高的日期](examples/microgrid/figures/accuracy-cost.png)](examples/microgrid/figures/accuracy-cost.png) | [![日内光伏预报下调 5% 后，两种电价下均转为增费](examples/microgrid/figures/forecast-bias.png)](examples/microgrid/figures/forecast-bias.png) |

以 7 月 6 日为例，两套策略都没有紧急补购。新预报让平均绝对误差从 166.67 kW 降到 113.02 kW，调整合约却多花了 2,291.67 元。参赛队可以沿着这笔账，核对模型、图表和论文里的解释。

[完整建模过程](examples/microgrid/README.md) · [35 页论文](examples/microgrid/paper.pdf) · [求解源码](examples/microgrid/support/code/) · [复算指南](examples/microgrid/reproduction.md) · [下载案例](https://github.com/luj47206-dotcom/MathModelFlow-Agent/releases/download/v0.3.0/microgrid.zip)

## 数学建模知识库

参赛队可以按问题查找建模方法。例如，微网案例需要判断光伏预报是否值得采用。检索工具会列出候选组件，说明各自的适用条件和风险。参赛队核对后，再决定如何用实际购电账单检验预报的价值。

通用版收录 **19 类题型、61 张方法卡、432 张组件卡**，支持离线检索和直接阅读。每张组件卡都标注了核验状态。设置 `VAULT_ROOT=@bundled` 即可在工作流中启用。

[浏览知识库](skills/_references/vault/knowledge/README.md) · [运行检索示例](knowledge-base/README.md) · [下载独立版](https://github.com/luj47206-dotcom/MathModelFlow-Agent/releases/download/v0.3.0/knowledge-base.zip)

## 参赛队与辅助系统如何协作

![参赛队与辅助系统协作流程。参赛队选题并确定方案，审查基线后决定是否运行主方案，核对图表和结果后开始写作，最后复核并提交作品。](assets/workflow.svg)

[放大查看流程图](assets/workflow.svg) · [查看全部技能与输出文件](docs/skills.md)

图中，蓝色框表示辅助系统完成的工作，橙色框表示参赛队需要审查或决定的事项。绿色区域列出求解期间可调用的绘图技能和写作前需要确认的材料。

- **选题与规划**　`01contest-select` 提供选题建议。参赛队讨论并确认题号后，在同一个比赛目录中新开会话，调用 `02contest-analysis` 比较解题思路，选定各问的求解方法和检验指标。
- **求解与绘图**　建议先用 `03model-solve` 完成各问的基线求解，经参赛队审查确认后，再完整运行主方案。参赛队可在相同条件下比较两套方案。若误差较大或结果不稳定，可进行多轮优化，逐轮检验调整模型后的效果。需要展示数据分布或比较方案效果时，可调用 `04sci-plot` 绘制科研图表。需要说明建模思路或求解步骤时，可调用 `04mind-plot` 绘制流程图。
- **写作与复核**　参赛队核对各问的结果、检验记录和必需图表，确认交接。随后调用 `05paper-write` 拟定论文框架并撰写正文。初稿交给 `06paper-review` 编译和检查。初审通过后，`07paper-polish` 根据参赛队逐条确认的意见修改论文。最后再次调用 `06paper-review` 编译并逐页复核，由参赛队整理附件、审定终稿并提交作品。

## 为什么先做基线

假如一个客流预测模型平均每天误差为 42 人，这个结果算好吗？要回答这个问题，首先得知道，用现有数据和一种常规方法能做到什么程度。

**基线是用来衡量改进幅度的参照方案。** 选择基线时，应优先考虑符合题意、实际可用且结果可复现的常规方法。预测题可以选用朴素预测法，优化题可以采用满足约束的现行调度规则。基线选得过弱，容易夸大主方案的优势。

- **检验改进是否有效。** 在相同条件下比较两套方案，既看总体指标，也看关键情形下的表现。如果模型和求解算法同时改变，仅凭两套方案的结果，还无法判断改进来自哪一项。
- **判断复杂性是否值得。** 如果主方案只带来很小的改善，却需要更多数据或更长的计算时间，参赛队可以根据赛题目标选择更简单的方案。若基线在关键指标上表现更好，也应如实报告。
- **保留可行的备选方案。** 如果主方案在限定时间内没有找到可行解，参赛队可以回到已通过检验、满足原题约束的基线方案。论文中应交代主方案遇到的困难，以及最终采用基线的理由。

### 示例：预测食堂客流，什么时候值得换模型？

假设赛题要求每天闭餐后预测次日的就餐人数。以下对话和数据仅作演示。

> **参赛队**　先用上周同一天的就餐人数作预测，再试试加入天气预报和校历信息的回归模型。两个方案都用同一段时间做验证，只能使用预测时已经知道的信息。
>
> **Agent**　在这 14 天里，基线的平均绝对误差为 42 人，回归模型为 40 人。但在就餐人数最多的三天，基线平均少估 18 人，回归模型平均少估 35 人。
>
> **参赛队**　食堂最担心高峰日备餐不足。先把这三天的预测明细列出来，再换几个时间段验证，看看这种差异是否稳定。

与基线相比，回归模型的平均绝对误差降低了 2 人，但在客流量最大的三天，平均低估幅度从 18 人增至 35 人。如果赛题更看重减少缺餐，基线就值得保留。至于它是否适用于更多场景，还要看不同学期、不同食堂或其他客流条件下的检验结果。仅凭这 14 天的数据，无法得出这样的结论。

[如何设计对照检验、选择方案并在论文中说明理由](docs/getting-started.md#怎样比较基线与主方案) · [微网案例中的两种对照](examples/microgrid/README.md#为什么要做两次对照)

## 项目安装

完整安装包已包含通用知识库。参赛队可按需开启检索，默认跳过这一步。

### 方式一　让 Agent 协助安装

在 Codex 中新建会话，发送下面的安装请求。使用接入 DeepSeek 等模型的其他客户端时，请先确认客户端能读写本地文件、执行终端命令并加载技能。若当前对话无法操作本机文件，可按方式二手动安装。

```text
请在本机安装 MathModelFlow-Agent。
仓库地址 https://github.com/luj47206-dotcom/MathModelFlow-Agent

请检查操作系统和 Python 版本，确认当前客户端支持 Skills。
如果本机已有项目副本，请使用现有副本。否则，请将仓库克隆到单独的目录。
安装前请阅读 README.md、docs/installation.md 和 install.py。

如果使用的是 Windows 版 Codex，请先运行 python install.py --dry-run。
确认目标目录中没有同名技能后，再运行 python install.py。
如果使用其他客户端，请先确认技能目录，再用 --dest 指定该目录进行预览和安装。

请勿覆盖已有技能、修改系统的 Python 环境或创建计划任务。
无需安装 MATLAB、Office 或 TeX。遇到目录冲突或兼容性问题时，请暂停并说明原因。

安装结束后，请核对输出中是否有 INSTALL_OK、contracts OK 和 solve OK。
请列出技能目录、Python 解释器的完整路径和缺少的可选工具，并说明如何开始选题。
```

### 方式二　在 Windows PowerShell 中安装

以下步骤已在 Windows 和 Python 3.11 环境下测试。安装好 Git 和 Python 后，在准备存放项目的文件夹中打开 PowerShell，依次运行以下命令。

```powershell
git clone https://github.com/luj47206-dotcom/MathModelFlow-Agent.git
Set-Location MathModelFlow-Agent
python install.py --dry-run
```

查看预览结果。若未提示目录冲突，即可安装。

```powershell
python install.py
```

脚本会在仓库内创建或复用虚拟环境 `.venv`，安装 Python 依赖，将技能复制到 `~/.agents/skills`，然后检查运行环境。若暂时只需要选题，可在首次安装时改用 `python install.py --core-only`。

没有安装 Git 时，可[下载 ZIP 压缩包](https://github.com/luj47206-dotcom/MathModelFlow-Agent/archive/refs/heads/main.zip)。解压后，在 `install.py` 所在目录打开 PowerShell，先运行 `python install.py --dry-run`，确认无冲突后再运行 `python install.py`。更新已有安装或指定其他技能目录的方法见[安装指南](docs/installation.md)。

## 第一次使用

1. 新建一个比赛目录，放入赛题及原始附件，用客户端打开整个目录。
2. 新建会话，把安装结果中 `Use Python` 后面的路径发给 Agent，请它用该路径下的 Python 解释器运行 `00doctor`。输出中出现 `contracts OK` 表示可以开始选题，`solve OK` 表示基础计算库已安装。
3. 告诉 Agent 参赛队熟悉哪些方法、能使用哪些软件，以及还剩多少比赛时间。下面是一条选题请求示例。

> 请用 01contest-select 阅读赛题和附件。我们熟悉回归分析和线性规划，比赛还剩两天。哪些题可以利用现有数据检验模型？哪些题还需要补充数据？请给出选题建议，说明理由和主要风险，等我们讨论后再定。

参赛队可以对照 `select/01_候选题比较.md` 讨论各题的可行性。讨论结束后，先请 Agent 整理主要意见，再确认最终选择的题号和理由。后续步骤见[分阶段操作指南](docs/getting-started.md)。

## 结果复核与文件位置

| 需要核对的内容 | 文件或目录 |
|---|---|
| 选题理由和备选路线 | `select/02_选题路线与决策.md` |
| 各问采用的假设、约束和检验指标 | `analysis/02_求解规格.md` |
| 求解结果和论文图表的数据来源 | `solve/` 中的计算结果和文件清单、`plot/` 中的图表清单 |
| 润色后的论文和检查记录 | `write/main_polished.pdf`、`write/COMPILE_REPORT.md` |

## 软件与运行环境

| 任务 | 需要的环境 |
|---|---|
| 比较赛题、拟定解题方案 | 支持 Skills 的客户端和核心 Python 依赖。个人知识库可选 |
| 求解与验证 | 默认安装的科学计算库。部分模型还需专用求解器 |
| 绘制科研图并保存可编辑的 FIG 文件 | MATLAB |
| 绘制思路图并保存可编辑的 PPTX 文件 | Node.js ≥20、`@oai/artifact-tool` 和 Windows 版 PowerPoint。仓库不包含 `@oai/artifact-tool` |
| 编译和验收论文 | XeLaTeX、中文宏包和字体，以及可逐页渲染 PDF 的工具 |

## 测试情况与参赛须知

项目已在 Windows、PowerShell 和 Python 3.11 环境下通过 12 组测试。微网案例在本地完成了从选题到论文复核的流程，常规检查、主方案图表检查和终稿验收均通过。额外的跨阶段检查仍有 8 张基线图未登记，详见[验收范围与未通过项](examples/microgrid/validation.md#工作流检查)。

更换客户端或模型后，建议先用练习题确认 Agent 能识别技能、读取附件并运行代码。

参赛队应事先查阅当届竞赛规则，确认允许使用 AI 的范围、使用情况的披露方式及论文格式要求。提交前，请复核数据、引用和结论。

[MIT 许可证](LICENSE) 允许使用、修改、商用和再发布项目代码。分发代码的全部内容或实质性部分时，请保留版权声明和许可声明。原创知识卡片、案例论文与图表的授权范围见[许可说明](NOTICE.md)。第三方组件遵循各自的许可。
