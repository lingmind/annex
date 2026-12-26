# LingMind 独立推理平台 1.0.14

1.0.14 将安装脚本和 Helm 下载地址迁至 MinIO 的 `annex/inference/`，沿用 1.0.13 的镜像及资源配置。

1.0.13 将 Cortex Infer 更新至 2.2-b692，包含原始 SEI 数据透传和 SAM3 的 CUDA 预热显存优化。Onyx 同步更新至 2.2-b1586，用于解析新格式。离线升级请同时预载这两个镜像。Flux、Radix 和资源默认值保持不变。

sources.json 记录提交、构建链接、镜像标签和推送摘要。这里交付 Helm Chart 和脚本，K3s 由现场提供，镜像从 Harbor 拉取。默认安装本地 PostgreSQL、Redis，模型和旧业务数据需另行恢复。

## 1.0.5 命名空间与升级

全新安装默认由脚本创建下列命名空间。Helm 发布记录保留在 lingmind，发布名为 inference。设置 NAMESPACE 会同时替换发布命名空间和各组件的 lingmind 前缀。

| 命名空间 | Deployment | 数据卷 |
| --- | --- | --- |
| lingmind-flux | flux | 无 |
| lingmind-radix | radix | inference-uploads |
| lingmind-onyx | onyx、onyx-worker | 无 |
| lingmind-cortex-infer | cortex-infer | 可选的只读模型卷 |
| lingmind-postgres | postgres | inference-postgres |
| lingmind-redis | redis | inference-redis |

外接 PostgreSQL 或 Redis 时跳过对应服务及命名空间。单独安装 Infer 沿用指定命名空间。跨命名空间访问使用 service.namespace，需允许集群 DNS 和组件间网络。自定义 imagePullSecrets 需预先在各使用方命名空间创建。模型卷应位于 Cortex Infer 所在命名空间。脚本按需创建 Secret，PostgreSQL 只取得数据库密码，Redis 密码分发给 Radix、Onyx 和本地 Redis。预置凭据仍从发布命名空间读取。备份时覆盖全部相关命名空间。

已有 1.0.4 单命名空间安装升级时，脚本检测原 Onyx 配置或上传卷并保留原布局。全新安装可用 --set splitNamespaces=false 选择单命名空间。不要直接用 Helm 切换布局，已有 PVC 和 Secret 无法自动迁移。迁移需单独备份、恢复并验收。卸载和回滚保留脚本预建的命名空间及凭据。旧版 inference 命名空间中的数据不会自动迁移，旧版仍在运行时不要并行部署。

## 单文件安装

在 Bash 中使用固定地址下载并验证发布签名。需要支持 ssh-keygen -Y verify 的 OpenSSH。若发布过程中签名暂不匹配，请稍后重新下载，勿跳过验签。已在安装时请勿重复运行。

```bash
base=https://minio.lingmind.cn:8443/annex/inference
file=install-inference.sh
curl -qfsS "$base/$file" -o "$file" &&
curl -qfsS "$base/$file.sig" -o "$file.sig" &&
ssh-keygen -Y verify -I release -n lingmind-inference -s "$file.sig" \
  -f <(echo 'release ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIK5tKGFl0G7qPEfILjtOXvec3vizl4RTU75gGlL7McM9') < "$file" &&
sudo bash "$file"
```

发布前将 INFERENCE_UPLOAD_CONFIG 指向本机受保护的 curl 配置文件（权限 0600），其中通过 user 和 aws-sigv4 配置仅能写入目标制品的 MinIO 凭据。请勿提交或分发此文件。仓库内运行 ./publish.sh 会执行打包测试、签名并覆盖固定地址下的脚本、签名和 SHA256SUMS，再下载比对。发布时使用本机专用签名密钥，可通过 INFERENCE_SIGNING_KEY 指定路径。私钥不得上传。下载地址不含版本号或日期。校验文件只用于检查传输完整性，使用上面的固定公钥验证来源。

复制发布版 install-inference.sh 即可，内置 Chart 和 180 配置，不需另外解压。使用 Bash 从文件运行。先准备能访问现有集群的管理机。Kubernetes 与 K3s 任选其一，无需重复安装。

```bash
bash install-inference.sh check
bash install-inference.sh
```

首次运行时，认证入口回车复用 180 的 Phoenix 和 Keycloak，也可以填写外部 HTTPS 登录入口和 issuer。PostgreSQL 和 Redis 分别回车采用本地持久卷，密码自动生成。填写 host:port 则使用已有外部实例，需输入相应密码。首次确认 [Y/n] 回车继续，升级 [y/N] 回车取消。所有手填内容直接显示，包括 Onyx 密钥、管理员 sub、PostgreSQL 和 Redis 密码。避免在录屏或共享终端手填凭据。预置值和文件内容不回显。升级再次执行同一命令，沿用已有 Helm 参数和 Secret。通过 -f 可覆盖现场配置。check 只验证集群 API、Helm 查询及本地渲染。

从 Helm 开始等待时计时，每 30 秒发起一次 Pod 查询。时间戳表示实际发起时间，结果返回后另列查询用时。慢查询不会顺延后续检查，错过的时间点跳过。Helm 结束时立即报告结果。分命名空间模式需要跨命名空间列出 Pod 的权限。进度按当前 Pod 统计，升级期间可能包含旧 Pod。最终结果以 Helm 退出状态为准。

在目标 K3s 服务器上，如需管理员权限读取配置，请用 sudo bash install-inference.sh。通过 SSH 可运行 bash install-inference.sh user@host，远端用户需有配置读取权限，脚本不会远程提权。

脚本按顺序使用显式 KUBECONFIG、本机 /etc/rancher/k3s/k3s.yaml、~/lingmind/kube/config-lm、~/.kube/config。选定后失败即停止。默认本机 K3s API 为 https://127.0.0.1:6443，180 为 https://192.168.5.180:6443。使用非默认地址时设置 EXPECTED_SERVER。安装前确认终端显示的 API 对应目标服务器。

## Onyx 模型部署

首次安装时，Apex 地址默认使用 180 网关 `https://apex.lingmind.cn`。环境 ID 没有默认值，请填写当前目标在 Platform 中注册的 24 位十六进制 ID。回车跳过后，Onyx API 和 Worker 只会收到 `APEX_API_URL`，不会收到 `APEX_ENVIRONMENT_ID`。此时需要手动导入模型依赖，后续可以升级补填。更换网关时请确认它可信，Onyx 会向它转发调用者的授权信息。

单文件脚本升级时保留 Helm 中显式保存的 ID。仅使用旧版内置默认值的站点升级时需显式传入目标 ID 才能继续自动部署模型。传入 `--set-string apex.environmentId=` 可清空已保存的目标。安装或升级均可通过 `-f site.yaml` 或下列参数覆盖。仅手动导入模型时可传 `--set apex.enabled=false`。纯 Cortex Infer 部署不使用 Apex。

```bash
sudo bash install-inference.sh --set-string apex.apiUrl=https://apex.example.org --set-string apex.environmentId=0123456789abcdef01234567
```

配置生效后仍需确保 Apex 的目标环境可回调当前 Onyx，模型制品存在且当前账号有权限。

## 回车读取 180 凭据

首次安装使用默认 180 认证时，Onyx 客户端密钥和初始管理员 sub 可分别手填或回车。回车先读取 /etc/lingmind/inference/180 下的 onyx-client 和 admin-sub 单行文件（目录 0700、文件 0600，可用 INFERENCE_180_DIR 修改目录），再读取目标命名空间中名为 <release>-bootstrap-180 的 Secret，键分别为 KEYCLOAK_CLIENT_SECRET 和 LM_BOOTSTRAP_ADMIN_SUBJECT。管理员 sub 是 180 中指定账号的稳定标识，不要填用户名、密码或完整令牌。

设置 ONYX_SECRET_FILE 或 ADMIN_SUBJECT_FILE 会直接使用指定文件。自定义认证不自动套用 180 预置值。新机器尚未预置时可手填，也可在另一终端放好文件后回车重试。升级复用已有应用 Secret。勿把凭据上传到公开下载目录。

## 先核对环境

- 新装 K3s 不会恢复原有数据库、队列、模型、上传文件、密钥和业务配置。拆除旧环境前请在集群外备份并验证恢复。新集群不能直接使用旧集群的 svc.cluster.local 地址。使用默认配置时，脚本会在目标集群创建这两项依赖，不会导入旧数据。
- 需要 Bash、OpenSSL、tar、kubectl 和 Helm 3。K3s 可使用自带的 k3s kubectl。默认内网模式从 Annex MinIO 下载并校验临时 Helm 3.18.6，仅支持 Linux amd64。online 模式从 get.helm.sh 下载。offline 模式可从脚本同目录读取 helm-v3.18.6-linux-amd64.tar.gz，所有启用的镜像必须提前导入，默认六个。
- 先确认集群可拉取 images.txt 中的全部镜像，必要时设置 imagePullSecrets。确认默认 StorageClass 可分配 10Gi 上传卷、20Gi PostgreSQL 卷和 5Gi Redis 卷。Cortex Infer 的 CPU 模式默认请求 1 核、1 GiB，使用上限为 4 核、4 GiB。进程前向线程和每个 ONNX Runtime 会话的算子线程均为 4，Worker 并发仍为 1。GPU 可用 -f gpu.yaml，需提前配置 NVIDIA RuntimeClass 和设备插件。已有模型卷用 cortex.modelClaim 只读挂载至 /models。
- values-180.yaml 使用共享 Phoenix、Keycloak。确认 onyx-service 有 lingmind.service scope 和 radix-service 受众。外接时在 site.yaml 填写已准备好的专用空 PostgreSQL 库、授权用户和独立 Redis，避免复用其他项目的队列或业务库。默认登录需配置初始管理员。
- 本地模式生成 6 个 Service 和 7 个 Deployment，两项均外接时生成 4 个 Service 和 5 个 Deployment，Onyx API 与 Worker 复用镜像。Flux 默认在所在节点通过 hostPort 80 提供 HTTP 入口。安装前确认端口空闲且仅允许可信网络访问。已有网关或只需集群内访问时使用 --set flux.hostPort=0。
- 请使用新 release。不能直接接管 Apex 或旧版内置数据库。旧版需先备份并迁移数据、密钥和模型，保留旧环境直到业务验证完成。

### CPU 推理资源

完整部署与单独部署 Infer 均采用上述默认值。调度请求由 `cortex.requests.cpu` 和 `cortex.requests.memory` 指定，上限由 `cortex.cpu` 和 `cortex.memory` 指定。降低上限时请确保对应请求不超过上限。4 GiB 是容器上限，节点上的系统和其他服务也会占用内存。在 4 GB 节点上运行大模型或多路推理可能出现内存不足。

`cortex.threads` 同时设置前向线程和 CPU 会话的算子线程数，可通过 `cortex.cpuIntraThreads` 单独调整后者。多路并行时，各会话有独立线程池。下面的例子将上限调为 2 核、2 GiB，并使用 2 个前向线程、每个会话 1 个算子线程。

```bash
sudo bash install-inference.sh --set cortex.cpu=2 --set cortex.memory=2Gi --set cortex.threads=2 --set cortex.cpuIntraThreads=1
```

## 非交互安装与自定义配置

在交付目录执行。仓库源码中交互入口为 scripts/install-inference.sh，发布包中也提供 install-inference.sh。仅渲染不会访问集群。

```bash
shasum -a 256 -c SHA256SUMS
cp site.example.yaml site.yaml
# 编辑 site.yaml，核实数据库、Redis、存储和入口
./install-inference.sh render -f site.yaml
./install-inference.sh images -f site.yaml
```

两项均外接时，非交互首装需要四份权限为 0600 的单行文件，依次为 Onyx 客户端密钥、管理员稳定 sub、数据库密码和 Redis 密码。请勿提供完整登录令牌。安装脚本生成 Radix 内部密钥，复用已有 Secret。本机模式只需前两项，使用空的 site.yaml（内容为 {}）即可使用默认配置。请独立备份 Secret、数据库、Redis 和上传卷。

```bash
ONYX_SECRET_FILE=/secure/onyx-client \
ADMIN_SUBJECT_FILE=/secure/admin-sub \
DATABASE_PASSWORD_FILE=/secure/db-password \
REDIS_PASSWORD_FILE=/secure/redis-password \
./install-inference.sh install -f site.yaml
```

升级时单文件脚本会加载上次的用户参数。底层 install.sh 直接使用 --reset-values，单独调用时需带齐所有配置。Helm 等待就绪并在失败时自动回滚其管理的资源，数据库变更、预建 Secret 和保留卷不在回滚范围。offline 模式要求节点预先导入能按摘要解析的镜像。可设置 CHART_URL 和 CHART_SHA256 下载并校验 HTTPS 制品。离线使用本地 tgz。

## 远程与验收

可将交付包复制到已有 kubectl 和 Helm 的管理机。通过 SSH 在管理机执行上述命令，使用管理机上的凭据，禁止把凭据放入交付包。检查 kubectl get deploy,svc,pvc -A 和 helm -n lingmind status inference。通过 http://节点IP/login 打开登录页，验证 /health、管理员登录、模型导入、巡检方案和单次推理。确认 Worker 消费任务且结果可查。

infer-cpu.yaml 只用于单独安装 Cortex Infer，必须使用不同 release。完整 CPU 部署无需该文件。

### 1.0.3 数据库初始化和恢复

Radix 等待 PostgreSQL，已有 Strapi 库先执行前置迁移。Strapi 健康后执行后置迁移，成功才通过启动探针。Onyx API 和 Worker 等待 Radix 服务就绪。请使用具备建表与迁移权限的专用数据库，并在升级前备份。

首次安装超时且 Helm 已自动卸载时，先核实原配置、备份数据。仅当原来使用 180 认证、本地 PostgreSQL 和 Redis，三个 PVC 均属于同一发布且已绑定，各命名空间原始凭据 Secret 均完整时，才可在目标机使用 `RESUME_RETAINED=true bash install-inference.sh` 按原配置恢复。脚本不能验证原密钥内容或已删除的配置。正常升级无需该变量。
