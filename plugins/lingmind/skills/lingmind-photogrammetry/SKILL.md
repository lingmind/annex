---
name: lingmind-photogrammetry
description: 在 LingMind 上传点云，生成正射影像、实景三维和空间拼接成果，查询建模进度、诊断失败步骤、停止运行或清理工作区。
---

# 摄影测量与建模

按[连接与项目规则](../../references/capability-registry.md)核对目标。原始数据、航拍视频和定时计划由[数据资产与处理](../lingmind-data-assets/SKILL.md)管理。AI 模型训练见[模型生产](../lingmind-model-production/SKILL.md)。

1. **核对来源**　使用 `photogrammetry_read` 查找现有点云、正射、实景三维或空间拼接成果。导入点云时先核对存储配置和宿主上传能力。在 `photogrammetry_execute` 只创建一次上传会话，保存上传 ID 和分片 ETag。签名地址只用于分片传输，按需刷新。回执齐全后完成上传，用资产 ID 读取处理状态。中止前确认用户意图。
2. **提交建模**　通过 `photogrammetry_execute` 的 `photogrammetry_sources_check` 核对来源，失败时先说明具体阻断项。根据来源选择下表中的动作，按[确认规则](../../references/safe-actions.md)提交，记录返回的运行 ID。

| 成果 | 来源 | 执行动作 |
| --- | --- | --- |
| 正射影像 | 飞行任务 | `orthophotos_reconstruct` |
| 实景三维 | 倾斜影像任务 | `reality_models_reconstruct` |
| 实景三维 | 已入库点云资产 | `reality_models_reconstruct_from_point_cloud` |
| 空间拼接 | 原始视频 | `spatial_mosaics_reconstruct` |

3. **诊断和交付**　通过 `photogrammetry_read` 的 `photogrammetry_runs_search` 和 `photogrammetry_runs_get` 定位记录。用 `photogrammetry_runs_diagnose` 读取阶段、步骤与失败原因，按同一运行的步骤 ID 调用 `photogrammetry_steps_get`。按[异步规则](../../references/async-jobs.md)跟踪终态，另行核查成果可用性和质量。
4. **停止与清理**　确认目标后用 `photogrammetry_execute/photogrammetry_runs_stop` 停止并回读终态。清理工作区必须另行明确确认影响，仅对已结束的运行调用 `photogrammetry_write/photogrammetry_runs_delete`。
