# 微网案例复算指南

[返回案例](README.md) · [下载案例](https://github.com/luj47206-dotcom/MathModelFlow-Agent/releases/download/v0.3.0/microgrid.zip) · [核验范围](validation.md) · [论文全文](paper.pdf)

解压后打开含 `reproduce.py` 的目录。以下命令也适用于仓库中的 `examples/microgrid`。请将输出保存在可写目录内。脚本会在 `support/replay/` 写入新结果，重复运行会替换上次复算的同名文件。

## 直接核对回放期账单

用 Python 3.11 运行下列命令即可从 [11 行月表](evidence/monthly.csv) 汇总固定价与波动价的新增预报节费额，分别为 32,717.69 元、33,653.94 元。该步骤只需要标准库。

```shell
python reproduce.py --summary
```

还可以逐日查看 [18 条费用路径](support/reference/)、[5 份工作簿](support/results/)、[检验明细](solve/test/outcome/) 及 [13 组扰动试验](support/checks/stress.csv)。第一问只计算一个重复日。其余三问均从 2025 年 2 月 1 日计算至 12 月 31 日，1 月用于校准。按计划日配对比较时，次日零点的指令仍记在前一计划日。

## 从官方附件重新求解

1. 从[全国大学生数学建模竞赛官网](https://www.mcm.edu.cn/html_cn/node/27b6e148f8113f09b0269f64a02629fb.html)下载 2026 年赛题，解压 C 题附件。目录中有附件 1 至 4 的四个工作簿和附件 5 中的五个空模板。保留文件名和原始格式。脚本按 [SHA-256 清单](inputs.sha256) 核对这 9 个输入。
2. 采用 64 位 Python 3.11 和 [求解环境](support/requirements.txt)。以下命令在 Windows PowerShell 中执行，将最后一行路径改为实际的附件目录。

```powershell
python -m venv .venv
$py = (Resolve-Path .venv/Scripts/python.exe).Path
& $py -m pip install -r support/requirements.txt
& $py reproduce.py --all "D:/C题/附件"
```

在 macOS 或 Linux 下可将解释器换为 `.venv/bin/python`。本次复算在 Windows、Python 3.11 环境完成。运行中会使用多个 CPU 进程。每条路径结束时控制台输出版本、题号、策略、费用和求解记录数。

程序先调用 [run.py](support/code/run.py) 加上 `--base`，分别回放基线与主方案，再由 [stress.py](support/code/stress.py) 重算 13 组扰动。程序核对逐日总费用、5 个工作簿和扰动结果。比较数值时采用绝对差小于 0.00001 的阈值。调整库版本后，等价最优解可能导致电池轨迹不同。若核验中断，请对照首个报错的日期或单元格排查。

已有完整输出时可单独运行 `python reproduce.py --verify`。公开代码复算交付版本。R1 至 R3 的逐日账单、选参和消融明细供回顾决策过程，旧版本保留历史结果。重新运行 Agent 时，模型选择与论文措辞可能变化。

## 重绘图表与编译论文

- **直接查看**　下载 [离线图集](https://github.com/luj47206-dotcom/MathModelFlow-Agent/releases/download/v0.3.0/gallery.html) 后用浏览器打开，支持在 22 张论文图及展示图之间切换。[可编辑图件包](https://github.com/luj47206-dotcom/MathModelFlow-Agent/releases/download/v0.3.0/figures.zip) 收录两套 PNG 和 MATLAB FIG，以及 2 张思路图与可编辑 PPTX。
- **重新绘图**　完整求解后先运行 `python restore_plot_inputs.py`。它在本地用清洗后的附件补齐第一、二问图表所需的原始负载与光伏列，生成 `support/replay/plot_tasks_outcome.json`。然后在案例根目录用 MATLAB 依次执行 `addpath('plot','展示版')`、`render_r4` 和 `show_r4`。建议使用独立副本，绘图程序会写入同名图片。原始图保存在可编辑图件包中。
- **编译终稿**　安装包含 ctex 的 TeX Live 及 [编译说明](write/编译说明.txt) 中的字体。在 `write/` 内按顺序运行 `xelatex main_polished.tex`、`bibtex main_polished`、两次 `xelatex main_polished.tex`。论文附录直接读取相邻的 [求解源码](support/code/)，保留现有目录层级。

## 运行范围与授权

本例使用公开赛题做本地训练。参赛队确认选题后授权 Agent 执行后续流程，工作流记录的确认属于授权执行。使用范围见 [人工智能工具使用说明](support/人工智能工具使用说明.txt)。赛题原文和原始附件由赛事官网提供。求解过程产生的输入快照仅保存在本地。公开内容包含经整理的建模记录、交付版代码、检查数据、论文和图表。历史个人库、机器配置和临时日志排除在公开包之外。

[许可与署名](../../NOTICE.md)
