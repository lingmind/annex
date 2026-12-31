#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export INFERENCE_180_DIR=/nonexistent-inference-test
unset CHART ONYX_SECRET_FILE ADMIN_SUBJECT_FILE NAMESPACE RELEASE
helm lint chart
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
./install.sh render > "$tmp/default"
[[ $(grep -Fxc '  APEX_API_URL: "https://apex.lingmind.cn"' "$tmp/default") == 1 ]]
if grep -q 'APEX_ENVIRONMENT_ID:' "$tmp/default"; then exit 1; fi
[[ $(grep -Fxc '                name: inference-onyx' "$tmp/default") == 2 ]]
./install.sh render --set-string apex.apiUrl=https://gateway.example.org:8443/ \
  --set-string apex.environmentId=0123456789abcdef01234567 > "$tmp/apex"
grep -Fqx '  APEX_API_URL: "https://gateway.example.org:8443"' "$tmp/apex"
grep -Fqx '  APEX_ENVIRONMENT_ID: "0123456789abcdef01234567"' "$tmp/apex"
./install.sh render --set apex.enabled=false > "$tmp/manual"
./install.sh render -f infer-cpu.yaml > "$tmp/infer"
if grep -q 'APEX_' "$tmp/manual" "$tmp/infer"; then exit 1; fi
check_infer_resources() {
  awk -v cpu="$2" -v mem="$3" -v limitCPU="$4" -v limitMem="$5" -v forward="$6" -v intra="$7" '
    /name: CORTEX_INFER_FORWARD_THREADS$/ { getline; f=$2; infer=1 }
    /name: CORTEX_INFER_CPU_INTRA_THREADS$/ { getline; t=$2 }
    infer && $1=="requests:" { limits=0 }
    infer && $1=="limits:" { limits=1 }
    infer && $1=="cpu:" { c[limits]=$2 }
    infer && $1=="memory:" { m[limits]=$2; if(limits) infer=0 }
    END {
      exit !(f==forward && t==intra && c[0]==cpu && m[0]==mem && c[1]==limitCPU && m[1]==limitMem)
    }' < <(tr -d '"' < "$1")
}
check_infer_resources "$tmp/default" 1 1Gi 4 4Gi 4 4
check_infer_resources "$tmp/infer" 1 1Gi 4 4Gi 4 4
./install.sh render --set cortex.requests.cpu=500m --set cortex.requests.memory=512Mi \
  --set cortex.cpu=2 --set cortex.memory=2Gi --set cortex.threads=2 --set cortex.cpuIntraThreads=1 > "$tmp/tuned"
check_infer_resources "$tmp/tuned" 500m 512Mi 2 2Gi 2 1
./install.sh render -f gpu.yaml > "$tmp/gpu-profile"
check_infer_resources "$tmp/gpu-profile" 6 8Gi 6 8Gi 4 ""
[[ $(grep -c 'hostPort: 80$' "$tmp/default") == 1 ]]
./install.sh render --set flux.hostPort=0 > "$tmp/internal"
if grep -q 'hostPort:' "$tmp/internal"; then exit 1; fi
./install.sh render --set flux.hostPort=8080 > "$tmp/custom-port"
grep -q 'hostPort: 8080$' "$tmp/custom-port"
grep -q 'scripts/run-database-migrations.sh' "$tmp/default"
grep -q 'scripts/run-post-schema-migrations.sh' "$tmp/default"
grep -q 'radix-schema-ready' "$tmp/default"
grep -q 'http://radix.lingmind-radix/_health' "$tmp/default"
for app in flux radix onyx onyx-worker cortex-infer postgres redis; do
  expected=2
  if [[ $app == onyx-worker ]]; then expected=1; fi
  [[ $(grep -Fxc "  name: $app" "$tmp/default") == "$expected" ]]
done
[[ $(grep -c 'name: wait-for-radix' "$tmp/default") == 2 ]]
./install.sh render -f external.example.yaml > "$tmp/external"
./install.sh render --set authentication.services.issuer=https://id.example.org/realms/demo \
  --set authentication.login.endpoint=https://login.example.org > "$tmp/custom"
grep -q 'LM_AUTH_UPSTREAM: "https://phoenix.lingmind.cn"' "$tmp/default"
grep -q 'CORTEX_INFER_API_URL: "http://cortex-infer.lingmind-cortex-infer"' "$tmp/default"
grep -q 'LM_HOST_ORIGIN: "https://portal.example.org"' "$tmp/external"
[[ $(grep -c 'LM_USER_JWKS_URI: "https://identity.example.org/keys"' "$tmp/external") == 2 ]]
if grep -q LM_AUTH_UPSTREAM "$tmp/external"; then exit 1; fi
if grep -qE '(keycloak|phoenix).lingmind.cn' "$tmp/custom"; then exit 1; fi
[[ $(./install.sh images --set registry=mirror.local | grep -c '^mirror.local/') == 6 ]]
reject() { if "$@" > /dev/null 2>&1; then echo "Unexpected success: $*" >&2; exit 1; fi; }
reject ./install.sh render --set-string apex.environmentId=wrong
reject ./install.sh render --set-string apex.apiUrl=http://example.org
reject ./install.sh render --set-string apex.apiUrl=https://gateway.example.org:65536
reject ./install.sh render --set-string apex.apiUrl=https://user@example.org
reject ./install.sh render --set-string apex.apiUrl=https://example.org/extra
reject ./install.sh render --set authentication.services.issuer=http://unsafe.example
reject ./install.sh render --set authentication.services.scope=
reject ./install.sh render -f external.example.yaml --set authentication.trustedProvisioning=true

# Use real Helm rendering but never invoke a cluster client during tests.
export TEST_DIR=$tmp HELM_BIN=$(command -v helm)
cat > "$tmp/kubectl" <<'MOCK'
#!/usr/bin/env bash
set -eu
if [[ $1 == config ]]; then
  if [[ $2 == view ]]; then echo https://192.168.5.180:6443; else echo test-context; fi
  exit
fi
if [[ $1 == --context ]]; then shift 2; fi
if [[ $1 == -n ]]; then ns=$2; shift 2; fi
case "$1 $2" in
  "get configmap") if [[ $ns == lingmind ]]; then echo "${OLD_ENDPOINT:-}"; fi ;;
  "get namespace") echo ns ;;
  "get pvc") if [[ -e $TEST_DIR/$3 ]]; then
    if [[ $* == *go-template* ]]; then echo "${OWNER:-inference/lingmind/Helm/Bound}"; else echo "$3"; fi
  fi ;;
  "get secret") if [[ -e $TEST_DIR/$3 ]]; then echo "$3"; fi ;;
  "create secret") [[ ! -e $TEST_DIR/$ns.$4 ]]; cat > "$TEST_DIR/$ns.$4" ;;
  *) exit 2 ;;
esac
MOCK
cat > "$tmp/helm" <<'MOCK'
#!/usr/bin/env bash
if [[ $1 == upgrade ]]; then echo "$*" > "$TEST_DIR/upgrade"; exit; fi
exec "$HELM_BIN" "$@"
MOCK
chmod +x "$tmp/helm" "$tmp/kubectl"
export PATH="$tmp:$PATH"
reject ./install.sh install
reject ./install.sh render --set cortex.device=unknown
RELEASE=cortex-infer ./install.sh render -f infer-cpu.yaml > "$tmp/cpu"
[[ $(grep -c '^kind:' "$tmp/cpu") == 2 ]]
grep -Fq 'command: ["/usr/local/bin/cortex-infer"]' "$tmp/cpu"
grep -q 'path: /v1/capabilities' "$tmp/cpu"
if grep -Eq 'runtimeClassName|nvidia.com/gpu|credentials|PersistentVolumeClaim' "$tmp/cpu"; then exit 1; fi
./install.sh render --set cortex.device=nvidia > "$tmp/gpu"
grep -q 'runtimeClassName: "nvidia"' "$tmp/gpu"
[[ $(grep -c '^kind: Deployment' "$tmp/default") == 7 ]]
[[ $(grep -c '^kind: Service' "$tmp/default") == 6 ]]
[[ $(grep -c '^kind: PersistentVolumeClaim' "$tmp/default") == 3 ]]
for service in database redis; do
  [[ $(./install.sh images --set "$service.host=external.example" | wc -l) -eq 5 ]]
done
[[ $(./install.sh images -f site.example.yaml | wc -l) -eq 4 ]]
reject env EXPECTED_SERVER=https://wrong ./install.sh install
if grep -q 'command: .*cortex-infer' "$tmp/gpu"; then exit 1; fi
reject ./install.sh install -f infer-cpu.yaml
RELEASE=cortex-infer NAMESPACE=cortex-infer ./install.sh install -f infer-cpu.yaml
grep -q 'upgrade --install cortex-infer' "$tmp/upgrade"
echo fixture > "$tmp/client"
echo test-sub > "$tmp/sub"
DATABASE_PASSWORD_FILE=$tmp/client REDIS_PASSWORD_FILE=$tmp/client ONYX_SECRET_FILE=$tmp/client ADMIN_SUBJECT_FILE=$tmp/sub ./install.sh offline -f site.example.yaml
grep -q 'pullPolicy=Never' "$tmp/upgrade"
for pair in lingmind-onyx.inference-onyx lingmind-radix.inference-radix lingmind-radix.inference-redis; do
  cp "$tmp/$pair-credentials" "$tmp/${pair#*.}-credentials"
done
cmp "$tmp/lingmind-onyx.inference-redis-credentials" "$tmp/lingmind-radix.inference-redis-credentials"
[[ ! -e "$tmp/lingmind-redis.inference-redis-credentials" ]]
grep -q '^KEYCLOAK_CLIENT_SECRET=fixture$' "$tmp/inference-onyx-credentials"
grep -q '^LM_BOOTSTRAP_ADMIN_SUBJECT=test-sub$' "$tmp/inference-radix-credentials"
grep -Eq '^REDIS_PASSWORD=fixture$' "$tmp/inference-redis-credentials"
grep -q '^DATABASE_PASSWORD=fixture$' "$tmp/inference-radix-credentials"
touch "$tmp/inference-postgres"
reject ./install.sh install
rm "$tmp/inference-postgres"
touch "$tmp/inference-postgres" "$tmp/inference-redis"
reject env RESUME_RETAINED=true ./install.sh install
touch "$tmp/inference-uploads"
reject env RESUME_RETAINED=true OWNER=wrong ./install.sh install
reject env RESUME_RETAINED=true ./install.sh install --set authentication.services.issuer=https://new.example
RESUME_RETAINED=true ./install.sh install
export OLD_ENDPOINT=https://keycloak.lingmind.cn/realms/lingmind/protocol/openid-connect/token
./install.sh install
reject ./install.sh install --set authentication.services.issuer=https://new.example
rm "$tmp/inference-redis-credentials"
reject ./install.sh install
grep -q 'splitNamespaces=false' "$tmp/upgrade"
NAMESPACE=custom ./install.sh render > "$tmp/split"
for ns in radix flux redis postgres cortex-infer onyx; do
  grep -Fq "  namespace: \"custom-$ns\"" "$tmp/split"
done
grep -Fq 'DATABASE_HOST: "postgres.custom-postgres"' "$tmp/split"
grep -Fq 'REDIS_URL: "redis://redis.custom-redis:6379/0"' "$tmp/split"
grep -Fq 'LM_ONYX_UPSTREAM: "http://onyx.custom-onyx:8001"' "$tmp/split"
./install.sh render --set splitNamespaces=false > "$tmp/shared"
grep -Fq 'http://radix/_health' "$tmp/shared"
grep -Fq 'DATABASE_HOST: "postgres"' "$tmp/shared"
echo "Inference chart checks passed"
