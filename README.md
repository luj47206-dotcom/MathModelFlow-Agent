# MathModelFlow-Agent

![公开测试阶段 Alpha](assets/status.svg) ![已测 Python 3.11](assets/python.svg) [![MIT 许可证](assets/license.svg)](LICENSE)

**MathModelFlow-Agent 是面向数学建模参赛队的智能体辅助系统。** 它把选题、建模、编程、绘图和论文写作组织成一套可分阶段运行的工作流。你在 Codex 等本地 Agent 中用自然语言下达任务，Agent 在比赛目录里读题、运行代码、保存结果，队员在关键节点审阅并决定下一步。

[项目安装](#项目安装) · [第一次使用](#第一次使用) · [完整比赛教程](docs/getting-started.md) · [10 个技能与产物](docs/skills.md) · [常见问题](docs/faq.md)

## 它怎样帮助一支参赛队

比赛中，建模队员刚调整了假设，编程队员已经跑完上一版，论文里还引用着更早的图。MathModelFlow-Agent 用同一个项目目录保存求解规格、计算结果和图表来源，帮助队员在交接时发现版本不一致。

| 队员正在做什么 | 可以交给 Agent 的工作 | 队员重点判断 |
|---|---|---|
| 选题与建模 | 比较附件可用性、拆分子问题、列出假设和约束 | 题目能否在时限内完成，假设是否站得住 |
| 编程与验证 | 先运行简单的基线模型，再按需优化，记录指标和检验结果 | 更复杂的方案是否真的改善了结果 |
| 绘图与写作 | 从计算结果生成科研图，整理章节证据，撰写 LaTeX 初稿 | 每张图能否支持对应结论，摘要数字能否复算 |
| 终稿检查 | 编译 PDF、检查图表和引用、记录润色前后的文件版本 | 逐页检查终稿，确认比赛要求和提交内容 |

仓库提供 **10 个 Agent Skills、校验脚本和论文模板**。运行时需要你自己的 Agent 客户端和模型。可以先体验选题，再按赛题需要配置求解器、绘图软件和论文编译环境。

## 项目安装

### 方式一　让 Agent 帮你安装（推荐）

打开 **Codex**，或使用**接入 DeepSeek 等模型、能读写本地文件和执行终端命令的 Agent 客户端**。将下面整段话复制给它。若当前对话只能聊天，可以让它解释命令，再按方式二在本机执行。

```text
请帮我在本机安装 MathModelFlow-Agent，用于数学建模竞赛。
仓库 https://github.com/luj47206-dotcom/MathModelFlow-Agent

1. 检查当前系统、Python 和客户端的 Skills 支持。已有仓库就复用，否则克隆到独立目录。
2. 阅读 README.md、docs/installation.md 和 install.py，确认安装位置。
3. 如果是 Windows 上的 Codex，先运行 python install.py --dry-run。
   没有冲突后运行 python install.py，安装核心和数值求解依赖。
   其他客户端先确认能加载 SKILL.md 和共享目录，再用 --dest 指定实际技能目录。
4. 不覆盖已有技能，不修改系统 Python。遇到冲突或客户端不兼容时暂停并说明原因。
5. 检查 INSTALL_OK、contracts OK 和 solve OK。告诉我技能目录、虚拟环境 Python
   的完整路径、哪些可选功能还不能用，以及如何在新会话中开始选题。
不要安装 MATLAB、Office、TeX 或配置计划任务。
```

**怎样判断装好了？** 新开会话，告诉 Agent 使用安装时打印的 Python 路径，发送“请运行 00doctor，列出我现在可以使用的模块”。能识别技能且显示 `contracts OK`，就可以开始选题。`solve OK` 表示基础数值计算依赖齐全。

### 方式二　在 Windows PowerShell 中安装

已测试 Windows 和 Python 3.11。准备好 Git 和 Python 后，在存放项目的目录运行以下命令。

```powershell
git clone https://github.com/luj47206-dotcom/MathModelFlow-Agent.git
Set-Location MathModelFlow-Agent
python install.py --dry-run
```

核对预览中的目标目录，确认没有冲突后运行：

```powershell
python install.py
```

安装脚本在仓库内建立 `.venv`，默认将技能复制到 `~/.agents/skills`，并执行环境检查。若只想体验选题，可将最后一条命令换成 `python install.py --core-only`。没有 Git 时可[下载 ZIP](https://github.com/luj47206-dotcom/MathModelFlow-Agent/archive/refs/heads/main.zip)，解压后进入包含 `install.py` 的目录。

已有安装、需要指定客户端目录或希望逐步手动配置，请看[安装与更新指南](docs/installation.md)。

## 使用示例：基线跑完后，要不要继续优化？

假设你们要预测校园食堂每天的客流量，已经跑完第一版模型。下面是示例对话，数值仅用于演示。

> **队员**　用上周同一天的客流做基线。最后两周留作测试，平均每天差多少人？
>
> **Agent**　测试集平均绝对误差为 42 人。周末误差较大。要保留基线，还是加入“是否周末”再比较？
>
> **队员**　上周同一天已经区分了周末。先查这两周有没有节假日，再决定要不要加特征。测试日期保持不变。

在这个节点，队员可以查看预测明细、要求补做检验，或接受基线并结束求解。写论文时，图表和结论都应能追溯到同一批计算结果。

## 从赛题到终稿

```mermaid
flowchart LR
    A[比较候选题] --> B[队员确认选题]
    B --> C[分析与基线求解]
    C --> D{队员审阅}
    D -->|继续优化| E[运行主方案]
    D -->|接受基线| F[整理证据与图表]
    E --> F
    F --> G[确认结果并写作]
    G --> H[编译与润色后复核]
```

## 第一次使用

1. **指定环境**　告诉 Agent 使用安装时输出的虚拟环境 Python 路径。
2. **放入赛题**　新建一个比赛目录，放入题目和原始附件，用 Codex 打开该目录。
3. **发送第一条消息**　把下方内容复制到对话框。

> 使用 01contest-select 阅读当前目录中的赛题和附件。比较各题能用的数据、最简单的可行路线和最大风险。先给我们看候选题比较，等团队讨论后再确认选题。

看到 `select/01_候选题比较.md` 就可以开始讨论。接下来按 [分阶段操作指南](docs/getting-started.md) 完成选题确认、求解和论文交付。

## 能拿到哪些文件

| 你想检查什么 | 去哪里找 |
|---|---|
| 为什么选这道题 | `select/02_选题路线与决策.md` |
| 模型用了哪些假设、约束和指标 | `analysis/02_求解规格.md` |
| 论文图表依据哪些计算结果 | `solve/` 中的数据和产物清单、`plot/` 中的图表清单 |
| 最终提交前还需检查什么 | `write/main_polished.pdf` 和 `write/COMPILE_REPORT.md` |

## 按任务准备软件

| 我想做什么 | 需要的环境 |
|---|---|
| 比较题目、制定路线 | 支持 Skills 的 Agent 和核心 Python 依赖，个人知识库可选 |
| 跑基线和主方案 | 默认安装的科学计算库，特定模型可能还需额外求解器 |
| 输出科研图、可编辑 FIG | MATLAB |
| 输出思路图、可编辑 PPTX | Node.js ≥20、`@oai/artifact-tool` 和 Windows PowerPoint；仓库不附带该运行时 |
| 编译和验收论文 | XeLaTeX、中文宏包和字体，以及可逐页渲染 PDF 的工具 |

## 验证范围与参赛说明

**验证范围**　已在 Windows、PowerShell、Python 3.11 环境通过 12 组仓库测试。尚未完成真实赛题全流程验收。其他客户端和模型组合请先试跑，确认能识别技能并执行本地命令。

参赛前请核对当届赛事对 AI 使用、披露和提交格式的要求。队员应自行复核数据、引用和结论。

[MIT 许可证](LICENSE) 允许使用、修改、商用和再发布。分发全部或实质性部分时请保留版权和许可声明。第三方组件遵循各自的许可。
