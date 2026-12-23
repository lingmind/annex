---
name: lingmind-operator-backup-restore
description: Plan, confirm, execute, reconcile, and verify authorized LingMind backup and restore workflows through Apex Agent.
---

# LingMind Operator backup and restore

Resolve the environment first and read [Operator Agent binding](../../references/agent-binding.md),
[backup and restore](../../references/backup-restore.md), plus the
[Operator plan protocol](../../references/plan-protocol.md).

## 备份前只读检查

核实环境后先检查当前身份的工具目录、启用的目标和环境级能力。旧版仅提供静态目录时，
核对完整命名空间清单、matrix 命名空间的 matrix-backup-runner Deployment 和同名发布配置。
覆盖范围有限时保留未知状态。matrix 服务与独立执行器使用不同的配置。
本机已授权但会话未列出工具时，可在本技能目录运行

```sh
python3 scripts/backup_check.py --environmentId "$ENVIRONMENT_ID" --service "$SERVICE"
```

检查只读，不会创建计划。发现明确缺失的执行器、目标或授权时停止。仅凭 forbidden 无法判断缺少哪项权限。
备份目标查询与备份计划共用账号作用域，计划另查执行器、绑定和目标版本。不得自动扩大授权或重试被拒计划。
InfluxDB 的文件备份需要运行中的容器和临时空间。发生空间不足或 WAL 冲突时，先核实容量和独立可恢复副本，
不要把崩溃循环中的在线归档视为一致快照，不要自动清理 WAL。修复后验证真实写入和重启计数。

## Workflow

1. Re-read the Environment, let Apex resolve its current `agentConfig.endpoint`, and verify runtime tool availability
   and server authorization for that same environment.
2. Choose the exact target and source declared by the current tool schema; do not infer restore support from backup.
3. Create the matching plan and present target, scope, impact, retention/recovery risk, preconditions, and
   expiry without exposing confirmation material.
4. Obtain confirmation for the exact plan, execute once through Apex Agent, and reconcile with the owner-declared
   operation/status capability. Pass the exact environment identifier on every target call.
5. Report only the safe evidence and postconditions returned by Apex. Treat outcome unknown as unresolved.

Never accept a storage credential, token, URL, object location, path, command, namespace override, or arbitrary
payload. If a selected environment does not advertise restore, report the registry reason and stop. All target access
remains Agent-only, with no direct cluster fallback.
