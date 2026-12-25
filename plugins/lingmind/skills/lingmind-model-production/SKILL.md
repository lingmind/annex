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
