---
name: 00longrun-guard
description: >
  Windows 本地长时间后台任务的启动、状态记录、心跳监控、异常检测、通知与只读诊断工作流。
  当 Codex 或 ModelFlow 要启动预计超过 30 分钟、会脱离当前会话、需要运行数小时的 Python、求解器、Embedding、批处理或数据处理任务时使用；
  也用于查询任务状态、诊断静默退出、心跳停滞或未知故障。V2 以 Windows Guard 为主监控器，在未知故障时生成 Codex 只读诊断请求和结构化报告；
  Codex Scheduled Task 仅作为每小时摘要或二级巡检。对可安全拆分的多数据集、多种子或多场景任务优先使用有界并行求解；
  一次规则恢复仍需显式授权、白名单故障和有效检查点；不自动修改代码、不终止卡死进程、不跨越人工验收门。
---

# 00LongRun-Guard V2

## 边界

使用 Windows 脚本守护后台进程；不要让 Codex 会话持续陪跑。Windows Guard 是唯一主监控器；Codex 只做按需或定时的二级只读诊断。

V2 负责：

- 后台启动并记录命令、工作目录、PID、启动时间和日志；
- 区分进程存活检查与应用心跳；
- 检测非零退出、进程身份不匹配和应用心跳停滞；
- 原子更新 JSON 状态并生成通知；
- 在 `%LOCALAPPDATA%/ModelFlow/LongRun` 保存运行记录；
- 对明确的 429、HTTP 502/503/504、连接重置和超时类故障，在全部安全门禁满足时执行一次规则恢复；
- 对未知退出、worker 异常或无法解释的进程消失生成 `diagnosis_request.json`；
- 让 Codex 从只读证据包生成 `diagnosis_report.json`，仅给出恢复建议、人工处理或继续观察。

V2 禁止：

- 对未知故障、逻辑错误、损坏检查点或未授权任务自动恢复；
- 自动杀死疑似卡死进程；
- 自动修改源码、检查点或正式结果；
- 将 `SUCCEEDED` 当作模型验收通过；
- 改变 `03model-solve` 的人工闸门或工作流阶段；
- 因 Codex 诊断报告而自动执行恢复；报告不是授权。

## 并行优先规则

启动前识别数据集、种子、场景或批次之间是否独立。能够安全并行时，优先使用共享的有界进程池并行求解：

- 数据集之间可独立时并行推进；单个数据集内部存在二分、递推或检查点依赖时保持严格顺序；
- 保持冻结的种子、预算、目标函数、判断口径和后处理要求不变，不以并行名义减少证据强度；
- 避免嵌套进程池和线程过量订阅；根据可用 CPU、内存和求解器许可设置上限，并为系统保留必要余量；
- 为每个并行单元使用独立日志和检查点，禁止多个进程同时写同一文件；
- 记录进程数、任务划分和顺序依赖。无法证明并行安全时使用串行。

## 启动任务

先运行目标程序的小规模冒烟测试。通过后调用：

```powershell
& '<skill-root>/00longrun-guard/scripts/Start-LongTask.ps1' `
  -Name 'q2-main-rerun' `
  -FilePath 'python' `
  -ArgumentList @('solve/q2/problem2_main.py') `
  -WorkingDirectory '<project-root>'
```

默认只判断进程是否存活。只有目标程序会更新应用心跳时才使用 `-HeartbeatMode external`。应用心跳协议见 [task-contract.md](references/task-contract.md)。

## 一次规则恢复

默认关闭。只有目标程序支持断点续跑时显式加入：

```powershell
-EnableTransientRetry `
-ResumeFilePath 'python' `
-ResumeArgumentList @('solve/q2/problem2_main.py', '--resume') `
-CheckpointPath 'solve/q2/process/checkpoints/main_latest.json' `
-ConfirmResumeSafe
```

V2 固定最多重试一次；不得反复掩盖模型、数据或代码错误。

## 查询与主扫描

```powershell
& '<skill-root>/00longrun-guard/scripts/Get-LongTask.ps1'
& '<skill-root>/00longrun-guard/scripts/Scan-LongTasks.ps1'
& '<skill-root>/00longrun-guard/scripts/Install-LongRunGuard.ps1'
```

Windows 计划任务默认每两分钟扫描，必须保持为主监控器。安装器把计划任务与任务根目录写入 `guard_schedule.json`：首个长任务注册时自动启用扫描，最后一个活动任务进入终态后自动停用；空闲时不再周期唤醒 PowerShell。

## 未知故障只读诊断

Windows Guard 遇到未知故障时保持 `FAILED` / `STALLED` 主状态，并生成诊断请求。Codex 按以下顺序执行：

1. 用 `Get-LongRunDiagnosticBundle.ps1` 读取 manifest、state、进程身份、心跳、检查点元数据、磁盘余量和日志尾部；
2. 不修改源码、检查点、正式结果、进程或工作流状态；
3. 区分瞬时故障候选、环境、资源、进程、数据/模型或证据不足；
4. 用 `Write-LongRunDiagnosisReport.ps1` 写结构化报告；
5. 仅输出 `resume_recommended`、`manual_intervention_required` 或 `observe`。即使建议恢复，也仍需用户或上层工作流授权。

```powershell
& '<skill-root>/00longrun-guard/scripts/Get-LongRunDiagnosticBundle.ps1' -TaskId '<task-id>'
& '<skill-root>/00longrun-guard/scripts/Write-LongRunDiagnosisReport.ps1' `
  -TaskDirectory '<task-directory>' `
  -FindingClass inconclusive `
  -Recommendation manual_intervention_required `
  -Confidence low `
  -Summary '未知退出，当前证据不足' `
  -Rationale '未命中瞬时白名单，不能安全自动恢复'
```

详细分类、报告字段和每小时巡检提示词见 [codex-diagnosis.md](references/codex-diagnosis.md)。

## Codex 每小时摘要或二级巡检

仅在用户明确创建 Codex Scheduled Task 时使用。定时任务调用 `Get-LongRunSecondaryPatrol.ps1`，摘要最近任务并处理 `diagnosis_status=pending` 的请求；不得代替 Windows Guard，不得自动启动、停止或恢复任务。

## 状态解释

- `CREATED` / `STARTING` / `RUNNING`：尚未完成；
- `RETRY_WAIT`：等待唯一一次白名单恢复；
- `SUSPECTED`：第一次发现异常，暂不杀进程；
- `STALLED`：连续达到阈值，需人工检查；
- `SUCCEEDED`：退出码为 0，只代表程序正常结束；
- `FAILED`：非零退出或进程身份异常；未知原因时同时出现待处理诊断请求；
- `CANCELLED` / `ABORTED`：终态。

看到 `STALLED` 或 `FAILED` 时先读状态、日志和检查点。Codex 的 `resume_recommended` 也不构成恢复授权。

## 验证

修改脚本后必须运行：

```powershell
& '<skill-root>/00longrun-guard/scripts/Test-LongRunGuard.ps1'
python '<skill-creator>/scripts/quick_validate.py' '<skill-root>/00longrun-guard'
```

测试至少覆盖正常退出、非零退出、心跳停滞、扫描器锁、`RETRY_WAIT`、临时恢复、非临时拒绝、损坏检查点、未知故障请求、只读证据包、结构化报告门禁和二级巡检。
