---
name: 00doctor
description: 手动检查数学建模工作流的核心依赖、求解、绘图、编译和逐页验收条件，按需提供安装向导。
allowed-tools: Bash(*), Read
---

# 环境检查与安装向导

仅在用户要求环境诊断时运行。定位本文件同目录下的 scripts/doctor.py，使用用户项目的 Python 解释器执行。优先使用虚拟环境。若仅有 python3，全程使用 python3，包括 -m pip。输出中的 Python 路径必须与后续工作流一致。

## 依赖与结果解释

| 模块 | 检查项目与处理 |
|---|---|
| 核心校验 | Python 3.11 为已测版本，jsonschema>=4.18,<5、Asia/Shanghai 时区数据。用 python -m pip install -r requirements.txt 安装。 |
| 求解 | NumPy、pandas 为基础，SciPy、scikit-learn、openpyxl、Matplotlib 按模型和附件需要启用。完整环境用 python -m pip install -r requirements-solve.txt。 |
| 04sci-plot | MATLAB_BIN 或 PATH 中的 matlab。实际绘图前用批处理验证可启动。 |
| 04mind-plot | Node.js ≥20、@oai/artifact-tool、Windows PowerPoint COM。ARTIFACT_TOOL_MODULE 可指定 artifact_tool.mjs 的完整文件路径。注册检查不能代替实际导出。缺失时报告该模块不可用，其他模块可继续。 |
| 论文编译 | XeLaTeX、ctex、模板字体及宏包。传统参考文献另需 BibTeX。必须实际编译并检查引用和资产。 |
| 逐页复核 | pdftoppm、mutool、magick 或其他能完整渲染当前 PDF 的工具。探测到命令只代表存在候选工具。 |
| 可选知识库 | 配置 `VAULT_ROOT` 后检查内置库（`@bundled`）或外部库的索引与路径。旧版总索引仅供手动查阅，未配置或不可读时跳过。 |

脚本退出码只表示核心校验环境。逐项汇报其他能力，不能将退出码 0 解释为终稿通过。若为单独安装的技能目录，缺少清单时按上表列出包名。按当前平台给出缺失项的安装命令，用户确认后才安装，再用同一解释器重新检查。

## 验收条件

遵循 ../06paper-review/SKILL.md 与 ../_references/paper-contracts/compile_report.schema.json。润色前后均须零编译错误、引用与资产有效、无阻断或 high 问题且最新 PDF 每页均复核通过。未能完整渲染或复核时记录 blocked / not_run，发现未修复版面问题记录 blocked / failed。不可进入终稿确认。润色后还需核验报告链、当前源码与 PDF 哈希，再经用户确认。
