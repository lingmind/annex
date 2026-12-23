#!/usr/bin/env bash
# Source entry point. package.sh appends the chart and installer for single-file distribution.
set -euo pipefail
umask 077
fail() { echo "[inference] $*" >&2; exit 1; }
case ${1:-} in
  -h|--help|help)
    cat <<'HELP'
bash install-inference.sh [user@host] [intranet|online|offline|render|images|check] [-f site.yaml]
Default intranet: Matrix MinIO for Helm and Harbor for application images.
offline: use adjacent Helm archive or installed Helm and preloaded images.
Auto-detect KUBECONFIG, local K3s, 180 or ~/.kube/config, in that order.
SSH mode runs on the remote management host with its own credentials and kubeconfig.
Remote mode also detects the target cluster. Use SSH config for keys and port.
Enter selects 180 authentication, the 180 Apex gateway and local PostgreSQL + Redis.
No target environment is selected by default. Enter a Platform environment ID for automatic model deployment.
Override on install or upgrade: --set-string apex.apiUrl=https://apex.example.org --set-string apex.environmentId=<24-hex-id>
Disable Apex for manual imports: --set apex.enabled=false
Automation: -f site.yaml with ONYX_SECRET_FILE and ADMIN_SUBJECT_FILE.
For external services also provide DATABASE_PASSWORD_FILE or REDIS_PASSWORD_FILE.
HELP
    exit ;;
esac
here=$(cd "$(dirname "$0")" && pwd)
tmp=$(mktemp -d)
remote=''
target=${TARGET_HOST:-}
cleanup() {
  if [[ -n $remote ]]; then ssh "$target" "rm -rf -- '$remote'" </dev/null || true; fi
  rm -rf -- "$tmp"
}
trap cleanup EXIT
case ${1:-} in
  ''|install|intranet|online|offline|render|images|check|-*) ;;
  *) target=$1; shift ;;
esac
if [[ -n $target ]]; then
  [[ $target =~ ^[a-zA-Z0-9_][a-zA-Z0-9_.@-]*$ ]] || fail "Invalid SSH target"
  options=''
  for opt in "$@"; do
    case "$opt" in
      --k3s|install|intranet|online|offline|render|images|check) options+=" $opt" ;;
      *) fail "SSH accepts only --k3s and mode. Run locally on the management host for other flags." ;;
    esac
  done
  path=$(ssh "$target" 'mktemp -d /tmp/inference.XXXXXXXXXX' </dev/null)
  [[ $path =~ ^/tmp/inference\.[a-zA-Z0-9]{10}$ ]] || fail "Invalid remote temporary path"
  remote=$path
  scp "$0" "$target:$remote/install-inference.sh"
  if ! grep -q '^# INFERENCE_PAYLOAD$' "$0"; then
    src="$here/../deployments/inference"
    scp -r "$src/chart" "$src/install.sh" "$src/values-180.yaml" "$target:$remote/"
  fi
  terminal=-T
  if [[ -t 0 ]]; then terminal=-t; fi
  ssh "$terminal" "$target" "unset TARGET_HOST; bash '$remote/install-inference.sh'$options"
  exit
fi
if [[ ${1:-} == --k3s ]]; then
  export KUBECONFIG=${K3S_CONFIG:-/etc/rancher/k3s/k3s.yaml}
  export EXPECTED_SERVER=${K3S_SERVER:-https://127.0.0.1:6443}
  shift
fi
mode=intranet
case ${1:-} in
  install|intranet|online|offline|render|images|check) mode=$1; shift ;;
esac
source_mode=$mode
case $mode in
  intranet|online|install) mode=install ;;
esac
if [[ $source_mode != online ]]; then
  [[ -z ${CHART_URL:-} ]] || fail "内网和离线模式禁止远程 CHART_URL"
fi
if ! command -v helm >/dev/null && [[ -x $here/tools/helm ]]; then
  export PATH="$PATH:$here/tools"
fi
# Resolve once. Never fall through to a different cluster after a failed local check.
select_cluster() {
  local local_cfg=${K3S_CONFIG:-/etc/rancher/k3s/k3s.yaml}
  local shared_cfg="$HOME/lingmind/kube/config-lm"
  if [[ -z ${KUBECONFIG:-} ]]; then
    if [[ -e $local_cfg || -n ${K3S_CONFIG:-} || -d /etc/rancher/k3s ]]; then
      KUBECONFIG=$local_cfg
    elif [[ -e $shared_cfg ]]; then
      KUBECONFIG=$shared_cfg
    elif [[ -e $HOME/.kube/config ]]; then
      KUBECONFIG="$HOME/.kube/config"
    else
      fail "未找到集群配置。请先准备 Kubernetes 或 K3s，或指定 KUBECONFIG。"
    fi
  fi
  if [[ $KUBECONFIG == /etc/rancher/k3s/k3s.yaml && ! -r $KUBECONFIG && -t 0 && $EUID != 0 ]]; then
    echo "[inference] 本机 K3s 配置需要 sudo 读取，临时副本仅当前用户可读，退出时清理。" >&2
    sudo -- cat /etc/rancher/k3s/k3s.yaml > "$tmp/k3s.yaml" || fail "无法读取本机 K3s 配置"
    local_cfg="$tmp/k3s.yaml"
    KUBECONFIG=$local_cfg
  fi
  export KUBECONFIG
  [[ -f $KUBECONFIG && -r $KUBECONFIG ]] || fail "无法读取 ${KUBECONFIG}。请用有权限的账号运行，不会切换到其他集群。"
  if [[ $KUBECONFIG == "$local_cfg" ]]; then
    export EXPECTED_SERVER=${EXPECTED_SERVER:-${K3S_SERVER:-https://127.0.0.1:6443}}
    if ! command -v kubectl >/dev/null && command -v k3s >/dev/null; then
      printf '%s\n' '#!/bin/sh' 'exec k3s kubectl "$@"' > "$tmp/kubectl"
      chmod +x "$tmp/kubectl"
      export PATH="$tmp:$PATH"
    fi
  elif [[ $KUBECONFIG == "$shared_cfg" ]]; then
    export EXPECTED_SERVER=${EXPECTED_SERVER:-https://192.168.5.180:6443}
  elif [[ -z ${EXPECTED_SERVER:-} ]]; then
    command -v kubectl >/dev/null || fail "缺少 kubectl"
    local api
    api=$(kubectl config view --minify -o 'jsonpath={.clusters[0].cluster.server}')
    [[ $api == https://* ]] || fail "无法确认当前 Kubernetes API"
    if [[ $mode != check && $api != https://192.168.5.180:6443 ]] && [[ ! -t 0 || ${AUTO_APPROVE:-false} == true ]]; then
      fail "无人值守安装到其他集群时必须指定 EXPECTED_SERVER"
    fi
    export EXPECTED_SERVER=$api
  fi
  echo "[inference] kubeconfig: $KUBECONFIG" >&2
}

# Use a verified temporary Helm client on fresh Linux nodes. No system installation.
ensure_helm() {
  if command -v helm >/dev/null; then return; fi
  local arch digest actual
  case "$(uname -s)-$(uname -m)" in
    Linux-x86_64) arch=amd64; digest=3f43c0aa57243852dd542493a0f54f1396c0bc8ec7296bbb2c01e802010819ce ;;
    Linux-aarch64|Linux-arm64) arch=arm64; digest=5b8e00b6709caab466cbbb0bc29ee09059b8dc9417991dd04b497530e49b1737 ;;
    *) fail "请先安装 Helm 3" ;;
  esac
  local file="helm-v3.18.6-linux-$arch.tar.gz"
  case "$source_mode" in
    offline)
      [[ -f $here/$file ]] || fail "请预装 Helm 3 或准备 $file"
      cp "$here/$file" "$tmp/helm.tgz" ;;
    online)
      curl -q -fsSL --proto '=https' --connect-timeout 10 --max-time 180 "https://get.helm.sh/$file" -o "$tmp/helm.tgz" ;;
    *)
      [[ $arch == amd64 ]] || fail "内网包适用 Linux amd64"
      curl -q -fsS --proto '=https' --connect-timeout 10 --max-time 180 "https://minio.lingmind.cn:8443/matrix/inference/1.0.0-intranet-20261222/$file" -o "$tmp/helm.tgz" ;;
  esac
  actual=$(openssl dgst -sha256 "$tmp/helm.tgz")
  [[ ${actual##* } == "$digest" ]] || fail "Helm 校验失败"
  tar -xzf "$tmp/helm.tgz" -C "$tmp" "linux-$arch/helm"
  export PATH="$tmp/linux-$arch:$PATH"
}
case $mode in install|check|offline)
  echo "[inference] 安装脚本 1.0.13" >&2
  select_cluster ;;
esac
ensure_helm
if grep -q '^# INFERENCE_PAYLOAD$' "$0"; then
  awk '/^# INFERENCE_PAYLOAD$/{found=1;next} found' "$0" | openssl base64 -d > "$tmp/content.tar.gz"
  actual=$(openssl dgst -sha256 "$tmp/content.tar.gz")
  [[ ${actual##* } == 'PAYLOAD_DIGEST' ]] || fail "Installer payload damaged"
  tar -xzf "$tmp/content.tar.gz" -C "$tmp"
  src=$tmp
elif [[ -f $here/install.sh ]]; then
  src=$here
else
  src=$here/../deployments/inference
fi
[[ -f $src/install.sh ]] || fail "Missing installer. Use the single-file release."
export INFERENCE_WIZARD=1
bash "$src/install.sh" "$mode" "$@"
exit 0
