#!/usr/bin/env bash
# Run manually to publish the tested installer at the stable MinIO URL.
set -euo pipefail
umask 077
cd "$(dirname "$0")"
base=https://minio.lingmind.cn:8443/annex/inference
key=${INFERENCE_SIGNING_KEY:-$HOME/.local/share/lingmind/inference-signing/release}
pub='ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIK5tKGFl0G7qPEfILjtOXvec3vizl4RTU75gGlL7McM9'
[[ -r $key ]] || { echo "缺少安装包签名密钥" >&2; exit 1; }
upload_config=${INFERENCE_UPLOAD_CONFIG:?请提供 MinIO 发布用的 curl 配置文件路径}
[[ -f $upload_config && -r $upload_config ]] || { echo "无法读取发布配置" >&2; exit 1; }
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
./package.sh "$stage"
cp "$stage"/lingmind-inference-*/install-inference.sh "$stage/"
cd "$stage"
printf 'release %s\n' "$pub" > signers
ssh-keygen -Y sign -f "$key" -n lingmind-inference install-inference.sh
ssh-keygen -Y verify -f signers -I release -n lingmind-inference -s install-inference.sh.sig < install-inference.sh
shasum -a 256 install-inference.sh > SHA256SUMS
mkdir download
for file in install-inference.sh install-inference.sh.sig SHA256SUMS; do
  curl -qfsS --config "$upload_config" --proto '=https' --max-time 60 -H 'Cache-Control: no-store' -T "$file" "$base/$file"
done
for file in install-inference.sh install-inference.sh.sig SHA256SUMS; do
  curl -qfsS --max-time 60 "$base/$file" -o "download/$file"
  cmp "$file" "download/$file"
done
echo "已发布并回读校验 $base/install-inference.sh"
