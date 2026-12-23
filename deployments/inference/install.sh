#!/usr/bin/env bash
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
chart=${CHART:-$here/chart}
if [[ -z ${CHART:-} && -f "$here/lingmind-inference-1.0.13.tgz" ]]; then
  chart="$here/lingmind-inference-1.0.13.tgz"
fi
release=${RELEASE:-inference}
namespace=${NAMESPACE:-lingmind}
mode=${1:-help}
if (($#)); then shift; fi

usage() {
  cat <<'HELP'
Usage: ./install.sh {render|images|install|offline} [-f site.yaml] [--set-string key=value]
  render     print manifests without contacting Kubernetes
  images     print exact image references to stage on the node
  install    install or upgrade on the current kubectl context
  offline    same, using only preloaded container images
First install: provide ONYX_SECRET_FILE and ADMIN_SUBJECT_FILE. External services
require DATABASE_PASSWORD_FILE and/or REDIS_PASSWORD_FILE or existing Secrets.
Defaults to 180. Override KUBECONFIG and EXPECTED_SERVER together.
Apex: --set-string apex.apiUrl=https://apex.example.org --set-string apex.environmentId=<24-hex-id>
Options: NAMESPACE, RELEASE, CHART (local directory or archive), TIMEOUT.
HELP
}
case "$mode" in
  help|-h|--help) usage; exit 0 ;;
  render|images|install|offline|check) ;;
  *) usage >&2; exit 2 ;;
esac
fail() { echo "ERROR: $*" >&2; exit 1; }
if [[ $mode == offline && -n ${CHART_URL:-} ]]; then fail "offline mode requires a local chart"; fi
if [[ -n ${CHART_URL:-} ]]; then
  [[ $CHART_URL == https://* && ${CHART_SHA256:-} =~ ^[0-9a-f]{64}$ ]] || fail "HTTPS and CHART_SHA256 required"
  temp=$(mktemp -d)
  trap 'rm -rf "$temp"' EXIT
  chart="$temp/chart.tgz"
  curl -fsSL --proto '=https' "$CHART_URL" -o "$chart"
  if command -v sha256sum >/dev/null; then digest=$(sha256sum "$chart"); else digest=$(shasum -a 256 "$chart"); fi
  [[ ${digest%% *} == "$CHART_SHA256" ]] || fail "chart checksum mismatch"
fi
[[ -e "$chart" ]] || fail "local chart missing: $chart"
command -v helm >/dev/null || fail "Helm 3 required"
custom=0
args=(-n "$namespace")
if [[ -f "$here/values-180.yaml" ]]; then args+=(-f "$here/values-180.yaml"); fi
first_override=${#args[@]}
while (($#)); do
  case "$1" in
    -f|--values|--set|--set-string)
      (($# >= 2)) || fail "missing value for $1"
      if [[ $1 == -f || $1 == --values ]]; then
        [[ -f $2 ]] || fail "local values file required"
      fi
      custom=1
      args+=("$1" "$2"); shift 2 ;;
    *) fail "unsupported option: $1" ;;
  esac
done
if [[ $mode == offline ]]; then args+=(--set-string pullPolicy=Never); fi
render() { helm template "$release" "$chart" "${args[@]}"; }
case "$mode" in
  render) render; exit ;;
  images) render | awk '$1=="image:" {gsub(/"/,"",$2);print $2}' | sort -u; exit ;;
esac

command -v kubectl >/dev/null || fail "kubectl required"
export KUBECONFIG="${KUBECONFIG:-$HOME/lingmind/kube/config-lm}"
if [[ ${INFERENCE_WIZARD:-0} == 1 && ! -r $KUBECONFIG ]]; then
  fail "无法读取 ${KUBECONFIG}，请确认集群配置及其读取权限"
fi
context=$(kubectl config current-context)
server=$(kubectl config view --minify -o 'jsonpath={.clusters[0].cluster.server}')
[[ $server == "${EXPECTED_SERVER:-https://192.168.5.180:6443}" ]] || fail "Unexpected cluster $server"
unset HELM_KUBECONTEXT HELM_KUBEAPISERVER HELM_KUBETOKEN
args+=(--kube-context "$context")
k() { kubectl --context "$context" -n "$namespace" "$@"; }
exists_in() {
  local found
  found=$(kubectl --context "$context" -n "$1" get "$2" "$3" --ignore-not-found -o name) || fail "cannot check $1/$2 $3"
  [[ -n "$found" ]]
}
exists() { exists_in "$namespace" "$@"; }
# Never move a live single-namespace stack or its retained volumes on upgrade.
shared=no
if exists configmap "$release-onyx" || exists pvc "$release-uploads"; then
  shared=yes
  args+=(--set splitNamespaces=false)
fi
manifests=$(render)
[[ $mode != check ]] || export INFERENCE_WIZARD=1
if [[ ${INFERENCE_WIZARD:-0} == 1 ]]; then
  for tool in helm kubectl openssl; do command -v "$tool" >/dev/null || fail "缺少 $tool"; done
  [[ $(helm version --template '{{.Version}}') == v3.* ]] || fail "需要 Helm 3"
  kubectl --request-timeout=10s get --raw=/version >/dev/null || fail "集群不可达"
  echo "目标 $server  命名空间 $namespace  发布名 $release" >&2
  prior=$(helm list --kube-context "$context" -n "$namespace" --all --filter "^$release$" -q)
  if [[ -n $prior ]]; then
    [[ $prior == "$release" ]] || fail "发布名不唯一"
    old=$(mktemp)
    trap 'rm -f "$old"; if [[ -n ${temp:-} ]]; then rm -rf "$temp"; fi' EXIT
    helm get values "$release" --kube-context "$context" -n "$namespace" -o json > "$old"
    # Preserve site settings unless explicitly overridden, but do not silently pin old images.
    if grep -Eq '"(images|inferOnly)"[[:space:]]*:' "$old"; then
      fail "已有自定义镜像或单服务配置，请核对后用 install.sh 和完整 values 升级"
    fi
    # Site settings take precedence over the bundled 180 defaults.
    args=(-n "$namespace" -f "$old" "${args[@]:$first_override}")
  elif [[ $mode != check && $custom == 0 ]]; then
    [[ -t 0 ]] || fail "首次非交互安装请提供 -f site.yaml"
    ask_setting() {
      local field=$1 label=$2 default=$3 value
      read -r -p "$label [$default]：" value
      value=${value:-$default}
      [[ $value =~ ^[a-zA-Z0-9_][a-zA-Z0-9_.-]*$ ]] || fail "配置值不合法"
      args+=(--set-string "$field=$value")
    }
    preset() {
      awk -v key="$1:" '$1==key {gsub(/"/,"",$2); print $2; exit}' <<<"$manifests"
    }
    ask_endpoint() {
      local field=$1 label=$2 default_port=$3 answer host port
      while true; do
        read -r -p "${label}地址 [回车自动安装到本机，外部请填 host:port]：" answer || fail "输入中断"
        if [[ -z $answer ]]; then
          if [[ $field == database ]]; then host=$(preset DATABASE_HOST); else host=$(preset REDIS_HOST); fi
          echo "使用本地 ${label}  ${host}:${default_port}" >&2
          return 0
        fi
        host=${answer%%:*}
        port=$default_port
        if [[ $answer == *:* ]]; then port=${answer#*:}; fi
        if [[ ! $host =~ ^[a-zA-Z0-9][a-zA-Z0-9.-]*$ || ! $port =~ ^[1-9][0-9]{0,4}$ ]] || ((port > 65535)); then
          echo "请填写主机名或 IP，可加 :端口" >&2
          continue
        fi
        if [[ $host != *.svc.cluster.local && $host != *.svc ]]; then
          if command -v timeout >/dev/null; then
            if ! timeout 4 bash -c 'exec 3<>"/dev/tcp/$1/$2"' _ "$host" "$port" 2>/dev/null; then
              echo "当前主机无法连接 $host:${port}，请核实后重填，或按 Ctrl+C 退出。" >&2
              continue
            fi
          elif command -v nc >/dev/null; then
            if ! nc -z -w 4 "$host" "$port" 2>/dev/null; then
              echo "当前主机无法连接 $host:${port}，请核实后重填。" >&2
              continue
            fi
          else
            echo "未找到 timeout 或 nc，未检查连通性。" >&2
          fi
        fi
        if [[ $field == database ]]; then external_database=yes; fi
        echo "使用外部 ${label}  ${host}:${port}" >&2
        args+=(--set-string "$field.host=$host" --set "$field.port=$port")
        break
      done
    }
    echo "手填内容会直接显示在终端，包括密钥和密码。请留意录屏和终端记录。" >&2
    echo "部署到 ${server}，默认复用 180 认证，在本机创建 PostgreSQL 和 Redis。" >&2
    read -r -p "认证入口 [180，回车使用 https://phoenix.lingmind.cn，或输入 HTTPS 地址]：" login || fail "输入中断"
    if [[ -n $login && $login != 180 ]]; then
      read -r -p "OIDC issuer [https://keycloak.lingmind.cn/realms/lingmind]：" issuer || fail "输入中断"
      issuer=${issuer:-https://keycloak.lingmind.cn/realms/lingmind}
      [[ $login == https://* && $issuer == https://* && $login != *,* && $issuer != *,* ]] || fail "请输入 HTTPS 地址"
      args+=(--set-string "authentication.login.endpoint=$login" --set-string "authentication.services.issuer=$issuer")
    fi
    apex_url=$(preset APEX_API_URL)
    read -r -p "Apex 地址 [180，回车使用 ${apex_url}，或输入 HTTPS 地址]：" gateway || fail "输入中断"
    if [[ -n $gateway && $gateway != 180 ]]; then
      [[ $gateway =~ ^https://[a-zA-Z0-9.-]+(:[0-9]+)?/?$ ]] || fail "请输入 Apex HTTPS 地址"
      args+=(--set-string "apex.apiUrl=$gateway")
    fi
    read -r -p "Apex 环境 ID [填写 Platform 中当前环境的 ID，回车跳过自动部署模型]：" target_id || fail "输入中断"
    if [[ -n $target_id ]]; then
      [[ $target_id =~ ^[[:xdigit:]]{24}$ ]] || fail "Apex 环境 ID 应为 24 位十六进制字符"
      args+=(--set-string "apex.environmentId=$target_id")
    fi
    external_database=no
    ask_endpoint database PostgreSQL 5432
    if [[ $external_database == yes ]]; then
      ask_setting database.name 数据库名 "$(preset DATABASE_NAME)"
      ask_setting database.username 数据库用户 "$(preset DATABASE_USERNAME)"
    fi
    ask_endpoint redis Redis 6379
  fi
  manifests=$(render)
  if [[ $mode == check ]]; then
    echo "集群 API 可达，Helm 发布查询及模板渲染通过。未测试数据库、Redis 或镜像拉取。"
    exit 0
  fi
  if [[ $shared == yes ]]; then
    echo "检测到原有资源，保留单命名空间 ${namespace}，未迁移数据。" >&2
  fi
  echo "部署命名空间：$(awk '/^  namespace:/ {gsub(/"/,"",$2);if(!seen[$2]++) printf "%s ",$2}' <<<"$manifests")" >&2
  flux_port=$(awk '$1=="hostPort:" {print $2; exit}' <<<"$manifests")
  if [[ -n $flux_port ]]; then
    echo "Flux 将通过节点 HTTP 端口 ${flux_port} 提供访问，请确认端口空闲。仅限集群内访问可设置 --set flux.hostPort=0。" >&2
  fi
  if [[ -t 0 && ${AUTO_APPROVE:-false} != true ]]; then
    printf '%s\n' "$manifests" | grep -E '^  (LM_AUTH_UPSTREAM|KEYCLOAK_ISSUER_URL|APEX_API_URL|APEX_ENVIRONMENT_ID|DATABASE_HOST|DATABASE_PORT|DATABASE_NAME|DATABASE_USERNAME|REDIS_HOST|REDIS_PORT):' >&2 || true
    if [[ -z $prior ]]; then
      read -r -p "确认在 $server 安装 $namespace/${release}？[Y/n] " answer || fail "已取消"
      answer=${answer:-y}
    else
      read -r -p "确认在 $server 升级 $namespace/${release}？[y/N] " answer || fail "已取消"
    fi
    [[ $answer == y || $answer == Y ]] || fail "已取消"
  fi
fi

echo "Context: $context  Namespace: $namespace  Release: $release" >&2
targets=$(awk '/^kind:/ {deploy=($2=="Deployment")}
  deploy && /^  name:/ {app=$2}
  deploy && /^  namespace:/ {gsub(/"/,"",$2); print app,$2; deploy=0}' <<<"$manifests")
[[ -n $targets ]] || fail "无法识别 Deployment 及命名空间，请使用配套 Chart"
apps=$(awk '{printf "%s%s",(NR==1?"":","),$1}' <<<"$targets")
split=no
if grep -Fqx "onyx $namespace-onyx" <<<"$targets"; then split=yes; fi
component_ns() {
  if [[ $split == yes ]]; then echo "$namespace-$1"; else echo "$namespace"; fi
}
# Only use the 180 defaults with the original issuer, token endpoint and client.
is_180() {
  local issuer=https://keycloak.lingmind.cn/realms/lingmind
  grep -Fqx '  LM_AUTH_UPSTREAM: "https://phoenix.lingmind.cn"' <<<"$manifests" &&
  grep -Fqx '  LM_SERVICE_CLIENT_ID: "onyx-service"' <<<"$manifests" &&
  grep -Fqx "  KEYCLOAK_ISSUER_URL: \"$issuer\"" <<<"$manifests" &&
  grep -Fqx "  LM_SERVICE_TOKEN_ENDPOINT: \"$issuer/protocol/openid-connect/token\"" <<<"$manifests" &&
  ! grep -q '^  LM_USER_ISSUER:' <<<"$manifests"
}
auto_180() {
  local dir=${INFERENCE_180_DIR:-/etc/lingmind/inference/180}
  local file key encoded
  case $1 in
    ONYX_SECRET_FILE) file=onyx-client; key=KEYCLOAK_CLIENT_SECRET ;;
    ADMIN_SUBJECT_FILE) file=admin-sub; key=LM_BOOTSTRAP_ADMIN_SUBJECT ;;
    *) return 1 ;;
  esac
  if [[ -f $dir/$file && -r $dir/$file ]]; then
    cat "$dir/$file"
    return
  fi
  encoded=$(k get secret "$release-bootstrap-180" --ignore-not-found -o "jsonpath={.data.$key}" 2>/dev/null) || return 1
  [[ -n $encoded ]] || return 1
  printf '%s' "$encoded" | openssl base64 -d -A
}
read_input() {
  local value='' label interactive=no auto=no
  case "$2" in
    ONYX_SECRET_FILE) label="Onyx 客户端密钥" ;;
    ADMIN_SUBJECT_FILE) label="初始管理员 sub" ;;
    DATABASE_PASSWORD_FILE) label="PostgreSQL 密码" ;;
    REDIS_PASSWORD_FILE) label="Redis 密码" ;;
  esac
  if [[ -n $1 ]]; then
    [[ -f $1 && -r $1 ]] || fail "无法读取 $2"
    value=$(cat "$1") || fail "无法读取 $2"
  else
    if [[ $2 == ONYX_SECRET_FILE || $2 == ADMIN_SUBJECT_FILE ]] && is_180; then
      auto=yes
    fi
    if [[ ${INFERENCE_WIZARD:-0} == 1 && -t 0 ]]; then
      interactive=yes
    fi
    while true; do
      if [[ $interactive == yes ]]; then
        IFS= read -r -p "${label}（输入可见）：" value || fail "输入中断"
      fi
      if [[ -z $value && $auto == yes ]]; then
        value=$(auto_180 "$2") || value=''
      fi
      if [[ -n ${value//[[:space:]]/} && $value != *$'\n'* && $value != *$'\r'* ]]; then break; fi
      [[ $interactive == yes ]] || fail "缺少 $2，请预置或指定文件"
      echo "未取得有效的${label}，请手填或在另一终端预置后回车重试。Ctrl+C 取消。" >&2
      value=''
    done
  fi
  [[ -n ${value//[[:space:]]/} && $value != *$'\n'* && $value != *$'\r'* ]] || fail "expected one nonempty line in $2"
  printf '%s' "$value"
}
random() {
  local value
  value=$(openssl rand -hex 32) || exit 1
  [[ ${#value} == 64 ]] || exit 1
  printf '%s' "$value"
}
create_secret() {
  kubectl --context "$context" -n "$2" create secret generic "$release-$1-credentials" --from-env-file=/dev/stdin
}
# Read only Pod status columns. Do not stream application logs or Secret values.
watch_progress() {
  local started=$SECONDS now snapshot child='' status_file next=0 delay elapsed
  local scope=(-n "$namespace")
  if [[ $split == yes ]]; then scope=(-A); fi
  local query=(kubectl --context "$context" get pods "${scope[@]}" --request-timeout=4s -l "app in ($apps)" -L app --no-headers)
  if command -v timeout >/dev/null; then query=(timeout -k 1 25 "${query[@]}"); fi
  status_file=$(mktemp) || return 1
  trap 'if [[ -n $child ]]; then kill "$child" 2>/dev/null || true; fi; rm -f "$status_file"; exit 0' TERM
  while true; do
    now=$((SECONDS-started))
    printf '[Helm %02d:%02d] 正在检查 Pod 就绪状态…\n' "$((now/60))" "$((now%60))" >&2
    "${query[@]}" >"$status_file" 2>/dev/null &
    child=$!
    if wait "$child"; then
      child=''
      snapshot=$(TARGETS="$targets" awk -v base="$namespace" -v split_ns="$split" '
        BEGIN { n=split(ENVIRON["TARGETS"], items, "\n")
          for(i=1;i<=n;i++){split(items[i], f, " "); ns[f[1]]=f[2]; names[i]=f[1]} }
        NF {
          app=$NF; offset=(split_ns=="yes"); space=(offset?$1:base)
          state=$(3+offset); restarts=$(4+offset)
          if(!(app in ns) || space!=ns[app] || state=="Terminating") next
          split($(2+offset),r,"/")
          if(state=="Running" && r[1]==r[2] && r[2]>0) state="就绪"
          else if(state=="Running") state=(app=="radix" ? "等待后置迁移或健康检查" : "等待就绪检查")
          else if(state=="Init:0/1" && app=="radix") state="等待 PostgreSQL 或执行前置迁移"
          else if(state=="Init:0/1" && app~/^onyx/) state="等待 Radix"
          else if(state=="ContainerCreating") state="创建容器（挂载卷或拉取镜像）"
          else if(state=="Pending") state="等待调度或存储"
          if(restarts+0>0) state=state "，重启 " restarts " 次"
          status[app]=state
        }
        END {for(i=1;i<=n;i++){
          a=names[i]; s=status[a]
          if(s~/^就绪/) ready++
          else pending=pending "\n  " a "  " (s?s:"等待创建 Pod")
        }
        printf "当前就绪 %d/%d%s",ready,n,pending}' "$status_file")
    else
      child=''
      snapshot="Pod 查询超时或失败，Helm 仍在执行"
    fi
    elapsed=$((SECONDS-started))
    printf '  查询耗时 %d 秒，%s\n' "$((elapsed-now))" "$snapshot" >&2
    # Anchor polling to Helm start, not to the previous response.
    next=$((next+30))
    while ((next < elapsed)); do next=$((next+30)); done
    delay=$((next-elapsed))
    if ((delay > 0)); then
      sleep "$delay" >/dev/null 2>&1 &
      child=$!
      wait "$child"
      child=''
    fi
  done
}
deploy() (
  local monitor rc=0 started=$SECONDS
  echo "[Helm] 正在提交资源并等待就绪，超时设置 ${TIMEOUT:-15m}，每 30 秒检查一次。" >&2
  watch_progress </dev/null &
  monitor=$!
  stop_progress() {
    kill "$monitor" 2>/dev/null || true
    wait "$monitor" 2>/dev/null || true
  }
  trap stop_progress EXIT
  helm upgrade --install "$release" "$chart" "$@" --reset-values --atomic --wait --timeout "${TIMEOUT:-15m}" "${args[@]}" || rc=$?
  stop_progress
  trap - EXIT
  if ((rc)); then
    echo "[Helm] 发布失败（退出码 ${rc}），已启用自动回滚，请核对上方 Helm 错误和实际资源状态。" >&2
  else
    echo "[Helm] $namespace/$release 发布成功，耗时 $((SECONDS-started)) 秒。" >&2
  fi
  exit "$rc"
)
# Keep a standalone Infer release separate from an existing full stack.
if ! grep -Fqx "  name: $release-onyx" <<<"$manifests"; then
  [[ $release != inference ]] || fail "use a dedicated RELEASE for inferOnly"
  if exists pvc "$release-postgres" || exists configmap "$release-onyx"; then
    fail "refusing to replace a full installation with an Infer-only release"
  fi
  deploy --create-namespace
  exit 0
fi
# Never replace a credential on upgrade or generate a new password for retained data.
# Do not send an existing client secret to a different token endpoint.
onyx_ns=$(component_ns onyx)
radix_ns=$(component_ns radix)
postgres_ns=$(component_ns postgres)
redis_ns=$(component_ns redis)
previous=$(kubectl --context "$context" -n "$onyx_ns" get configmap "$release-onyx" --ignore-not-found -o 'jsonpath={.data.LM_SERVICE_TOKEN_ENDPOINT}')
if [[ -n ${prior:-} && -z $previous ]]; then fail "原发布缺少 Onyx 配置，禁止切换命名空间或重建"; fi
if [[ $split == no && $shared == no ]] && { exists_in "$namespace-onyx" configmap "$release-onyx" || exists_in "$namespace-radix" pvc "$release-uploads"; }; then
  fail "禁止将已有分命名空间安装切换为单命名空间"
fi
if [[ -n $previous ]] && ! grep -Fqx "  LM_SERVICE_TOKEN_ENDPOINT: \"$previous\"" <<<"$manifests"; then
  fail "token endpoint changed; use a new release with credentials for the new issuer"
fi
local_pg=no
local_redis=no
if grep -Fqx "postgres $postgres_ns" <<<"$targets"; then local_pg=yes; fi
if grep -Fqx "redis $redis_ns" <<<"$targets"; then local_redis=yes; fi
# Each entry identifies a Secret and its consumer namespace.
credentials=("onyx:$onyx_ns" "radix:$radix_ns" "redis:$radix_ns")
if [[ $split == yes ]]; then
  credentials+=("redis:$onyx_ns")
  if [[ $local_pg == yes ]]; then credentials+=("postgres:$postgres_ns"); fi
  if [[ $local_redis == yes ]]; then credentials+=("redis:$redis_ns"); fi
fi
resume=no
if [[ -z $previous && ${RESUME_RETAINED:-false} == true ]]; then
  is_180 && [[ $local_pg == yes && $local_redis == yes ]] || fail "保留卷恢复仅支持原 180 认证和本地数据库、Redis"
  for storage in postgres redis uploads; do
    ns=$(component_ns "$storage")
    if [[ $storage == uploads ]]; then ns=$radix_ns; fi
    owner=$(kubectl --context "$context" -n "$ns" get pvc "$release-$storage" -o 'go-template={{index .metadata.annotations "meta.helm.sh/release-name"}}/{{index .metadata.annotations "meta.helm.sh/release-namespace"}}/{{index .metadata.labels "app.kubernetes.io/managed-by"}}/{{.status.phase}}')
    [[ $owner == "$release/$namespace/Helm/Bound" ]] || fail "保留卷 $storage 不属于当前发布或未绑定"
  done
  for entry in "${credentials[@]}"; do
    component=${entry%:*}
    exists_in "${entry#*:}" secret "$release-$component-credentials" || fail "恢复缺少 $component 凭据"
  done
  resume=yes
fi
for storage in postgres redis; do
  if exists_in "$(component_ns "$storage")" pvc "$release-$storage"; then
    [[ -n $previous || $resume == yes ]] || fail "发现保留卷，请先恢复原配置和凭据"
    grep -Fqx "  name: $release-$storage" <<<"$manifests" || fail "禁止直接切换已部署的本地存储"
  elif [[ -n $previous ]] && grep -Fqx "  name: $release-$storage" <<<"$manifests"; then
    fail "已有部署缺少 $storage 卷，禁止自动创建空库"
  fi
done
need=()
for entry in "${credentials[@]}"; do
  component=${entry%:*}
  if ! exists_in "${entry#*:}" secret "$release-$component-credentials"; then
    if exists_in "$radix_ns" pvc "$release-uploads" || [[ -n $previous ]]; then
      fail "restore missing $component credentials for the existing installation"
    fi
    need+=("$entry")
  fi
done
if [[ $split == yes && -n ${need[*]:-} ]]; then
  # Do not mix existing database or Redis passwords with newly generated copies.
  for group in "radix postgres" "redis"; do
    total=0
    missing=0
    for entry in "${credentials[@]}"; do
      if [[ " $group " == *" ${entry%:*} "* ]]; then total=$((total+1)); fi
    done
    for entry in "${need[@]}"; do
      if [[ " $group " == *" ${entry%:*} "* ]]; then missing=$((missing+1)); fi
    done
    [[ $missing == 0 || $missing == "$total" ]] || fail "跨命名空间凭据不完整，请恢复 $group 原凭据"
  done
fi
if [[ -n ${need[*]:-} ]]; then
  for entry in "${need[@]}"; do
    case "${entry%:*}" in
      onyx) client_secret=$(read_input "${ONYX_SECRET_FILE:-}" ONYX_SECRET_FILE) ;;
      radix) subject=$(read_input "${ADMIN_SUBJECT_FILE:-}" ADMIN_SUBJECT_FILE)
             if [[ $local_pg == yes ]]; then db_password=$(random)
             else db_password=$(read_input "${DATABASE_PASSWORD_FILE:-}" DATABASE_PASSWORD_FILE); fi ;;
      redis) [[ $entry == "redis:$radix_ns" ]] || continue
             if [[ $local_redis == yes ]]; then redis_password=$(random)
             else redis_password=$(read_input "${REDIS_PASSWORD_FILE:-}" REDIS_PASSWORD_FILE); fi ;;
    esac
  done
fi
for ns in $(printf '%s\n' "$namespace" "$targets" | awk '!seen[$NF]++ {print $NF}'); do
  exists namespace "$ns" || kubectl --context "$context" create namespace "$ns"
done
if [[ -n ${need[*]:-} ]]; then
  command -v openssl >/dev/null || fail "openssl required to generate credentials"
  for entry in "${need[@]}"; do
    component=${entry%:*}
    ns=${entry#*:}
    case "$component" in
      onyx) printf 'KEYCLOAK_CLIENT_SECRET=%s\n' "$client_secret" | create_secret onyx "$ns" ;;
      radix)
        radix_env=$(
          printf 'LM_BOOTSTRAP_ADMIN_SUBJECT=%s\n' "$subject"
          for i in 1 2 3 4; do keys[$i]=$(random) || exit 1; done
          printf 'APP_KEYS=%s,%s,%s,%s\n' "${keys[@]}"
          printf 'DATABASE_PASSWORD=%s\n' "$db_password"
          for key in API_TOKEN_SALT ADMIN_JWT_SECRET JWT_SECRET TRANSFER_TOKEN_SALT ENCRYPTION_KEY; do
            value=$(random) || exit 1
            printf '%s=%s\n' "$key" "$value"
          done
        )
        create_secret radix "$ns" <<<"$radix_env" ;;
      redis) printf 'REDIS_PASSWORD=%s\n' "$redis_password" | create_secret redis "$ns" ;;
      postgres) printf 'DATABASE_PASSWORD=%s\n' "$db_password" | create_secret postgres "$ns" ;;
    esac
  done
fi
deploy
