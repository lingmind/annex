#!/usr/bin/env bash
set -euo pipefail
src=$(cd "$(dirname "$0")/../.." && pwd)/scripts/install-k3s.sh
bash -n "$src"
bash "$src" --help | grep -q 'check-offline'
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cp "$src" "$tmp/install-k3s.sh"
# Exercise only non-installing modes, including on non-Linux development hosts.
cat > "$tmp/uname" <<'MOCK'
#!/usr/bin/env bash
case "$1" in
  -s) echo Linux ;;
  -m) echo x86_64 ;;
  *) exit 1 ;;
esac
MOCK
cat > "$tmp/curl" <<'MOCK'
#!/usr/bin/env bash
echo called >> "$TEST_REQUESTS"
exit 7
MOCK
chmod +x "$tmp/uname" "$tmp/curl"
export LC_ALL=C PATH="$tmp:$PATH" TEST_REQUESTS="$tmp/requests"
reject() {
  if bash "$tmp/install-k3s.sh" "$1" > "$tmp/log" 2>&1; then
    echo "unexpected success for $1" >&2
    exit 1
  fi
  grep -Fq "$2" "$tmp/log" || { cat "$tmp/log" >&2; exit 1; }
}
reject unknown 'Unknown mode'
reject check-offline 'k3s-upstream.sh'
echo corrupt > "$tmp/k3s-upstream.sh"
reject check-offline 'FAILED'
[[ ! -e "$TEST_REQUESTS" ]]
if [[ $# -gt 0 ]]; then
  for file in k3s-upstream.sh k3s k3s-airgap-images-amd64.tar.zst; do
    cp "$1/$file" "$tmp/$file"
  done
  bash "$tmp/install-k3s.sh" check-offline
  [[ ! -e "$TEST_REQUESTS" ]]
fi
echo "K3s installer checks passed"
