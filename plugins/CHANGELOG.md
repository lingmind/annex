# Plugin source changes

## 未发布

- Codex 支持从 GitHub 安装完整业务技能，通过 Connect 独立授权和切换环境。

- 工作日发布和批次验收由独立的 30-lingmind-devops-cicd 技能提供。Operator 保留通用的部署、观测、诊断和备份能力。

## 1.8.1

- Operator 修复工作日 Vertex 发布调用 Matrix 时缺少 Apex 认证的问题。复用本机平台登录，按环境校验目标，认证失败时停止。
- Operator 增加工作日业务发布检查、main 批次锁定与 Alpha 验收。Vertex 沿用 Apex 配置安装，逐项核验项目和发现客户端的镜像摘要、就绪副本及重启变化。
- Operator 新增只读备份预检，区分账号权限、执行器状态和部署配置。旧版网关的静态能力列表不再作为环境就绪依据。

## 1.8.0

- 按业务领域组织 LingMind Skills，单独提供摄影测量建模流程，补充项目治理与任务结果回读指引。
- 统一两个插件、npm 包、锁文件和安装指南的版本。发布前回下载并校验全部发行附件。

## 1.7.0

- 通过已登记的 Connect 发现业务任务工具，并按关联账号及环境调用所属组件。
- 模型生产使用成员与帧的一一映射、逐图检查和修正回读清单，以及独立测试集的正式评估结果。

## 1.6.1

- 设备操作通过现有操作日志和设备状态回读。

## 1.6.0

- Discover owner-published business tools directly through Phoenix. Job review uses the normal CVAT operation and a chat confirmation for the named Jobs.


## 1.5.9

- Guide assignment of annotation Jobs through the CVAT capability and verify the native assignee before frame review.

## 1.5.8

- Use the current plugin identity for annotation access and the standard chat-confirmed action plan for Job acceptance.

## 1.5.7

- Describe plan-bound user approval of named annotation jobs, readback of native job states, and verification of the sealed training dataset.

## 1.5.6

- Use LingMind unified authentication and role permissions for platform admission. Describe the same user’s one-time annotation session link and native CVAT object access.

## 1.5.5

- Clarify the existing Phoenix login, AI operations role and per-user CVAT Job access checks for model production.

## 1.5.4

- Add a model production skill for dataset sampling, frame-level annotation review, training and evaluation via the connected environment.

## 1.5.3

- Recover from revoked DSH grants by starting the browser consent flow instead of failing plugin activation.
- Report the OAuth helper's own failure reason in the host plugin diagnostic, so a locked or unavailable keychain is visible.

## Unreleased — unified Agent release 1.5.0

- Use one release version for App, WorkBuddy, Doubao and DSH packages.
- Add a common installation entry and deterministic archives with release checksums.
- Generate a real DSH Cordis overlay and provide a stdio OAuth helper backed by the OS keychain.
- Use only the registered Codex App; remove native marketplace packages, duplicate manifests and obsolete release scripts.
- Keep publication and host qualification separate from successful packaging.

- Add a GitHub-installable npm package and native DSH bundle without install-time build scripts.
- Automatically prepare OAuth dependencies and reuse existing DSH grants.
- Replace host ZIP downloads with GitHub installation and add tag-triggered Release drafts plus commit-pinned DSH indexes.

## Earlier unreleased changes

- Add reusable capability-feedback guidance for business and Operator workflows.
- Keep account snapshots, operational receipts and customer assets outside public source and packages.
- Accept private binding files explicitly during account packaging and test using fictional fixtures.
- Render generic daily reports with LingMind branding and caller-provided department ordering.

## Repository distribution 1.4.0

- Generate two native MCP repository plugins from canonical Skills and references.
- Provide per-environment OAuth setup and an independent Operator connection.
- Preserve unrelated native connections and reject conflicting endpoints or callback URLs.

## App-backed sources 1.3.0

- Support registered App dependencies and host-managed environment authorization.
- Include LingMind branding, reusable Skills and repository metadata.

## Portable sources 0.3.x

- Add portable manifests, cloud archive generation and explicit environment selection.
- Provide business query, write, planned action, async job and daily report workflows.
- Provide Operator observation, incident analysis, deployment, maintenance and backup workflows.
