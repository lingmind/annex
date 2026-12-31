#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
out=${1:?provide an output directory}
version=$(awk '/^version:/ {print $2}' chart/Chart.yaml)
name=lingmind-inference-$version
dir=$out/$name
mkdir -p "$out"
mkdir "$dir"
./test.sh
helm package chart -d "$dir"
cp README.md *.yaml chart/sources.json chart/values.yaml install.sh "$dir/"
payload=$(mktemp)
trap 'rm -f "$payload"' EXIT
COPYFILE_DISABLE=1 tar --no-xattrs -C "$dir" -czf "$payload" install.sh values-180.yaml "$name.tgz"
digest=$(openssl dgst -sha256 "$payload")
{
  sed "s/PAYLOAD_DIGEST/${digest##* }/" ../../scripts/install-inference.sh
  echo '# INFERENCE_PAYLOAD'
  openssl base64 -in "$payload"
} > "$dir/install-inference.sh"
chmod +x "$dir/install-inference.sh"
./test-entry.sh "$dir/install-inference.sh"
(
  cd "$dir"
  ./install-inference.sh images > images.txt
  [[ $(wc -l < images.txt) -eq 6 ]]
  shasum -a 256 ./* > SHA256SUMS
  shasum -a 256 -c SHA256SUMS
)
COPYFILE_DISABLE=1 tar --no-xattrs -C "$out" -czf "$out/$name.tar.gz" "$name"
(cd "$out" && shasum -a 256 "$name.tar.gz" > "$name.tar.gz.sha256")
