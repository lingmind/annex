# LingMind 在 WorkBuddy 开放平台的发布流程

开发者在[开放平台](https://open.workbuddy.cn/)分别维护[技能](https://open.workbuddy.cn/docs/skill)、[专家](https://open.workbuddy.cn/docs/expert)、[连接器](https://open.workbuddy.cn/docs/connector)和 [Buddy 应用](https://open.workbuddy.cn/docs/buddy-app)。已有用户可以继续使用[本地安装命令](agent-distribution.md)。

## 构建

在 Annex 根目录运行 `make workbuddy PYTHON=../.codex-venv/bin/python`，需要 Python 3 和 librsvg 的 rsvg-convert。产物位于 `dist/workbuddy/`。

| 产物 | 来源与用途 |
| --- | --- |
| skill.zip | 独立巡检技能，与业务插件的小凌技能共享[巡检复盘与日报](../plugins/lingmind/references/inspection-review.md)和项目选择规则。仅分析脱敏材料或查询已授权数据。 |
| expert.zip | 小凌专家。复用同一份巡检流程，在 Agent 正文中内联项目选择规则，头像与技能一致。 |
| connector.zip | Streamable HTTP MCP、云端 OAuth、同源技能和业务插件 Logo。 |
| logo.png | 由 LingMind 的 SVG 导出 512 像素市场头像。 |
| app.zip | 按开放平台导出结构重建的应用配置，供已有应用导入。图标依赖平台托管的资源。 |

独立技能版本由 [console.json](../workbuddy/console.json) 的 `skill.version` 指定，驳回重提也要递增。连接器版本在 workbuddy/connector-meta.json 中独立递增。连接器内置技能的版本由 `connector.embeddedSkillVersion` 指定，发布前同时检查两个包。构建时只包含指定工作流和公共 Markdown 参考资料，不带安装器、本机环境清单或令牌。应用配置由平台导出，导入前核对应用 ID，先备份平台上的最新修改。每次编辑结束后重新导出，检查两个 JSON 中的资源地址、绑定和双语内容，再替换 `workbuddy/app/` 下的同名文件。不要提交授权凭据或调试链接。

## 发布和回归

独立技能、专家和连接器的服务类目至少要包含「工具 > 办公」。在开放平台的“完善信息”页选择，并在提交页核对“类目”一栏。原先单选「商业服务 > 软件/建站/技术开发」已被退回。服务类目与技能的“数据分析”、专家的“数据智能”等市场展示分类是不同字段。应用导出的两个 JSON 均不包含服务类目。预览后重新打开编辑器可能仍显示旧值。每次导入后在基础配置中手动选择「工具 > 办公」，提交前再核对。

1. 分别上传专家和独立技能。专家展示分类选数据智能，核对三项示例和头像。上传独立技能及头像，核对数据分析分类、双语说明和版本，审核通过后在资产列表确认发布状态。
2. 上传连接器。核对受保护资源与 OAuth 服务发现结果。Connect 按客户端名称与回调主机策略接受动态注册。使用授权的测试账号完成浏览器授权、回调和平台自测，验证身份及项目范围，再提交审核。连接器使用业务授权，技能中的只读约定不限制连接器本身的权限。

   初审通过后检查“待补充授权配置”。质量评测和开发自测需要分别授权。评测使用单独的 WorkBuddy 登录和 LingMind 测试账号，平台会暂存凭证并消耗积分。优先使用隔离的测试项目，确认评测范围后再提交。

3. 连接器上架后，将市场连接器换为 LingMind，选择同名内置连接器，关闭跳过首次绑定。技能上架后将其绑定到智能巡检模式，专家上架后在专家市场选择小凌。当前导出已设置 LingMind 为唯一市场连接器和内置连接器，首次进入时提示用户绑定。独立技能和专家尚未关联。
4. 在桌面端使用平台生成的预览链接。检查首页、三项场景、每项四组双语模版和 Logo。先用脱敏记录检查离线分析，再用授权项目验证只读查询，确认授权拒绝不会改用另一个账号。预览通过后导出最终配置并提交应用审核，分别记录审核和实际可用状态。
