# 从 GitHub 安装 LingMind 到 Codex

适用于本机 Windows PowerShell 和 macOS 终端。需要 Git 和支持插件市场的 Codex CLI，验证版本为 0.180.0。使用与桌面端相同的用户和 Codex 配置目录。Windows 桌面端请在 Windows 中执行，WSL 使用独立的配置。

## 安装与首次授权

使用自己的 LingMind 账号及环境编码。安装包含全部业务技能、参考资料和 Connect 工具，不需要开发者的私人 App，也不安装运维插件。已经通过账号 App 使用 LingMind 的用户可以继续使用原连接，避免在同一会话同时启用两个来源。

先用 `codex mcp list` 确认没有同名的手工配置 `lingmind`。若有，先核对来源，避免覆盖已有连接。按顺序执行：

```sh
codex plugin marketplace add lingmind/annex
codex plugin add lingmind@lingmind-annex
codex mcp login lingmind
```

在浏览器核对地址为 `https://connect.lingmind.cn`，输入环境编码，确认环境名称，再用本人账号登录并同意授权。保持终端打开，等待浏览器返回本机。不要把密码、令牌、授权链接或回调地址发到聊天中。

重新打开 Codex 并新建对话，发送：

> 用 LingMind 核对当前授权的环境编码和名称，然后只读列出我能访问的项目。

只有环境匹配且项目查询成功，才算完成验证。只看到技能列表、工具名或登录页都不足以说明业务查询成功。

## 再连接一个环境

保留首个连接 `lingmind`。例如要连接编码为 `beta` 的第二个环境，先看现有名称，再用未占用的名称添加：

```sh
codex mcp list
codex mcp add lingmind-beta --url https://connect.lingmind.cn/mcp
```

将 beta 换成自己的环境编码。添加后按提示在浏览器中单独授权；如果未自动打开登录页，执行 `codex mcp login lingmind-beta`。每个环境用不同名称，同一环境下的不同账号也需要独立名称。重复使用同一个名称可能替换原配置。

在新对话中说「切换到 beta，核对连接后列出我的项目」。切回时指定原环境编码。Codex 应通过对应服务器的 `connection_profile_get` 核对真实环境，再重新选择项目。名称只是本地标识，不能用请求参数改变授权目标。存在多个候选且无法唯一匹配时，先确认环境或账号。切换时不沿用旧项目、审批或任务上下文。

## 更新与排查

- 仓库安装跟踪默认分支。历史标签 `v1.8.1` 缺少市场清单，Release ZIP 供账号 App 维护者使用。更新市场用 `codex plugin marketplace upgrade lingmind-annex`，再运行 `codex plugin add lingmind@lingmind-annex` 并重开会话。
- 用 `codex plugin list -m lingmind-annex` 核对插件，用 `codex mcp list` 核对服务器地址。若没有插件命令，请更新 Codex CLI。网络应能访问 GitHub、Connect 和对应环境登录页，并允许浏览器回调本机 127.0.0.1。
- 重新授权前核对名称。仅退出第二个账号用 `codex mcp logout lingmind-beta`，要同时移除该手工连接，再执行 `codex mcp remove lingmind-beta`。移除业务插件用 `codex plugin remove lingmind@lingmind-annex`。其他手工连接需分别管理。
- 日报图片渲染另需 Python 3.10+、Pillow、tzdata 和中文字体。基础安装和 OAuth 不依赖 Python。
