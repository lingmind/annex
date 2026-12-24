# LingMind Annex

LingMind Annex 是 LingMind 的开放集成中心，维护 SDK、CLI 与 Agent 插件。

**DSH 用户从这里开始：[快速安装 LingMind 与 LingMind Operator](docs/dsh-quick-start.md)**。指南包含界面安装、浏览器授权、首次验证与多环境配置。

## 在 Agent 中连接 LingMind

统一入口：选择 Agent → 安装 LingMind → 输入环境编码 → 浏览器授权 → 验证环境 → 开始使用。

- **Codex 本地（Windows / macOS）**：[从 GitHub 安装并独立授权](docs/codex.md)，支持多环境切换。
- **Codex / ChatGPT 账号 App**：在插件页安装已有的 **LingMind** App 插件；运维人员另行安装 **LingMind Operator**。
- **WorkBuddy**：安装同源 Skills 和远程 MCP 配置，由宿主管理 OAuth。维护者可查看 [WorkBuddy 发布输入](workbuddy/README.md)。
- **豆包桌面端**：安装同源 Skills，按指引注册 HTTP 连接器并完成 OAuth。
- **DeepSeek Harness（DSH）**：在“插件 → 添加插件”中粘贴下方 GitHub 包标识，一次安装 LingMind 与 LingMind Operator；[查看完整安装指南](docs/dsh-quick-start.md)。

Codex 在 PowerShell 或 macOS 终端中依次执行以下命令，随后在浏览器输入环境编码并授权。

```sh
codex plugin marketplace add lingmind/annex
codex plugin add lingmind@lingmind-annex
codex mcp login lingmind
```

DSH 兼容范围为 `>=0.2.1-rc.5 <0.3.0`，安装命令固定到不可变版本标签。

桌面版推荐直接在“添加插件”的包名或来源输入框粘贴：

```text
github:lingmind/annex#v1.8.1
```

已有 `dsh` 命令时，也可在终端安装到桌面版 profile：

```bash
dsh plugin --profile desktop add github:lingmind/annex#v1.8.1
```

安装后分别完成业务环境和运维账号的浏览器授权，在插件详情确认所需组件显示“运行中”，再用只读请求验证连接。只使用业务功能时可关闭 Operator。前置条件、首次查询示例及常见问题见[快速安装指南](docs/dsh-quick-start.md)。

WorkBuddy 使用同源 GitHub 安装命令，自动配置共享 Skills 与 MCP：

```bash
npx --yes --package=github:lingmind/annex#v1.8.1 lingmind-agent --agent workbuddy --environment-code <code>
```

上述命令按固定 GitHub 版本安装。豆包的 Skills 安装也可自动化，
但首次连接器 UI 注册仍待平台市场接入解决，不能宣称完整一键安装。
渠道状态、更新与授权说明见 [Agent 分发与接入](docs/agent-distribution.md)。

## 维护与发布

`plugins/` 是共享内容唯一来源，`plugins/release.json` 是所有 manifest 的版本来源。
根 npm 包同时提供 GitHub 安装命令和 DSH 原生 bundle，复用相同 Skills 和 OAuth 助手。

```bash
make render-agent-plugins
make validate-plugins
make release-agent-plugins
```

发布流程输出两个 App 更新包和一个共享 npm 归档，不再向用户分发各宿主 ZIP。
推送版本标签后，GitHub Actions 校验附件并自动公开 [GitHub Release](https://github.com/lingmind/annex/releases/latest)；市场上架与真实宿主验收另行完成。

## 仓库结构

```text
api/openapi.yaml   公开 API 合约
cmd/lm/           CLI
pkg/              Go SDK 与 Webhook
sdks/             SDK 生成配置
plugins/          Agent 插件唯一源码及发布版本
scripts/          统一安装、渲染、打包与验证
```

## Go SDK

完整认证流程见 [客户端认证使用指南](docs/client-authentication.md)。

通过 Phoenix 用户名密码登录获取 token。`BaseURL` 使用 Phoenix 根地址，不带 `/api/annex/v1`：

```go
authClient, err := annex.NewClient(annex.Config{
	BaseURL: "https://phoenix.example.com",
})
if err != nil {
	return err
}

token, err := authClient.CreateToken(ctx, annex.AuthTokenRequest{
	GrantType:   annex.GrantTypePassword,
	Username:    "user@example.com",
	Password:    "password",
	ProjectCode: "demo",
})
if err != nil {
	return err
}
```

使用 token 调用资源 API：

```go
client, err := annex.NewClient(annex.Config{
	BaseURL:     "https://phoenix.example.com",
	Token:       token.AccessToken,
	ProjectID:   token.ProjectID,
	ProjectCode: token.ProjectCode,
})
if err != nil {
	return err
}

devices, err := client.ListDevices(ctx, annex.ListDevicesParams{
	State: "online",
})
```

## CLI

构建 CLI：

```bash
make build
```

### 认证

完整认证流程见 [客户端认证使用指南](docs/client-authentication.md)。

使用 Phoenix 用户名密码登录。默认会把 `baseUrl`、`token`、`refreshToken`、`projectId` 和 `projectCode` 保存到 `~/.lm/config.json`，后续 `lm devices list` 等命令会自动读取。

```bash
bin/lm --base-url https://phoenix.example.com \
  auth login \
  --username user@example.com \
  --password 'password' \
  --project-id project-document-id \
  --project-code demo
```

刷新 token：

```bash
bin/lm auth refresh
```

查看当前凭证身份和授权范围：

```bash
bin/lm auth me
```

吊销当前 access token：

```bash
bin/lm auth revoke
```

如果不想保存本地配置，可以使用 `--save=false`，并用 `--format env` 输出环境变量：

```bash
bin/lm --base-url https://phoenix.example.com \
  auth login \
  --username user@example.com \
  --password 'password' \
  --format env \
  --save=false
```

### 资源查询

通过保存的 Phoenix 根地址使用 `lm`。CLI/SDK 内部会调用 `/api/auth/*` 和 `/proxy/radix/api/*`，不会访问不存在的 `/api/annex/v1`：

```bash
bin/lm devices list
bin/lm missions get mission_01HZX
bin/lm raw-data list --page-size 20
bin/lm rule-hits list --severity critical
bin/lm devices list --format table
```

CLI 默认输出 JSON。需要带边框表格时传 `--format table`。

## Webhook 进程模式

启动本地进程，用于接收 LingMind 主动上报的事件：

```bash
export LM_WEBHOOK_SECRET=whsec_xxx
bin/lm serve --addr :8080 --path /lingmind/webhook
```

入站请求必须包含以下 header：

- `X-LM-Event`
- `X-LM-Delivery`
- `X-LM-Timestamp`
- `X-LM-Signature: sha256=<hex hmac>`

## SDK 生成

TypeScript、Python 和 Java SDK 从 `api/openapi.yaml` 生成：

```bash
make generate-sdks
```

生成器产出 Auth、Devices、Missions、RawData、RuleHits、Incidents、ClosedLoopActions 和 Messages 客户端 API；`webhooks`
是 Annex 向集成方投递事件的接收契约，不会生成反向调用客户端，其事件模型仍会包含在 SDK 中。

执行脚本前需要确保官方生成器已在 `PATH` 中：`npm install -g @openapitools/openapi-generator-cli`。
不要安装同名的 `openapi-generator-cli` 占位包；脚本会验证生成器版本并拒绝无效工具。

安装、认证、项目上下文和 TypeScript/Python/Java 调用样例见
[`sdks/README.md`](sdks/README.md)。

## 开发

```bash
make fmt
make test
make lint
```
