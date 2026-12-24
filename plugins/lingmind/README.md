# LingMind plugin

面向 LingMind 业务用户的标准 Agent 插件。`skills/`、`references/` 和 `assets/` 是所有宿主的共同来源。
本地 Codex 可从 GitHub 安装并使用原生 OAuth，账号版 Codex / ChatGPT 通过已注册的 LingMind App 安装，其他 Agent 使用同一发布流程生成的宿主适配包。
接入说明见 [Agent 分发与接入](../../docs/agent-distribution.md)。

DSH 用户可直接阅读 [快速安装 LingMind 与 LingMind Operator](../../docs/dsh-quick-start.md)：在“插件 → 添加插件”中粘贴 `github:lingmind/annex#v1.8.1`，完成业务环境的浏览器授权，再用只读请求验证连接。该安装包同时包含 Operator；只使用业务功能时可关闭其组件。

插件不预置业务环境。每个连接只绑定一个环境并完成独立授权；调用前核验当前账号绑定的环境编码。
不同环境的 token、issuer、audience、项目和操作回执不能混用。只有一个已授权连接时可自动选择，
存在多个连接时必须明确环境。

插件负责：

- 环境和项目选择、消歧与当前上下文展示；
- 在本人权限范围内定位项目、设备、任务、告警和模型数据集；
- 根据 Connect 在 `tools/list` 中公布的任务目标、输入和输出选择工具；
- 将只读、普通写、异步任务和高风险确认组织成清晰工作流；
- 解释稳定业务概念并向用户展示风险和结果。

插件不维护工具总表、业务 schema、字段路径、权限映射、服务 URL、发布状态或 fallback。Radix、Crux、
Onyx、Vertex 等业务所有者发布工具及公开 DTO；Phoenix 负责认证和网关转发，各组件校验项目、对象和操作权限。任何能力缺失时，
插件必须明确报告，不能改用 shell、CLI、直接 REST 或猜测的工具。

所有查询继承插件当前登录用户的 token、可访问项目和实时 Access Policy。Phoenix 使用的服务账号只负责
服务间传输，不会赋予登录用户额外权限。

GitHub 版由 `.codex-plugin/plugin.json` 引用 `.mcp.json`，使用 Codex 管理的独立授权。账号 App 绑定只在生成平台 ZIP 时加入。
其他 Agent 的安装器只处理必需的本地适配。插件包不保存 client secret 或用户 token。

## Skills

单域请求直接进入对应领域。跨域请求或运营总览由[小凌](skills/lingmind-operations-expert/SKILL.md)按交付目标路由。

| 场景 | Skill |
| --- | --- |
| 运营总览与现场作业 | [设备与媒体](skills/lingmind-media-device-operations/SKILL.md) · [航线与任务](skills/lingmind-mission-wayline-operations/SKILL.md) |
| 巡检数据资产 | [空间管理](skills/lingmind-spatial-assets/SKILL.md) · [数据资产与处理](skills/lingmind-data-assets/SKILL.md) · [摄影测量与建模](skills/lingmind-photogrammetry/SKILL.md) · [位移监测](skills/lingmind-displacement-monitoring/SKILL.md) |
| AI 巡检与运营闭环 | [AI 巡检](skills/lingmind-ai-inspection/SKILL.md) · [模型生产](skills/lingmind-model-production/SKILL.md) · [告警与报告](skills/lingmind-operational-response/SKILL.md) |
| 多端协同与项目治理 | [项目治理](skills/lingmind-project-governance/SKILL.md) |

[授权接入](skills/lingmind-setup/SKILL.md)、[连接切换](skills/lingmind-environment-context/SKILL.md)和[本地日报图片](skills/lingmind-daily-report-renderer/SKILL.md)只在对应请求中使用。各领域共用[工具与调用规则](references/capability-registry.md)。工程侧可复查[业务覆盖与宿主发布审计](../../docs/business-tool-catalog.md)。
