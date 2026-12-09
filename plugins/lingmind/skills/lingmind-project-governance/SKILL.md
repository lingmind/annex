---
name: lingmind-project-governance
description: 在 LingMind 查询项目、组织、账号资料、角色、权限和数据范围，核对项目成员或角色变更是否受当前连接支持。
---

# 项目治理

按[环境规则](../../references/environment-context.md)选择账号，按[项目规则](../../references/project-context.md)定位项目。当前账号的资料、角色定义、领域权限目录、用户具体的项目角色绑定是四种事实。

- 项目选择优先用明确 ID。用项目名查询时消歧并保留层级证据。读取或修改自己的资料先核对认证身份。
- 查角色与权限时区分某角色的定义、用户在哪个项目获得角色、该角色的实际数据范围。只用工具返回的事实说明有效权限。
- 使用 `governance_read` 的成员查找和详情，查询时按需包含 project 与 roles。改角色前读出完整旧角色集合，再以明确的文档 ID 提交新集合。转移项目时核对当前项目与目标项目。按[确认规则](../../references/safe-actions.md)办理，经 `governance_write/project_members_update_access` 保存并回读项目和角色。新建、停用或删除账号属于独立生命周期。
- 平台依赖的运维和部署交给 LingMind Operator。角色只读、权限被拒及工具缺失分别报告。
