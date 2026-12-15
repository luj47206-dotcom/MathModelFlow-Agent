# 00LongRun-Guard V2 任务契约

## 目录

1. 运行目录
2. 不可变清单
3. 可变状态与心跳
4. 未知故障与只读诊断
5. 状态与恢复边界
6. Codex Scheduled Task 边界

## 运行目录

默认根目录：`%LOCALAPPDATA%/ModelFlow/LongRun`。

```text
<task_id>/
├── manifest.json
├── state.json
├── app_heartbeat.json
├── stdout.log
├── stderr.log
├── diagnosis_request.json
├── diagnosis_report.json
└── alerts/
```

JSON 通过同目录临时文件加原子替换写入。时间统一为 UTC ISO 8601。

## 不可变清单

V2 新任务使用 `schema_version=3`：

```json
{
  "schema_version": 3,
  "task_id": "20260809T120000Z-ab12cd34",
  "name": "q2-main-rerun",
  "file_path": "python",
  "argument_list": ["solve/q2/problem2_main.py"],
  "working_directory": "C:/project",
  "heartbeat_mode": "process",
  "recovery_policy": {
    "enabled": false,
    "max_retries": 0,
    "resume_safe_confirmed": false
  },
  "diagnosis_policy": {
    "enabled": true,
    "mode": "codex_readonly_secondary",
    "primary_monitor": "windows_guard",
    "automatic_recovery_from_diagnosis": false
  }
}
```

V2 继续读取 schema version 2 的旧任务；缺少 `diagnosis_policy` 时默认允许生成只读诊断请求。

## 可变状态与心跳

`state.json` 保存状态、PID 与启动时间、退出码、异常原因和状态历史。进程身份必须同时匹配 PID 与启动时间。

`heartbeat_mode=external` 时，目标程序至少每 1 至 5 分钟原子写入：

```json
{
  "schema_version": 1,
  "task_id": "...",
  "updated_at_utc": "2026-08-09T12:00:00Z",
  "sequence": 38,
  "phase": "embedding",
  "completed": 3800,
  "total": 10000,
  "message": "optional"
}
```

## 未知故障与只读诊断

```text
Windows Guard 检测异常
→ 保持 FAILED / STALLED
→ 写 diagnosis_request.json
→ Codex 只读采集证据
→ 写 diagnosis_report.json
→ 建议恢复 / 人工处理 / 继续观察
```

诊断报告不得更改进程、状态、源码、检查点或正式结果。`resume_recommended` 只是建议，`recovery_authorized` 固定为 `false`。

请求与报告分别遵循 `diagnosis-request.schema.json` 和 `diagnosis-report.schema.json`。

## 状态与恢复边界

V2 发现停滞时只标记 `STALLED` 并通知，不杀进程。一次规则恢复仍需：明确恢复命令、有效检查点、恢复安全声明、白名单瞬时故障且尚未恢复。

自动恢复白名单仅包含 HTTP 429、502/503/504、连接重置/中断和明确超时。诊断报告不能扩展白名单或授权恢复。

## Codex Scheduled Task 边界

Codex Scheduled Task 可每小时调用 `Get-LongRunSecondaryPatrol.ps1` 摘要任务并处理 pending 诊断，但 Windows Guard 高频扫描仍是主监控。定时 Codex 不得自动恢复、杀进程或跨人工闸门。
