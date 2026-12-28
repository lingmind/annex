---
name: lingmind-model-production
description: 在 LingMind 按原始媒体 ID 定向采集、按时间点从视频资产抽帧、持续采集和筛选样本、管理数据集和逐图标注，封版后训练评估，交付模型版本、产物与正式测试指标。
---

# 模型生产

沿用[当前连接与项目](../../references/capability-registry.md)。按用户当前阶段直接进入。用持久记录确认进度。

| 阶段 | 核对与操作 |
| --- | --- |
| 采集与选样 | 确认采集源、模型或规则与目标数据集。区分采集器、筛选器与已有样本，读取规则当前状态再创建、更新或启停。 |
| 数据集 | 查询数据集、版本、成员、分区和训练资产。复制样本后核对源到目标的映射及分区计数。接手现有副本时保留原 ID。 |
| 标注与检查 | 用标注运行定位 CVAT 项目、任务、Job 和帧。逐图验收或修改时读[检查与对账规程](references/frame-audit.md)，用当前版本更新并回读。 |
| 封版 | 读取确切版本、统计和 ETag。按用户确认的范围完成必要锁定及封版，回读版本状态、数据包 ID 和分区计数。锁定不能作为封版完成的证据。 |
| 训练 | 固定封版版本、模型、预算。接手匹配运行或提交一次，跟踪至终态并取得产出的模型版本。 |
| 评估与交付 | 绑定产出的模型版本和正式测试分区，跟踪评估运行。检测模型报 mAP50、mAP50–95、precision、recall 和实际样本数，并核对 test 分区。按需读取模型版本与真实产物。 |

每次提交沿用[异步任务规则](../../references/async-jobs.md)。数据集和封版工具可用时，训练、评估和标注仍需各自的任务工具。逐图验收的完成度由逐图清单、回读与分区对账证明。

## 在平台标注与查看分析

1. 查 `dataset_versions_list`、`dataset_versions_get_statistics` 和 `annotation_runs_search`。导入封版可直接查看标签统计，不一定有标注批次。按版本分别报告各分区图片数、含目标与空标注图片数、每类覆盖图片和框数。对比同源数据集时按文件校验值去重。
   - 已封版 YOLO 检测包可将类别的 `stable_key` 作为 `labelKey` 再查统计，`inputSize` 可选 512、640（默认）、960、1280。按 `detection_breakdown` 的状态、分区分别报告框数与命中图片数。短边是等比缩放估算，同图可能落在多个框区间，少于 32 像素请直接用 `short_lt_32`。
   - 用户要求生成或重试时，先查目标封版 `visual=scene`。若状态为 `not_available`、`failed` 或 `partial`，用 `model_execute` 的 `dataset_versions_generate_visual` 传 `datasetId` 和 `versionId` 一次生成三类结果。新封版可自动排队。对 `pending` 只回读统计及 `progress`，完成后核对覆盖数。不要逐类提交任务。
   - 同一统计动作可传 `visual` 取 `similarity`、`scene` 或 `object`（必传 `labelKey`）。先看覆盖和缺失。将返回的 `slice`、`representative_slice` 或 `small_slice` 作为 `dataset_members_list` 的 `slice`，保留原类别与尺寸。按 `visual_matches` 核对图对或框。相似组不能推断事件数，场景和外观描述须看过样本才给出。
   - 查看命中图时，用同版本的 `dataset_members_list` 传入返回的 `slice`、分区和相同的类别与尺寸，按需分页。文件检查（`file_*`）省略类别与尺寸。无该类标注不代表已确认的负样本。
2. 用 `annotators_search` 和 `annotators_get` 核对策略绑定、任务类型、标签顺序、输出格式、模式和预标注映射。已有匹配批次就接手。继承草稿没有新增或修订成员时，增量模式可能不生成作业。需要重新预标全部图片时，对独立草稿使用全量模式，保留原封版作对照。
3. 缺少合适策略时，先确认当前连接已发布 `model_write` 的 `annotators_create`。复用同一 `requestId`，在 `annotator` 里传 `name`、`configuration` 和 `target_dataset_ids`。新策略默认启用，绑定可能立刻触发标注并锁定草稿。只准备策略时传空列表。需要暂停或恢复自动发现时，用 `annotators_get` 的最新 `resource_etag` 作为 `ifMatch` 调 `annotators_pause` 或 `annotators_enable`，回读 `enabled`。暂停不会取消已有批次。
4. 手动启动前重新查当前草稿和运行，防止与自动发现重复。用 `annotation_runs_start` 固定策略、数据集、`expected_version_id` 和幂等键。用 `annotation_runs_get` 核对每个分区的任务、预标注状态和失败原因，再用 `annotation_jobs_list` 查作业。预标注完成后按[逐图规程](references/frame-audit.md)复核，单独报告待验收项。训练应固定实际使用的封版，不能把草稿预标注统计算到训练版本上。

## 重试失败的模型制品

用 `model_artifacts_get` 核对项目、制品 ID、来源模型版本、导出参数和失败原因。确认依赖恢复且用户授权重试后，检查当前连接是否提供 `model_execute` 的 `model_artifacts_retry`，用原 `artifactId` 提交一次。用同一 ID 回查至终态，分别说明制品可用、安装与启用情况。未开放重试时，提示使用 Alchemy 制品详情的「重试发布」。重复提交相同导出参数会复用原制品。

## 按媒体 ID 定向采集

用户指定一批原始媒体时，创建一次性任务，无需启用持续采集器。先核对目标连接发布的动作和参数。若未发布定向采集，说明缺失的动作，避免改用持续采集器。

1. 在目标项目用 `model_read` 的 `collection_sources_list` 核对来源。保持目标连接的 `envCode`，将来源填入 `job.source_environment_ref`。核对 `job.source_media_ids` 为同一来源的原始媒体文档 ID，每次提交 1 至 100 个互不重复的 ID。按用户要求设置 `job.tag_names` 和视频压缩选项。
2. 用 `model_execute` 的 `collection_jobs_create` 提交 `job` 和 `requestId`。同一请求重试时复用原键和参数。保存返回的 `job_id`。
3. 将 `job_id` 作为 `jobId`，用 `model_read` 的 `collection_jobs_get` 跟踪进度，再用 `collection_job_records_list` 按来源媒体 ID 核对资产、失败原因和下次重试时间。区分新采集、复用和失败，单独说明仍待重试的记录。

## 按时间点抽帧

1. 确认当前连接发布了 `model_execute` 的 `video_frames_extract` 和 `model_read` 的 `training_asset_children_get`。核对项目、视频训练资产 ID 和 `filtering:manage` 权限。原始媒体 ID 需先通过采集记录找到对应资产。抽帧不创建筛选器，也不自动把结果加入数据集。
2. 在同一连接和项目提交一次。例如第 0、3、17 秒传入 `input.extraction` 为 `{"asset_id":"asset_example","offsets_ms":[0,3000,17000]}`。每次 1 至 64 个非负整秒时间点，单位为毫秒。不能把帧号当成秒数，也不要擅自取整。此操作没有幂等键或可跟踪的任务 ID。
3. 按原顺序逐项检查 `items`。只交付 `available` 的图片。对 `failed` 报告对应时间和 `error_code`，视频类型错误、时间越界等先修正输入。对 `processing` 保留 `relative_path`，稍后只读回查。
4. 超时、断连或收到 `frame_extraction_unconfirmed` 时，后台可能仍在抽帧。保持原连接和项目，用原 `assetId` 和每个 `relativePath` 调用 `training_asset_children_get`。优先使用返回路径或错误中的 `details.relativePaths`。若未收到回执，按 time-v1 将毫秒数左补零至至少 9 位，例如 3 秒对应 `frames/time-v1/time_000003000.jpg`。
5. 发布前可能返回 404，依次等待 5、10、20 秒，最多回查三轮。每轮对未确认路径去重，遵守限流及用户时限。权限错误时停止。仍未确认就报告待核对的时间点，禁止自动重发抽帧。用户要求重试时先回查，说明重复解码风险，只提交仍缺失的时间点。
