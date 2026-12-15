# Codex 只读诊断与二级巡检

## 目录

1. 角色边界
2. 诊断步骤
3. 分类与建议
4. 结构化报告
5. 每小时巡检提示词

## 角色边界

- Windows Guard 每两分钟扫描，是主监控器。
- Codex 只读取任务目录和系统状态，只允许写 `diagnosis_report.json`。
- 不执行恢复命令，不停止进程，不修改源码、检查点、正式结果或 ModelFlow 状态。
- 日志可能含敏感内容；报告只写必要证据摘要，不复制无关日志全文。

## 诊断步骤

1. 调用 `Get-LongRunSecondaryPatrol.ps1` 找出 `diagnosis_status=pending` 的任务。
2. 对每项调用 `Get-LongRunDiagnosticBundle.ps1`。
3. 检查进程身份、退出码、stderr 尾部、心跳年龄、检查点存在性/格式、工作目录和磁盘余量。
4. 不把未知错误猜成瞬时故障；证据不足使用 `inconclusive`。
5. 调用 `Write-LongRunDiagnosisReport.ps1` 写报告。

## 分类与建议

| finding_class | 适用证据 | 默认建议 |
|---|---|---|
| `transient_candidate` | 明确限流、502/503/504、连接重置或超时迹象 | 门禁满足时建议恢复，否则人工处理 |
| `environment` | 依赖、路径、权限、解释器或工作目录问题 | 人工处理 |
| `resource` | 磁盘、内存、句柄或资源耗尽 | 人工处理 |
| `process` | worker/target 身份异常或意外消失 | 通常人工处理 |
| `data_or_model` | 数据、模型、约束或代码逻辑错误 | 人工处理 |
| `inconclusive` | 证据不足或相互矛盾 | 观察或人工处理 |

只有恢复已配置、检查点存在且 `resume_safe_confirmed=true` 时，报告脚本才接受 `resume_recommended`。报告仍不授权执行。

## 结构化报告

`diagnosis_report.json` 至少包含诊断类别、置信度、摘要、理由、证据、建议、恢复门禁、`recovery_authorized=false`、`process_mutation_performed=false` 和 `workflow_state_changed=false`。

## 每小时巡检提示词

> 使用 00longrun-guard 执行每小时二级巡检。先运行 Get-LongRunSecondaryPatrol.ps1；摘要最近24小时任务。仅对 diagnosis_status=pending 的任务执行只读诊断并生成结构化报告。不得启动、停止或恢复进程，不得修改源码、检查点、正式结果或工作流状态。Windows Guard 是主监控器；若无待处理项，只报告状态摘要。
