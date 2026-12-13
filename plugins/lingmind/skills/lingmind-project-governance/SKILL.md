---
name: lingmind-project-governance
description: 在 LingMind 查询项目、组织、账号资料、角色、权限和数据范围，核对项目成员、变更角色、创建或删除用户、查询操作日志。
---

# 项目治理

按[环境规则](../../references/environment-context.md)选择账号，按[项目规则](../../references/project-context.md)定位项目。当前账号的资料、角色定义、领域权限目录、用户具体的项目角色绑定是四种事实。

- 项目选择优先用明确 ID。用项目名查询时消歧并保留层级证据。读取或修改自己的资料先核对认证身份。
- 查角色与权限时区分某角色的定义、用户在哪个项目获得角色、该角色的实际数据范围。只用工具返回的事实说明有效权限。
- 使用 `governance_read` 的成员查找和详情，查询时按需包含 project 与 roles。改角色前读出完整旧角色集合，再以明确的文档 ID 提交新集合。转移项目时核对当前项目与目标项目。按[确认规则](../../references/safe-actions.md)办理，经 `governance_write/project_members_update_access` 保存并回读项目和角色。移除项目访问权时只修改相应的权限或归属。
- 创建用户前查询同名账号，核实用户名、姓名、目标项目和角色，获得确认后用 `governance_write/users_create`。明确当前项目和目标项目，常规创建时两者一致。不要索取、提交或显示密码。回读用户 ID、项目和角色，登录设置沿用组织的正式渠道。
- `governance_write/users_delete` 会删除登录身份和用户记录。先按 ID 回读用户名、所属项目和角色，展示删除影响并取得明确确认。重查目标后提交一次。遇到超时或部分失败，先核查账号状态和日志，不能以失去查看权限推断删除成功。
- 在 `governance_read` 用 `audit_logs_search` 按时间、动作、资源或追踪 ID 查操作日志，按需用 `audit_logs_get` 回读结果。只展示必要的审计证据，区分操作结果和业务对象的当前状态。
- 平台依赖的运维和部署交给 LingMind Operator。角色只读、权限被拒及工具缺失分别报告。
