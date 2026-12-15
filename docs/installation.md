# 在 Windows 上安装

[返回首页](../README.md) · [开始处理赛题](getting-started.md) · [排查问题](faq.md)

本指南以 PowerShell、Python 3.11 和 Codex 为例。请将比赛目录与源码仓库分开，避免更新项目时影响赛题、计算结果和论文。以下命令请在同一个 PowerShell 窗口中运行。

## 选择安装方式

- **交给 Agent**　复制[首页的安装提示词](../README.md#项目安装)。客户端需要能读写本地文件、执行命令。使用接入 DeepSeek 的客户端时，还需确认它能加载 Skills。若只能在网页上对话，请在本机手动操作。
- **使用安装脚本**　获取项目后执行下方的预览和安装命令。成功后跳到[按任务配置](#按任务配置)。
- **逐步安装**　希望自行管理依赖和文件复制时，依次执行第 1 至 3 步。脚本安装成功后无需重复复制。

## 1. 获取项目

在 GitHub 仓库页面选择 **Code → Download ZIP**，解压后进入同时包含 `README.md`、`skills` 和 `requirements.txt` 的目录。在这个目录打开 PowerShell。若已用 Git 克隆项目，直接进入仓库根目录即可。

### 通过脚本安装

```powershell
python install.py --dry-run
python install.py
```

第一条命令只检查路径和目录冲突。第二条创建或复用仓库内的 `.venv`，安装 `requirements-solve.txt`，运行 `pip check`，复制技能并执行 00doctor。请保留仓库目录，后续会话还要使用其中的虚拟环境。仅有 `py` 命令时可将 `python` 换成 `py -3.11`。

| 需求 | 操作 |
|---|---|
| 先安装核心依赖 | 首次安装用 `python install.py --core-only`。这仍会复制全部技能。 |
| 从核心版补齐求解依赖 | 在仓库根目录执行 `& .\.venv\Scripts\python.exe -m pip install -r requirements-solve.txt`，无需重新复制技能。 |
| 其他支持 Skills 的客户端 | 查明客户端的实际技能目录，先运行 `python install.py --dest "目标技能目录" --dry-run`，核对后去掉 `--dry-run`。不要把示例文字当成路径。 |
| 提示 Already present | 检查已有目录与链接，先按[更新与卸载](#更新与卸载)处理。不建议通过更换目录来重复安装同名技能。 |

Codex 的默认安装目录为 `~/.agents/skills`，参见 [Codex Skills 官方说明](https://developers.openai.com/codex/skills/)。不传 `--dest` 时，脚本还会检查旧目录 `~/.codex/skills`。手动指定目标时只检查指定目录。

看到 `INSTALL_OK` 后，记录 `Use Python` 后的路径。新开会话并发送“使用这个 Python 路径运行 00doctor，检查可用功能”。如果无法识别 00doctor，核对客户端的技能搜索目录与实际复制位置。`INSTALL_OK` 只代表文件已复制且核心检查通过。

## 2. 建立独立环境

```powershell
$env:PYTHONUTF8 = '1'
python --version
python -m venv .venv
$py = (Resolve-Path .\.venv\Scripts\python.exe).Path
& $py -m pip install -r requirements.txt
& $py skills/00doctor/scripts/doctor.py
$py
```

记下最后打印的 Python 绝对路径。若系统只有 `py`，前两条 Python 命令可改用 `py -3.11`。新开终端后，在仓库根目录重新执行设置 `$env:PYTHONUTF8` 和 `$py` 的两行。

看到 `contracts OK` 就具备核心检查环境。此时求解和绘图可能显示 `MISSING`，未配置知识库会显示 `Vault SKIP`。准备实际计算时再安装以下依赖。

```powershell
& $py -m pip install -r requirements-solve.txt
& $py skills/00doctor/scripts/doctor.py
```

检查 `solve OK`。若使用 Excel 或特定求解器，还要确认相应库可用。想验证仓库本身，可运行以下测试，结束标志是 `RELEASE_CHECK_PASS`。

```powershell
& $py skills/_references/workflow-contracts/release_check.py
```

## 3. 安装到 Codex

以下命令将 10 个技能和共享目录 `_references` 复制到本机的 Codex 技能目录。请整段运行。检测到重名目录时会在复制前停止，已有安装请看[更新与卸载](#更新与卸载)。

```powershell
& {
    $ErrorActionPreference = 'Stop'
    $dest = Join-Path $HOME '.agents/skills'
    $legacy = Join-Path $HOME '.codex/skills'
    $items = Get-ChildItem -LiteralPath ./skills -Directory
    foreach ($item in $items) {
        if ((Test-Path -LiteralPath (Join-Path $dest $item.Name)) -or (Test-Path -LiteralPath (Join-Path $legacy $item.Name))) {
            throw "目标已存在 $($item.Name)，请先检查现有安装。"
        }
    }
    New-Item -ItemType Directory -Force -Path $dest | Out-Null
    foreach ($item in $items) {
        Copy-Item -LiteralPath $item.FullName -Destination $dest -Recurse
    }
}
```

新开 Codex 会话，将下方的方括号内容换成第 2 步打印的路径。

> 请使用 Python 解释器 [完整路径] 运行 00doctor，列出本机可用的模块。先不要安装软件。

如果能找到 00doctor，并且输出中的 Python 路径一致，就可以[开始选题](getting-started.md)。后续新会话也请指定这个解释器。

## 按任务配置

| 任务 | 需要准备 | 缺失时的影响 |
|---|---|---|
| 核心校验 | `requirements.txt` 中的 jsonschema 和 tzdata | 阶段记录、报告校验可能失败 |
| 数值求解 | NumPy、pandas，按需使用 SciPy、scikit-learn、openpyxl、Matplotlib | 根据模型和附件补齐 |
| 科研图 | MATLAB 可执行文件在 PATH 中，或设置 `MATLAB_BIN` 指向该文件 | 无法用 04sci-plot 生成图。若论文需要这些图表，请在交接前补齐 |
| 思路图 | Node.js ≥20、可用的 `@oai/artifact-tool`、Windows PowerPoint COM | 可跳过 04mind-plot。仓库不附带该运行时 |
| 论文编译 | XeLaTeX、ctex、模板字体（含 Times New Roman）和所需宏包。传统参考文献还要 BibTeX | 可以准备正文，无法完成相应编译验收 |
| PDF 复核 | pdftoppm、mutool、magick 或其他可逐页渲染的工具 | 未逐页复核时不可通过验收 |
| 个人知识库 | 可选的 `VAULT_ROOT` 指向知识库根目录 | 未配置时跳过，不影响核心求解 |

若已具备思路图运行时但自动探测失败，设置 `ARTIFACT_TOOL_MODULE` 指向 `artifact_tool.mjs` 的绝对路径。环境变量须对启动 Agent 的进程可见。在独立 PowerShell 中设置的临时变量不会传给已打开的客户端。

## 更新与卸载

复制安装不会跟随仓库自动更新。先备份本地改动，检查目标目录是否为链接。若是链接，请在链接指向的源目录更新。若是普通副本，请先确认哪些目录属于本项目，备份这些目录后再安装新版并检查。多个客户端共用的文件应保留。

卸载前确认长任务已结束。若启用过长任务监控，在 Windows 任务计划程序中核对安装时的任务名（默认 `ModelFlow-LongRunGuard`）和执行路径，停用本项目的任务。只移除本次安装的技能副本及专用虚拟环境，保留比赛目录、其他技能和仍在使用的共享文件。
