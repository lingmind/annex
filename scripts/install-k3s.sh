#!/usr/bin/env bash
# Matrix intranet and air-gap bootstrap for a new, single-node inference host.
set -euo pipefail
umask 077
version='v1.37.4+k3s1'
tag='v1.37.4%2Bk3s1'
installer_sha=ed01f89fd977bf20ac1516bbebf8370bf3ddbaa55dac8aba610956a4c78cc00b
binary_sha=ad6b0a993104a25431e33689048daa021c446e0dbe084da22ab3efe4cea65107
fail() { echo "[k3s] $*" >&2; exit 1; }
base='https://minio.lingmind.cn:8443/matrix/inference/1.0.0-intranet-20261222'
images=k3s-airgap-images-amd64.tar.zst
images_sha=9bd1081c012605c23abab108706f6b6e6a21901018c7525ae189893dbfe7dc08
here=$(cd "$(dirname "$0")" && pwd)
mode=${1:-intranet}
case $mode in
  -h|--help|help)
    echo "bash install-k3s.sh [intranet|offline|check|check-offline|online]  Linux amd64, systemd, $version"
    echo "Default: Matrix MinIO only. offline: read artifacts beside this script."
    exit ;;
  install) mode=intranet ;;
  intranet|offline|online|check|check-offline) ;;
  *) fail "Unknown mode, see --help" ;;
esac
[[ $(uname -s)-$(uname -m) == Linux-x86_64 ]] || fail '本套推理镜像仅支持 Linux amd64'
for cmd in sha256sum install sh mktemp; do
  command -v "$cmd" >/dev/null || fail "缺少 $cmd"
done
if [[ $mode != check* ]]; then
  [[ -d /run/systemd/system ]] || fail '需要 systemd'
  if [[ $EUID != 0 ]]; then
    command -v sudo >/dev/null || fail '需要 root 或 sudo'
    exec sudo -- /bin/bash "$0" "$mode"
  fi
fi
ready() {
  local cli=/usr/local/bin/k3s
  systemctl is-active --quiet k3s || fail 'K3s 未启动，请检查 journalctl -u k3s'
  "$cli" kubectl --kubeconfig /etc/rancher/k3s/k3s.yaml wait --for=condition=Ready nodes --all --timeout=180s
  for app in coredns local-path-provisioner; do
    "$cli" kubectl --kubeconfig /etc/rancher/k3s/k3s.yaml -n kube-system rollout status "deployment/$app" --timeout=180s
  done
  "$cli" kubectl --kubeconfig /etc/rancher/k3s/k3s.yaml get storageclass local-path
  echo 'K3s 已就绪。下一步执行 bash install-inference.sh'
}
if [[ $mode != check* ]]; then
if [[ -e /etc/rancher/k3s/k3s.yaml && -x /usr/local/bin/k3s ]]; then
  echo '检测到已有 K3s，仅检查状态。'
  ready
  exit
fi
for existing in /etc/kubernetes/admin.conf /etc/kubernetes/kubelet.conf /etc/rancher/k3s/k3s.yaml /var/lib/rancher/k3s /etc/systemd/system/k3s.service /etc/systemd/system/k3s-agent.service /usr/local/bin/k3s; do
  [[ ! -e $existing ]] || fail "检测到已有集群文件 ${existing}，请核对环境，不会覆盖"
done
fi
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
stage() {
  local file=$1 digest=$2 public=$3
  case "$mode" in
    offline|check-offline)
      [[ -f $here/$file ]] || fail "缺少离线文件 $here/$file"
      cp "$here/$file" "$tmp/$file" ;;
    online)
      curl -q --proto '=https' --proto-redir '=https' -fsSL --retry 2 --connect-timeout 15 --max-time 900 "$public" -o "$tmp/$file" ;;
    *)
      # No redirects or public fallback for intranet installations.
      curl -q --proto '=https' -fsS --retry 2 --connect-timeout 15 --max-time 900 "$base/$file" -o "$tmp/$file" ;;
  esac
  (cd "$tmp" && printf '%s  %s\n' "$digest" "$file" | sha256sum -c -)
}
echo "K3s $version (linux/amd64) — $mode"
stage k3s-upstream.sh "$installer_sha" "https://raw.githubusercontent.com/k3s-io/k3s/$tag/install.sh"
stage k3s "$binary_sha" "https://github.com/k3s-io/k3s/releases/download/$tag/k3s"
stage "$images" "$images_sha" "https://github.com/k3s-io/k3s/releases/download/$tag/$images"
if [[ $mode == check* ]]; then echo '制品校验通过，未安装。'; exit; fi
if command -v getenforce >/dev/null && [[ $(getenforce) == Enforcing ]]; then
  rpm -q k3s-selinux >/dev/null || fail '请先离线安装 k3s-selinux'
fi
install -d -m 0755 /var/lib/rancher/k3s/agent/images
install -m 0600 "$tmp/$images" "/var/lib/rancher/k3s/agent/images/$images"
install -m 0755 "$tmp/k3s" /usr/local/bin/k3s
umask 022
env -i PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin HOME=/root \
  INSTALL_K3S_SKIP_DOWNLOAD=true INSTALL_K3S_SKIP_SELINUX_RPM=true INSTALL_K3S_BIN_DIR=/usr/local/bin \
  sh "$tmp/k3s-upstream.sh" server --disable=traefik --disable=servicelb --write-kubeconfig-mode=600
for i in {1..60}; do
  if /usr/local/bin/k3s kubectl --kubeconfig /etc/rancher/k3s/k3s.yaml -n kube-system get deployment coredns local-path-provisioner >/dev/null 2>&1; then break; fi
  sleep 3
done
ready
