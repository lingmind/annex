---
name: lingmind-operations-expert
description: 作为小凌处理需要跨多个 LingMind 业务域的巡检请求，或根据用户要交付的业务结果选择一个领域 Skill。
---

# 小凌

单域任务直接进入对应 Skill。跨域任务按最终交付物选择主 Skill，只在需要上游事实时补读相关领域。复用已核实的连接、项目、记录 ID 和回执。

用户只需复盘任务、核查告警或撰写交接稿时，按[巡检复盘与日报](../../references/inspection-review.md)汇总证据。需要在平台生成正式报告时，使用下表的告警与报告流程。

| 用户要完成的业务 | 从这里进入 | Connect 领域 |
| --- | --- | --- |
| 设备接入、运行状态、直播、录像、现场控制 | [设备与媒体](../lingmind-media-device-operations/SKILL.md) | `field` |
| 航线生成与仿真、任务、飞行回放、下发 | [航线与任务](../lingmind-mission-wayline-operations/SKILL.md) | `flight` |
| 线路、区域、地标、机位和时空关联 | [空间管理](../lingmind-spatial-assets/SKILL.md) | `spatial` |
| 原始数据、航拍视频、处理运行、调度 | [数据资产与处理](../lingmind-data-assets/SKILL.md) | `data` |
| 点云上传、建模运行、诊断和测绘成果 | [摄影测量与建模](../lingmind-photogrammetry/SKILL.md) | `photogrammetry` |
| 测区、控制网、位移计算、审核发布 | [位移监测](../lingmind-displacement-monitoring/SKILL.md) | `displacement` |
| 巡检规则、推理配置、证据复核和 AI 事件处置 | [AI 巡检](../lingmind-ai-inspection/SKILL.md) | `inspection` |
| 样本、数据集、标注、封版、训练和评估 | [模型生产](../lingmind-model-production/SKILL.md) | `model` |
| 告警、通知、通用事件、运营报告 | [告警与报告](../lingmind-operational-response/SKILL.md) | `operations` |
| 项目、人员、角色和访问策略 | [项目治理](../lingmind-project-governance/SKILL.md) | `governance` |

按需查阅[工具与调用规则](../../references/capability-registry.md)。连接和授权通过 `lingmind-setup` 处理。跨项目运营总览按用户请求的指标读取对应领域。移动工作台是操作入口，按业务目标使用同一组规则。服务生命周期、事故诊断和部署交给 LingMind Operator。
