# MathModelFlow-Agent

![公开测试阶段 Alpha](assets/status.svg) ![已测 Python 3.11](assets/python.svg) [![MIT 许可证](assets/license.svg)](LICENSE)

**MathModelFlow-Agent 是一套面向参赛队的数学建模辅助系统。** 选题时，智能体（Agent）会结合赛题要求、附件数据和参赛队擅长的方法，分析各题的难点，给出选题建议。题目确定后，Agent 会针对每一问提出解题思路，用示例方案说明需要哪些数据、如何建立模型、怎样检验结果。**选哪道题、采用哪种解法，由参赛队自行决定。**

求解时，Agent 先运行一个简单的模型，作为比较其他方案的基准。第一版结果出来后，参赛队可以查看计算明细，审查模型假设，再结合结果的可靠性和剩余时间，决定沿用当前方案、补做检验，还是继续优化。写作时，Agent 根据参赛队确认的结果整理图表、起草正文，并协助复核终稿。

[项目安装](#项目安装) · [第一次使用](#第一次使用) · [分阶段操作指南](docs/getting-started.md) · [技能与输出文件](docs/skills.md) · [常见问题](docs/faq.md)

## 参赛队如何使用 Agent

以预测校园食堂客流量为例。可以直接用上周同一天的客流量预测今天，也可以把工作日、周末和节假日分开建模。选择第二种方法之前，先得弄清楚历史数据里有多少个节假日可供参考。

下面的对话和数字仅作演示。

> **参赛队**　先用上周同一天的客流量做预测。留出最后两周做测试，我们想知道每天平均差多少人，哪几天差得最多。
>
> **Agent**　平均每天相差 42 人。误差最大的两天都在假期，但训练数据里只有一次长假。单独给节假日建模，能用来验证效果的样本很少。
>
> **参赛队**　先查假期里食堂有没有调整营业时间。把每天的预测值和实际值列出来，等我们看完再决定要不要换模型。

如果误差主要来自临时停业，核对营业记录可能比更换模型更有帮助。参赛队也可以保留原方案，在论文里说明它适用于哪些日期，以及在哪些情况下可能失准。

## 从选题到论文

```mermaid
flowchart TD
    A[Agent 比较赛题并给出建议] --> B[参赛队选题]
    B --> C[比较解题思路和示例方案]
    C --> D[参赛队确定方案和检验方法]
    D --> E[运行基线模型]
    E --> F{参赛队审查结果}
    F -->|补做检验| G[核查数据与假设]
    F -->|继续优化| H[运行改进方案并对比结果]
    G --> F
    H --> F
    F -->|确认采用| I[整理图表和计算依据]
    I --> J[撰写论文、编译与润色]
    J --> K[参赛队复核终稿]
```

项目包含 **10 个 Agent Skills**，并配有校验脚本和 LaTeX 模板。建模假设、求解代码、计算结果和论文都保存在同一个比赛目录下。模型调整后，参赛队可以通过图表清单查到每张图用的是哪一版数据，核对摘要和正文中的数字是否也已更新。

## 项目安装

### 方式一　让 Agent 协助安装

在 Codex 中新建会话，复制下面这段话即可。接入 DeepSeek 等模型的客户端也可以协助安装，前提是它能读写本地文件并执行终端命令。若使用的是普通网页对话，请按方式二在本机安装。

```text
请在本机安装 MathModelFlow-Agent。
项目地址 https://github.com/luj47206-dotcom/MathModelFlow-Agent

先检查系统、Python 版本和客户端是否支持 Skills。
请复用本地已有的仓库。如果尚未下载，请克隆到独立目录。
请先阅读 README.md、docs/installation.md 和 install.py。

在 Windows 上使用 Codex 时，先执行 python install.py --dry-run。
确认目录没有冲突后，执行 python install.py。
其他客户端请先确认能加载 SKILL.md 和共享目录，再用 --dest 指定技能目录。

遇到目录冲突或客户端不兼容时，请停下来说明原因。
保留已有技能和系统 Python，不安装 MATLAB、Office 或 TeX，不创建计划任务。

完成后，请检查 INSTALL_OK、contracts OK 和 solve OK，
列出技能目录、虚拟环境中 Python 的完整路径、缺少的可选工具和开始选题的方法。
```

### 方式二　在 Windows PowerShell 中安装

已测试 Windows 和 Python 3.11。准备好 Git 和 Python 后，在存放项目的目录运行以下命令。

```powershell
git clone https://github.com/luj47206-dotcom/MathModelFlow-Agent.git
Set-Location MathModelFlow-Agent
python install.py --dry-run
```

确认预览中的安装目录没有冲突后，运行安装脚本。

```powershell
python install.py
```

脚本会在仓库内创建 Python 虚拟环境 `.venv`，将技能复制到 `~/.agents/skills`，然后检查环境。只想先试选题时，可以把最后一条命令换成 `python install.py --core-only`。

没有 Git 时，可以[下载 ZIP](https://github.com/luj47206-dotcom/MathModelFlow-Agent/archive/refs/heads/main.zip)，解压后在 `install.py` 所在目录运行以上两条 Python 命令。已有安装或需要指定技能目录，请参阅[安装与更新指南](docs/installation.md)。

## 第一次使用

1. 单独建一个比赛目录，放入赛题和原始附件，用 Agent 客户端打开这个目录。
2. 新开会话，提供安装时 `Use Python` 后的完整路径，请 Agent 用这个解释器运行 `00doctor`。看到 `contracts OK` 就可以开始选题，`solve OK` 表示基础计算库也已就绪。
3. 发送下面这段选题请求。补充参赛队熟悉的方法、可用软件和剩余时间，建议会更有针对性。

> 请用 01contest-select 阅读赛题和附件。我们熟悉回归分析和线性规划。哪些题可以用现有数据直接验证？哪些题需要额外收集数据？请给出选题建议，说明理由和主要风险，等我们讨论后再确定题目。

参赛队可以打开 `select/01_候选题比较.md` 讨论各题的可行性。讨论结束后，再向 Agent 确认最终题号和选择理由。后续步骤见[从选题到终稿的操作指南](docs/getting-started.md)。

## 复核结果时看哪些文件

| 需要核对的内容 | 文件或目录 |
|---|---|
| 选题理由和备选路线 | `select/02_选题路线与决策.md` |
| 各问采用的假设、约束和检验指标 | `analysis/02_求解规格.md` |
| 求解结果和论文图表的数据来源 | `solve/` 中的计算结果和文件清单、`plot/` 中的图表清单 |
| 润色后的论文和检查记录 | `write/main_polished.pdf`、`write/COMPILE_REPORT.md` |

## 按任务准备软件

| 任务 | 需要的环境 |
|---|---|
| 比较题目、制定路线 | 支持 Skills 的 Agent 和核心 Python 依赖，个人知识库可选 |
| 运行基线模型和主方案 | 默认安装的科学计算库，特定模型可能还需额外求解器 |
| 绘制科研图并保存可编辑的 FIG 文件 | MATLAB |
| 绘制思路图并保存可编辑的 PPTX 文件 | Node.js ≥20、`@oai/artifact-tool` 和 Windows PowerPoint。仓库不附带该运行时 |
| 编译和验收论文 | XeLaTeX、中文宏包和字体，以及可逐页渲染 PDF 的工具 |

## 验证范围与参赛说明

项目已在 Windows、PowerShell 和 Python 3.11 环境下通过 12 组测试，尚未用真实赛题完成全流程验收。更换客户端或模型后，建议先用练习题确认 Agent 能识别技能、读取附件并运行代码。

参赛队应先核对当届赛事对 AI 使用、披露和提交格式的要求，提交前自行复核数据、引用和结论。

[MIT 许可证](LICENSE) 允许使用、修改、商用和再发布。分发全部或实质性部分时请保留版权和许可声明。第三方组件遵循各自的许可。
