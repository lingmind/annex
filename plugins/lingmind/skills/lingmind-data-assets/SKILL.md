---
name: lingmind-data-assets
description: 在 LingMind 查询、备注、下载、批量导出或导入原始数据，运行处理和重建任务，检查摄影测量阶段、步骤及失败原因，追踪航拍视频、地理全景、正射影像、实景三维和点云成果。
---

# 数据资产与处理

沿用[当前连接与项目](../../references/capability-registry.md)。区分原始数据 ID、处理运行 ID 和正式成果 ID。

- **文件和备注**　已知记录时用详情或单条下载。批量导出先限定数据集或筛选范围，再提交一次，保留导出 ID。沿该 ID 查询并在成功后下载。已有导出 ID 时直接续查。备注的更新对象是备注记录。
- **大文件导入**　航拍视频和点云各走自己的 multipart 生命周期。核对文件源、目标项目及主机是否能上传二进制。在用项目可用的存储配置，未指定时使用 owner 解析的默认配置。先读取所选上传契约，确认宿主能传输分片。满足前置时创建一次，保留 ID 和各分片 ETag，按声明刷新过期地址。用点云资产 ID 启动后续读取并检查处理状态。航拍视频完成后，用公有素材地址和已确认的拍摄信息注册视频成果，再按成果 ID 回读。签名 PUT 地址只用于分片上传。缺少上传回执或宿主传输能力时停在当前阶段。仅当用户确实要求取消时才中止，分片已传完仍需完成操作。
- **执行与调度**　先确认处理器和输入，能复用匹配的运行时直接续查。按目标选择处理、摄影测量、正射、实景三维或地理全景重建。定时计划、执行记录和输出成果分别核验。单次触发、失败重试及停运使用对应发布操作。
- **建模运行**　先用 `data_execute/photogrammetry_sources_check` 检查来源。正射、实景三维、点云建模及空间拼接分别使用 `orthophotos_reconstruct`、`reality_models_reconstruct`、`reality_models_reconstruct_from_point_cloud` 和 `spatial_mosaics_reconstruct`。用已入库的点云资产 ID 提交点云建模。保留运行 ID，核查输出成果。
- **运行诊断**　通过 `data_read` 的 `photogrammetry_runs_search` 和 `photogrammetry_runs_get` 定位记录。用 `photogrammetry_runs_diagnose` 检查阶段和步骤，再用同一运行的步骤 ID 调用 `photogrammetry_steps_get`。停止使用 `data_execute/photogrammetry_runs_stop`，先确认目标并回读终态。清理工作区必须另行明确确认影响，仅对终态运行调用 `data_write/photogrammetry_runs_delete`。
- **交付**　按[异步规则](../../references/async-jobs.md)跟踪终态，再读实际产物及所需质量信息。上传完成、运行成功和成果可用是三个检查点。
