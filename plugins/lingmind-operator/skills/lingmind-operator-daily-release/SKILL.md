---
name: lingmind-operator-daily-release
description: 工作日业务组件升级、Jenkins 构建与查询、Alpha 验收和同批推广。内置批次锁定和业务抽检，配合 Operator 部署技能，仅适用于已配置本地 CI 的 Codex。
---

# 工作日业务组件升级

先读 [Agent 绑定](../../references/agent-binding.md)、[环境选择](../lingmind-operator-environment-context/SKILL.md) 和 [服务部署](../lingmind-operator-service-deploy/SKILL.md)。日常批次检查无需其他业务插件。查询、演练、更新插件均不授权构建或部署。

在本技能目录执行。Jenkins 仅使用本机已有授权和受信的 Matrix CLI。CI 只构建，不连接目标环境。Vertex 按下文的 Apex 配置流程发布，其余运维操作使用 Operator。登录态抽检仅调用业务只读接口。出现拒绝、状态不明或环境漂移时停止该项，不得切换路径重试。

1. 只读运行 `python3 scripts/daily.py check alpha`。需要环境读取、观测、服务部署权限，不需要备份或伸缩。核对工具、环境、配置唯一版本和 Agent，agentUpgrade 为 null 表示只有静态目录。缺失或重复配置、未覆盖的命名空间须复核。返回能力不保证具体计划获准。
2. 服务限 crux、radix、phoenix、vertex、onyx、flux、cortex。使用 `bash scripts/ci.sh status crux`，历史构建可加 `--number 925`。需 Jenkins 任务及构建读取权限。核对队列、远端 main、上批实装版本、差异及迁移。mainParameters 仅核对部分参数，必须另外确认 checkoutRefs、实际 SHA、推送镜像及仓库摘要。不可将最近成功当作已部署。
3. 仅在本批授权构建、已有构建不足且具备对应任务 Build 权限时调用 `bash scripts/ci.sh build crux --confirmed-main-sha "$SHA"`，SHA 来自本次独立核对的远端 main。自动检查最近 25 个构建，复用匹配的成功构建，否则提交一次并等待。本机只支持 2.2 任务，Vertex 构建 all，Cortex 仅 infer，禁止 train、worker、系统组件及自动发布。超时或中断先查队列和记录，不能重复下发。
4. 执行下方批次锁定与复核。先在 alpha 发布和验证。Vertex 按整组配置更新，其余服务按 Operator 计划执行。配置服务名与 Deployment 分开验证，逐个核实容器和镜像。多镜像、独立 Infer、迁移或存储配置无法由现有计划安全覆盖时标明未覆盖，禁止代填或强推。
5. 按计划呈现变更、风险、到期、回退边界，取得对应确认，执行一次并核验状态。对照锁定版本检查所有副本、迁移、重启、告警、入口、登录态业务及 Onyx 到 Infer 的推理。未验证的项目单列。仅在 alpha 验收通过且本批获明确推广确认后，逐个检查批准的 beta、wf3b、scac、180（LingMind）子集并按同批摘要推广。禁止 s11 和其他环境，禁止沿用历史确认或混入新构建。

## Alpha 批量预览、确认和验收

工作日任务优先走本节。仅在已有本批发布授权时准备计划。只读排查使用 check，不能因此执行升级。继续使用原有 Vertex 整组配置和客户端验证路径，禁止把 Vertex 拆成 Deployment。推广仍需另行确认。

1. 按下文生成七组件锁。DIR 为权限 0700 的新批次目录，PREV 为上次实装 Radix 对应的锁目录，REPO 为可信的 Radix Git 仓库。确认现场标签与旧构建 SHA、仓库摘要一致。旧锁缺少批次指纹时仅用于历史比对。核对两个数据库迁移目录、迁移程序和兼容性。检查版本差异和迁移结果无需安装备份执行器，禁止自行安装或启用备份计划。
2. 运行 `python3 -B scripts/gates.py "$DIR" --previous "$PREV" --repo "$REPO" --prepare`。检测到新增迁移时自动请求 radixMigration。必须核实 Agent 支持及部署权限。仅在明确需要核验已有备份时追加 `--backup-plan "$BACKUP_PLAN_ID"`，此时服务端强制检查备份权限、时效和归属。默认不依赖备份服务，须提示镜像回退无法撤销数据变更。服务端按固定摘要执行前置 Job、滚动升级、后置 Job。迁移成功证据是两个 Job 成功，业务规则结果还须独立抽查。任何阶段失败或不明立即停止，禁止自动恢复数据库、补发或改用普通镜像计划。
3. 迁移受阻时如需单独评审无依赖服务，可用独立新目录和同批锁，加 `--independent` 代替 PREV、REPO 和备份参数，仅覆盖 Crux、Phoenix、Infer 和 Flux。不能据此宣称全批完成。预览失败时先查原计划，及时取消尚未使用的计划，禁止重复提交。预览文件含一次性确认材料，只留在本机私有目录，不得打印、上传或提交。
4. 汇总每个待执行计划的 ID、目标、前置条件、影响、风险、到期时间、迁移清单和回退边界，展示 reviewId。允许用户一次明确确认所列全部计划。reviewId 只标识清单，不能代替用户的明确答复。未获确认不得执行。获准后将同一命令的 `--prepare` 和备份参数替换为 `--approved-review "$REVIEW_ID"`。脚本重新校验锁与现场计划，按顺序逐项向 Apex 提交原计划。遇到过期、漂移、中断或结果未知，检查 submitted 文件对应的原计划，停止后续操作，禁止沿用旧确认。只有 Radix 前后迁移及就绪证据齐备，才可继续依赖它的 Onyx。
5. 完成 Vertex 验收和八份回执后运行 `python3 -B scripts/gates.py "$DIR" --accept`，两次检查间隔 62 秒并验证登录态接口。跳过未变化的镜像、缺回执或分批执行时，逐项只读核对，不能伪造全批回执。真实推理、规则结果、客户端及告警单独列出，未实测不能算通过。不得自行推广。按计划保留审计记录，终态或取消后清理私有预览中的令牌。

## 摘要与部署后检查

在计划生成前核对 check 的 digestPlanSchema 和实时能力。对于已固定摘要的镜像，升级计划使用发布锁中已核实的 imageDigest（完整 sha256 摘要），保留独立的 imageTag，不传任意仓库地址。若计划返回 requiresAgentUpgrade=true，只能预览，说明原因并取消该预览，不能计为可执行或已升级。切勿为绕过限制而删除摘要。service_config_binding_missing、deployment_image_mismatch、target_image_digest_required 分别检查绑定、镜像和目标摘要。权限拒绝需单独核查。

非 Vertex 的 Operator 计划发布后执行 `python3 scripts/daily.py verify alpha --plan-id "$PLAN_ID" --tag "$TAG"`。固定摘要计划要加 `--digest "$DIGEST"`。该入口只用原计划状态和实时诊断，不会提交或重发部署。状态不明时只核对原计划，未通过检查时停止推广。核对返回的工作负载与本批目标，检查警告和重启变化，稳定窗口后重复验证，并独立核实业务接口。verified 仅覆盖发布证据、当前代次和就绪情况，不能替代业务验收。

## 批次与只读验收

- 选一个尚不存在的私有目录 DIR，运行 `bash scripts/ci.sh lock "$DIR"`。核对七个 main、Jenkins 实际检出及十份仓库摘要，二次核对 main 后生成 source-lock.json 和 release-lock.json。缺少匹配构建时停止，不自行补建。首次执行前运行 `bash scripts/ci.sh verify-lock "$DIR"`，发生漂移时停止并重新评审，执行中禁止混批。
- `python3 -B scripts/batch.py "$DIR"` 列出 Alpha 的八个非 Vertex 计划目标和一份 Vertex 配置目标。没有变化的组件跳过写入，仍核验运行版本。
- 若八个计划均有真实回执，按 `{"batch":"批次指纹","plans":{"部署名":"计划 ID"}}` 保存映射。运行 `python3 -B scripts/batch.py "$DIR" --receipts receipts.json`，同时核对同批次的 Vertex 前后记录。部分更新时逐项验收，禁止伪造回执。
- `bash scripts/business.sh alpha` 使用本机业务账号登录并抽检只读接口。不得输出凭据和响应正文。接口抽检不涵盖写入、真实推理或端到端链路，必须分别标注覆盖范围。

## 工作日 Vertex 发布和 MQTT 客户端验收

仅在已授权的本机工作日业务升级使用。每个环境先用 Operator 核对 ID、权限及绑定，使用同一批次目录 DIR，ENV 为 alpha、beta、wf3b、scac 或 180。默认按历史 Apex 服务配置安装流程更新整个 Vertex。mqttPlanSchema 仅表示单工作负载接口可选字段，false 不阻止配置发布。不要另发三个 Vertex 升级计划，不升级 Apex、Agent 或系统组件。

每次调用 vertex_verify.py 前，由本机工作日任务通过原发布流程独立采集该环境同名阶段的只读证据，放在批次目录中。插件仅消费脱敏文件并交叉核对 Operator。缺失、超过五分钟、环境不符的证据一律拒绝。before 保存原始清单，不可覆盖。verify 取两次间隔至少 62 秒的样本。不得用 inspect 代替批次证据。

1. 使用本技能的 Matrix 认证入口 `bash scripts/apex.sh "$ENV" check` 核对目标环境、Vertex 状态与配置。该入口先以 Operator 解析环境，再用本机既有平台账号向 Phoenix 获取仅存于内存的会话，调用 Matrix 的 Apex 接口。不要裸调 lm、复制 Operator 令牌或在参数中传凭据。环境、状态和配置可分别使用 apex-env-get、apex-service-status 和 apex-service-config-get。备份使用 `bash scripts/apex.sh "$ENV" apex-service-config-get --out "$PRIVATE/vertex.yaml"`，文件必须尚不存在。用权限 0700 的私有目录备份原配置，避免输出敏感内容。运行 `python3 -B scripts/vertex_verify.py before "$ENV" --directory "$DIR"`。由 Operator 和当前环境的脱敏发布证据交叉核对控制器，记录项目和发现客户端清单。只读范围限 vertex 的 Deployment、MQTTBroker 和 Pod。不得跳过环境匹配、清单缺失、鉴权失败或批次漂移。
2. 从锁定的 Vertex main 构建读取同一标签与四份摘要。在原配置中仅更新 components.gateway.image.tag、components.media.image.tag、components.mqttOperator.image.tag，原本存在 components.mqttClient.image.tag 时同步更新。保留仓库和其他配置。核对变更范围、连接中断风险、回退依据和当前授权。若目标已一致，跳过配置写入和安装。写前重读比对原配置。仅在获准的本批发布内，用 `bash scripts/apex.sh "$ENV" apex-service-config-set --config-yaml-file "$TARGET"`（需 PyYAML）更新 Vertex 标签。经同一入口读回配置确认后执行一次 `bash scripts/apex.sh "$ENV" apex-service-install`。等待 apex-service-status 的网关、媒体、控制器达到目标并就绪。控制器自行同步客户端，不直接写集群或修改子资源。超时只查原请求，不重复下发。
3. 同步后执行 `python3 -B scripts/vertex_verify.py verify "$ENV" --directory "$DIR"`，以批次锁为准比对两类客户端、镜像、运行摘要和就绪副本，间隔 62 秒复查重启与替换。跟踪控制器同步可限时重做只读核验。核验不通过、清单漂移、数据不足均停止推广并报告。不得将只读检查失败当作需要重新安装的信号。
4. 汇报每个环境的标签、控制器、项目和发现客户端数量、摘要、重启变化及未覆盖项。前后均无 MQTTBroker 且无客户端时标为“无受管客户端，未实测客户端联动”，只确认固定组件，不称客户端验证通过。报告不含凭据，清理私有配置副本。单独排查当前状态可用 `python3 -B scripts/vertex_verify.py inspect "$ENV" --directory "$DIR"` 对照 Harbor 现行标签，只作诊断，不替代批次核验。
