# LingMind WorkBuddy 发布输入

这里保存 各资产最近一次提交时使用的配置和文案。版本记录描述当次提交，当前审核进度以各资产管理页为准。修改后在 Annex 根目录运行 `make workbuddy PYTHON=../.codex-venv/bin/python`，按[发布流程](../docs/workbuddy.md)上传对应的包。

## 按修改目标找文件

| 资产 | 版本 | 编辑入口 | 平台手填项 |
| --- | --- | --- | --- |
| [Buddy 应用](https://open.workbuddy.cn/buddy-app/all) | v2 | [首页、模式、场景与授权](app/industry-config.json) · [市场与简介](app/market.json) | 导入 app.zip 后复核基础信息和服务类目 |
| [连接器](https://open.workbuddy.cn/connector/all) | 1.8.2 | [描述、示例、OAuth 参数](connector-meta.json) · [名称与图标](../plugins/apps/lingmind/plugin.json) | 服务类目、可见范围、开发自测与评测授权 |
| [巡检技能](https://open.workbuddy.cn/skill/all) | 1.8.2 | [双语名称与描述](skill-frontmatter.yml) · [版本](console.json) | 数据分析、免费、单独上传 logo.png |
| [小凌专家](https://open.workbuddy.cn/expert/all) | 1.0.1 | [职称、介绍、标签、快捷提问](expert.json) · [角色提示词](expert-intro.md) | 数据智能、免费 |

[console.json](console.json) 记录表单选项和分发版本，不直接上传。**四项服务类目都选「工具 > 办公」**。提交前核对最终确认页，平台可能保留旧类目。应用名称和简介来自市场配置，创建时的回调和授权列表沿用现有应用，在控制台单独核实。不要用应用的 Client Secret 配置连接器。

## 修改对话内容

- 首页标题为「LingMind · 无人机智能巡检」，英文为「LingMind · Drone Inspection」。在 `i18n.source` 下同步修改 `zh-CN` 和 `en` 的 `home.header.title`、`home.chatInput.placeholder`。
- 在 `ui.nav.items` 的 home 项找到 `config.modes.items`。默认模式「智能巡检」和每个场景的 `systemPromptAppend` 是模型指令。下表按导出顺序列出可见入口。按中文标题搜索对应键，再用相同键查英文。每个模板的 `title` 与 `prompt` 分开保存，修改文字时保留原键和 ID。
- 首次绑定文案在 `authConfig.capabilityDescription`。内置连接器、市场唯一连接器和 MCP 服务标识均为 `lingmind`，首次绑定开启。平台模型使用 Auto，允许自定义模型。未添加引导页、自定义菜单、独立技能或专家绑定。

| 场景 | 快捷提问 |
| --- | --- |
| 任务复盘 | 昨天的执行情况、追查中断原因、核对影像回传、整理补巡清单 |
| 告警研判 | 待处理告警、复核疑似误报、排查重复告警、跟踪处置进度 |
| 巡检报告 | 生成巡检日报、对比两周趋势、整理交接班记录、检查报告依据 |

「告警复核」包含证据核对、复发排查、处置跟踪。「巡检统计」包含计划覆盖、架次分析、影像统计。两个模式各有 12 组双语提问，和上表的「智能巡检」合计 36 组。

## 复用和版本边界

[巡检复盘与日报](../plugins/lingmind/references/inspection-review.md)和[项目选择规则](../plugins/lingmind/references/project-context.md)供独立技能、连接器内置技能和专家复用。专家会内联两份正文，技能保留包内链接。不要引用未打包的模型生产、告警与报告、日报渲染等其他技能。修改共享正文后检查三个产物，按实际上传范围递增版本。

连接器 1.8.2 发布时内置技能为 1.8.1。独立技能仅因类目整改升至 1.8.2，正文相同。两处版本分别由 `connector.embeddedSkillVersion` 和 `skill.version` 指定。版本号不会冻结正文，复现旧版请使用对应的 Git 提交。

[lingmind.svg](lingmind.svg) 用于 512 像素头像。模式和场景统一使用[黑白线性标志](lingmind-line.svg)。连接器复用[业务插件 PNG](../plugins/lingmind/assets/lingmind-logo-256.png)。应用导出包含平台图标地址，资源失效时在编辑器重新上传并导出。

## 审核整改记录

| 退回版本 | 问题和修正 |
| --- | --- |
| Buddy 应用 v1 | 彩色模式和胶囊图标、仅一个模式被退回。2026-12-21 仅导入 industry-config.json，保留原头像和市场配置，以 3 个模式、每模式 3 个独立胶囊及黑白线性 SVG 提交 v2。平台版本由控制台生成，导入文件内 version 保持 1。 |
| 技能与连接器 1.8.0 | 文件检测发现未随包交付的跨技能引用。改为共享只读流程和项目选择规则。 |
| 连接器与技能 1.8.1、专家 1.0.0 | 单选软件开发服务被退回。重提选择工具下的办公，保留各自市场展示分类。 |

重提沿用原资产 ID，按页面提示等待整改期结束。连接器开发自测和质量评测是两次独立授权。原始回执、登录信息、评测账号和预览链接不进入公开仓库。
