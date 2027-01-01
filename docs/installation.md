# 在 Windows 上安装

[返回首页](../README.md) · [开始处理赛题](getting-started.md) · [排查问题](faq.md)

本指南以 Windows、PowerShell、Python 3.11 和 Codex 为例。建议将赛题、计算结果和论文放在单独的比赛目录中，方便日后更新或卸载项目。

## 选择安装方式

以下三种方式任选一种。

- **由 Agent 协助安装**　将[首页的安装请求](../README.md#项目安装)发给能读写本地文件、执行命令并加载技能的 Agent。
- **运行安装脚本**　下载项目后，按[脚本安装](#脚本安装)一节操作。脚本会安装依赖并复制技能。
- **手动安装**　若需自行管理虚拟环境和技能目录，下载项目后，直接按[手动安装](#手动安装)一节操作。

## 下载项目

在 GitHub 仓库页面选择 **Code → Download ZIP**，解压后找到同时包含 `README.md`、`install.py` 和 `skills` 的目录。若已用 Git 克隆项目，直接进入仓库根目录即可。

在该目录打开 PowerShell。以下命令请在同一个窗口内运行。若系统只能识别 `py` 命令，请将命令开头的 `python` 换成 `py -3.11`。

## 脚本安装

先预览安装位置。

```powershell
python install.py --dry-run
```

确认目标目录正确，且没有同名技能后，再运行安装命令。

```powershell
python install.py
```

脚本会在仓库内创建或复用虚拟环境 `.venv`，安装 `requirements-solve.txt` 中列出的依赖，运行 `pip check` 检查依赖是否兼容，再复制技能并运行 `00doctor`。请保留仓库目录，后续任务还需要使用其中的虚拟环境。

| 需求 | 操作 |
|---|---|
| 只安装核心依赖 | 首次安装时改用 `python install.py --core-only`。脚本仍会复制全部技能，但会跳过数值计算库。 |
| 追加安装求解依赖 | 在仓库根目录执行 `& .\.venv\Scripts\python.exe -m pip install -r requirements-solve.txt`，无需重新复制技能。 |
| 其他支持 Skills 的客户端 | 将下列命令中的“目标技能目录”替换为实际路径，运行 `python install.py --dest "目标技能目录" --dry-run`。核对无误后，去掉 `--dry-run` 再运行一次。 |
| 提示 `Already present` | 请先检查已有目录与链接，参阅[更新与卸载](#更新与卸载)。请勿在多个目录重复安装同名技能。 |

安装脚本默认将技能复制到 `~/.agents/skills`，参见 [Codex Skills 官方说明](https://developers.openai.com/codex/skills/)。未指定 `--dest` 时，脚本还会检查 `~/.codex/skills`。手动指定目标时只检查指定目录。

输出中出现 `INSTALL_OK`，表示技能文件已复制且核心检查已通过。记下 `Use Python` 后面的完整路径，直接前往[确认安装结果](#确认安装结果)。无需再手动安装。

## 手动安装

### 1. 创建虚拟环境并安装依赖

```powershell
$env:PYTHONUTF8 = '1'
python --version
python -m venv .venv
$py = (Resolve-Path .\.venv\Scripts\python.exe).Path
& $py -m pip install -r requirements.txt
& $py skills/00doctor/scripts/doctor.py
$py
```

记下最后一行显示的 Python 解释器路径。如果中途关闭了 PowerShell，请在仓库根目录重新打开窗口，先执行上面设置 `$env:PYTHONUTF8` 和 `$py` 的两行命令。

出现 `contracts OK` 表示核心依赖齐全。此时求解和绘图模块可能显示 `MISSING`。若未配置个人知识库，脚本会显示 `Vault SKIP`。如需数值计算，请继续安装求解依赖。

```powershell
& $py -m pip install -r requirements-solve.txt
& $py skills/00doctor/scripts/doctor.py
```

确认输出中出现 `solve OK`。若赛题涉及 Excel 附件或专用求解器，请另行检查对应的依赖。

### 2. 运行仓库测试（可选）

运行以下命令，检查最后一行是否为 `RELEASE_CHECK_PASS`。

```powershell
& $py skills/_references/workflow-contracts/release_check.py
```

### 3. 将技能复制到 Codex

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

## 确认安装结果

在 Codex 中新建会话。将下方的 `[完整路径]` 换成安装时记录的 Python 解释器路径，再发送这段话。

> 请使用 Python 解释器 [完整路径] 运行 00doctor，列出本机可用的模块。先不要安装软件。

确认 Agent 能识别 `00doctor`、输出的 Python 路径与安装时一致，且显示 `contracts OK`，即可[开始选题](getting-started.md)。若无法识别技能，请检查客户端搜索的目录与实际安装目录是否一致。

## 按任务配置

| 任务 | 需要准备 | 缺失时的影响 |
|---|---|---|
| 核心校验 | `requirements.txt` 中的 jsonschema 和 tzdata | 阶段记录、报告校验可能失败 |
| 数值求解 | NumPy、pandas，按需使用 SciPy、scikit-learn、openpyxl、Matplotlib | 缺少 NumPy 或 pandas 时无法通过基础求解检查 |
| 科研图 | MATLAB 可执行文件在 PATH 中，或设置 `MATLAB_BIN` 指向该文件 | 无法使用 04sci-plot 绘图。论文所需图表须在交接前补齐 |
| 思路图 | Node.js ≥20、可用的 `@oai/artifact-tool`、Windows PowerPoint COM | 可跳过 04mind-plot。仓库不包含 `@oai/artifact-tool` |
| 论文编译 | XeLaTeX、ctex、模板字体（含 Times New Roman）和所需宏包。若用 BibTeX 管理参考文献，还需安装 BibTeX | 可先撰写正文，待依赖齐全后再编译并检查论文 |
| PDF 复核 | pdftoppm、mutool、magick 或其他可逐页渲染的工具 | 未逐页复核时不可通过验收 |
| 本地知识库 | `VAULT_ROOT` 可设为 `@bundled` 或外部库根目录，详见[检索指南](../skills/_references/vault/vault-knowledge-guide.md) | 未配置时跳过，不影响核心求解 |

若已安装 `@oai/artifact-tool`，但脚本未能找到它，请设置 `ARTIFACT_TOOL_MODULE` 指向 `artifact_tool.mjs` 的绝对路径。环境变量须对启动 Agent 的进程可见。在独立 PowerShell 中设置的临时变量不会传给已打开的客户端。

## 更新与卸载

**更新**　更新源码仓库后，已复制到客户端的技能不会自动更新。先检查目标目录的类型，再选择处理方式。

- 如果是普通目录，先备份本地改动，将旧版技能目录移到备份位置，再安装新版。若原位置仍有同名目录，安装脚本会停止。
- 如果是目录链接，请在链接指向的源目录更新。若多个客户端共用 `_references`，请先确认其来源和用途，避免影响其他项目。

**卸载**　先确认所有长时间运行的任务均已结束。若启用过长任务监控，在 Windows 任务计划程序中核对安装时的任务名（默认 `ModelFlow-LongRunGuard`）和执行路径，停用本项目的任务。只移除本次安装的技能副本及专用虚拟环境，保留比赛目录、其他技能和仍在使用的共享文件。
