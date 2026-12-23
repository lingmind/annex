# LingMind Operator plugin

面向 LingMind SRE、平台管理员和获授权交付人员的全局运维插件。Codex / ChatGPT 通过已注册的 LingMind Operator App
安装并独立授权，由 App 连接全局 Apex Operator MCP。

DSH 用户请阅读 [快速安装 LingMind 与 LingMind Operator](../../docs/dsh-quick-start.md)。同一个 GitHub 安装包提供两个组件，Operator 使用具备运维权限的账号完成独立授权，调用时再选择目标环境；无需为每个业务环境重复安装。

Operator Plugin 负责环境选择、证据收集、用户确认、结果展示和工作流编排。Apex 负责超级管理员门禁、
工具契约、计划持久化、`Environment.agentConfig` 解析和审计；被分配的共享 VM Apex Agent 负责通过自身
网络或业务平台 VPN 访问目标环境并执行。插件不保存 Agent URL、集群凭据、服务实现、备份格式、部署
schema、角色名称、工具目录或当前可用性清单。

每次目标调用都携带显式 `environmentId`。Apex 会重新校验超级管理员身份和环境有效状态，再从该
Environment 当前的 `agentConfig.endpoint` 解析 Agent URL 并分发 observe/operate 请求。插件可以保存本地
默认环境，但不得缓存默认 Agent、沿用上一个环境的 Agent，或把 Agent URL 暴露给模型。多个环境可以共享
同一个 Agent，Plugin 不假设 Agent 部署在目标环境中。本机工作日 Vertex 的 Apex 配置发布和专用只读核验按每日发布技能执行。其余观察和修改操作都必须经过 Apex Agent；Agent
不可用时明确失败，不向模型暴露直接集群客户端、SSH、shell 或其他任意命令 fallback。节点侧连接方式只可
作为 Agent 内部固定、只读能力的实现细节；当前资源观测通过类型化 Kubernetes Metrics API 完成。命名服务的安装与运行
状态以该 Environment 的 Agent-backed 工具为准；Prometheus 聚合状态冲突时报告监控绑定问题，不能据此
误判 `not_installed`。

只读巡检的 namespace 枚举使用 Agent 现有 Kubernetes 身份，遵循已有 policy 和 RBAC；枚举权限不代表各
namespace 的 Pod 读取权限。查询被拒绝时直接报告，不探测其他访问路径或扩大权限。列表结果须说明覆盖范围
和分页截断。Pod 状态保留普通、init、临时容器的当前状态与最近终止原因、退出码、信号和时间，不返回原始终止
消息或容器 ID，也不把累计重启数解释为近期重启次数。已有资源指标工具覆盖命名 Deployment 的当前容器样本；
区分权限拒绝、Metrics API 不可用及样本缺失/不完整，缺失用量为空值，部分汇总仅包含有样本的容器。

修改类操作遵循运行时工具声明的 prepare/confirm/execute 流程。用户确认前展示环境、目标、影响、
前置条件和过期时间；执行后使用运行时状态或证据能力核验结果。具体参数、允许动作、计划规则和结果结构
始终以 Apex MCP `tools/list` 为准。

Codex / ChatGPT 的 `.app.json` 声明唯一的 LingMind Operator App，授权由宿主管理；
Operator token 不能用于业务环境 Phoenix MCP，标准插件 token 也不能用于 Operator。
当前 Apex 到 Agent 是内部可信网络调用，没有 Agent API token；Plugin 不参与、保存或透传这段内部调用的
认证材料。

完整路由与证据优先级见 [Operator Agent binding](./references/agent-binding.md)。

## Skills

- `lingmind-operator-daily-release`：本机工作日业务升级预检、受限 Jenkins 构建和分批验收。

- `lingmind-operator-environment-context`：发现、选择和核验有效环境。
- `lingmind-operator-observe`：收集环境、服务、事件和日志证据。
- `lingmind-operator-incident-analysis`：组织故障证据并形成诊断。
- `lingmind-operator-service-maintenance`：编排服务维护与结果验证。
- `lingmind-operator-service-deploy`：编排受控服务安装或升级。
- `lingmind-operator-backup-restore`：编排备份恢复和验证。

### 工作日 Vertex 核验

本机发布任务使用同一版本源码中的 `scripts/vertex-release-evidence.py` 独立采集发布证据。
此脚本需要本机已有的环境只读权限，插件不持有集群凭据。按每日发布技能在更新前和就绪后
分别采集并核验，保存同一批次目录。以下命令在仓库根目录执行，ENV 为目标环境编码，
DIR 为已验证的批次目录，PHASE 为 before 或 verify。

```sh
python3 -B scripts/vertex-release-evidence.py "$PHASE" "$ENV" --directory "$DIR"
python3 -B plugins/lingmind-operator/skills/lingmind-operator-daily-release/scripts/vertex_verify.py "$PHASE" "$ENV" --directory "$DIR"
```
