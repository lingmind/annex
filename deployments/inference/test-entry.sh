#!/usr/bin/env bash
set -euo pipefail
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cp "$1" "$tmp/run.sh"
export HELM_BIN=$(command -v helm) TEST_DIR="$tmp" KUBECONFIG="$tmp/config" K3S_CONFIG="$tmp/k3s"
cd "$tmp"
unset TARGET_HOST EXPECTED_SERVER K3S_SERVER CHART CHART_URL RELEASE NAMESPACE
export INFERENCE_180_DIR="$tmp/seed"
mkdir seed
touch config k3s
cat > kubectl <<'MOCK'
#!/usr/bin/env bash
set -eu
if [[ $1 == config ]]; then
  if [[ $2 != view ]]; then echo test
  elif [[ $KUBECONFIG == "$TEST_DIR/k3s" ]]; then echo https://127.0.0.1:6443
  else echo https://192.168.5.180:6443; fi
  exit
fi
if [[ $1 == --request-timeout* ]]; then exit 0; fi
if [[ $1 == --context ]]; then shift 2; fi
if [[ "$1 $2" == "get pods" && $3 == -A ]]; then
  if [[ -n ${SLOW_CHECK:-} ]]; then /bin/sleep 2; fi
  cat <<'PODS'
lingmind-flux flux-000 1/1 Running 0 12s flux
lingmind-onyx onyx-000 0/1 Init:0/1 0 12s onyx
lingmind-radix radix-000 0/1 Init:0/1 0 12s radix
lingmind-redis redis-000 0/1 ImagePullBackOff 0 12s redis
other redis-wrong 1/1 Running 0 12s redis
PODS
  exit
fi
if [[ "$1 $2" == "create namespace" ]]; then
  mkdir "$TEST_DIR/ns-$3"
  exit
fi
ns=$2
shift 2
case "$1 $2" in
  "get namespace") if [[ -d $TEST_DIR/ns-$3 ]]; then echo ns; fi ;;
  "get configmap") if [[ -e $TEST_DIR/upgraded && $ns == "${MOCK_ONYX_NS:-lingmind-onyx}" ]]; then
    echo https://keycloak.lingmind.cn/realms/lingmind/protocol/openid-connect/token
  fi ;;
  "get pvc") if [[ -e $TEST_DIR/upgraded && ( $ns == lingmind-* || ${MOCK_ONYX_NS:-} == lingmind ) ]]; then echo "$3"; fi ;;
  "get secret") if [[ $3 == inference-bootstrap-180 && -e $TEST_DIR/use_seed ]]; then
      case "$*" in
        *KEYCLOAK_CLIENT_SECRET*) printf seeded-client | openssl base64 -A ;;
        *LM_BOOTSTRAP_ADMIN_SUBJECT*) printf seeded-admin | openssl base64 -A ;;
      esac
      exit
    fi
    if [[ -f $TEST_DIR/$ns.$3 ]]; then echo "$3"; fi ;;
  "create secret") cat > "$TEST_DIR/$ns.$4" ;;
  *) exit 2 ;;
esac
MOCK
cat > helm <<'MOCK'
#!/usr/bin/env bash
case "$1" in
  list) if [[ -f $TEST_DIR/upgraded ]]; then echo inference; fi ;;
  get) if [[ -f "$TEST_DIR/previous.json" ]]; then cat "$TEST_DIR/previous.json"; else echo '{}'; fi ;;
  upgrade)
    shift 2
    release=$1; chart=$2; shift 2
    values=()
    for ((i=1; i <= $#; i++)); do
      case ${!i} in
        -f|--values|--set|--set-string) values+=("${!i}"); i=$((i+1)); values+=("${!i}") ;;
      esac
    done
    "$HELM_BIN" template "$release" "$chart" "${values[@]}" > "$TEST_DIR/applied" || exit 2
    echo "upgrade --install $release $chart $*" > "$TEST_DIR/upgraded"; /bin/sleep "${MOCK_HELM_SECONDS:-1}"; exit "${MOCK_RESULT:-0}" ;;
  *) exec "$HELM_BIN" "$@" ;;
esac
MOCK
cat > ssh <<'MOCK'
#!/usr/bin/env bash
if [[ $1 == -t || $1 == -T ]]; then shift; fi
[[ $1 == fixture ]] || exit 1
bash -c "$2"
MOCK
cat > scp <<'MOCK'
#!/usr/bin/env bash
[[ $2 == fixture:* ]] || exit 1
cp "$1" "${2#fixture:}"
MOCK
cat > timeout <<'MOCK'
#!/usr/bin/env bash
if [[ $1 == -k ]]; then shift 3; exec "$@"; fi
echo "$6:$7" >> "$TEST_DIR/probes"
[[ $6 != bad-host ]]
MOCK
cat > sleep <<'MOCK'
#!/usr/bin/env bash
echo "$1" >> "$TEST_DIR/interval"
exec /bin/sleep "$@"
MOCK
chmod +x kubectl helm ssh scp timeout sleep
export PATH="$tmp:$PATH"
./run.sh check
./run.sh --k3s check
env -u KUBECONFIG ./run.sh check 2>&1 | grep '127.0.0.1:6443'
env -u KUBECONFIG ./run.sh fixture check 2>&1 | grep '127.0.0.1:6443'
mkdir -p fake/lingmind/kube fake/.kube
touch fake/lingmind/kube/config-lm fake/.kube/config
if HOME="$tmp/fake" K3S_CONFIG="$tmp/missing" KUBECONFIG= ./run.sh check; then exit 1; fi
HOME="$tmp/fake" env -u KUBECONFIG -u K3S_CONFIG ./run.sh check 2>&1 | grep 'config-lm'
rm fake/lingmind/kube/config-lm
HOME="$tmp/fake" env -u KUBECONFIG -u K3S_CONFIG ./run.sh check 2>&1 | grep '.kube/config'
unset KUBECONFIG
[[ ! -f upgraded && ! -e inference-onyx-credentials ]]
if EXPECTED_SERVER=https://wrong ./run.sh check; then exit 1; fi
if ./run.sh </dev/null; then exit 1; fi
python3 - <<'PTY'
import os,pty,select,time
def run(pairs,success):
    pid,fd=pty.fork()
    if pid==0:
        os.execl('./run.sh','./run.sh')
    log=b''
    pos=0
    deadline=time.monotonic()+15
    try:
        for prompt,answer in pairs:
            while prompt.encode() not in log[pos:]:
                if not select.select([fd],[],[],max(0,deadline-time.monotonic()))[0]: raise TimeoutError(prompt)
                data=os.read(fd,4096)
                if not data: raise EOFError(prompt)
                log+=data
            pos=log.index(prompt.encode(),pos)+len(prompt.encode())
            if answer is not None: os.write(fd,(answer+'\r').encode())
        while select.select([fd],[],[],max(0,deadline-time.monotonic()))[0]:
            try: data=os.read(fd,4096)
            except OSError: break
            if not data: break
            log+=data
        else: raise TimeoutError("installer did not exit")
        assert (os.waitpid(pid,0)[1]==0)==success
        return log.decode(errors="replace")
    except BaseException:
        print(log.decode(errors='replace'))
        raise
    finally: os.close(fd)
run([('认证入口','https://login.example.org'),('OIDC issuer','https://id.example.org/realm'),
     ('Apex 地址','https://gateway.example.org'),('Apex 环境 ID','abcdef0123456789abcdef01'),
     ('PostgreSQL地址','bad-host'),('无法连接 bad-host:5432',None),('PostgreSQL地址','db.local:15432'),
     ('数据库名','custom'),('数据库用户','app'),('Redis地址','queue.local:16379'),
     ('LM_AUTH_UPSTREAM: "https://login.example.org"',None),('DATABASE_HOST: "db.local"',None),
     ('DATABASE_PORT: "15432"',None),('REDIS_HOST: "queue.local"',None),('REDIS_PORT: "16379"',None),
     ('APEX_API_URL: "https://gateway.example.org"',None),('APEX_ENVIRONMENT_ID: "abcdef0123456789abcdef01"',None),('[Y/n]','n')],False)
assert not os.path.exists('upgraded')
from pathlib import Path
start=[('认证入口',''),('Apex 地址',''),('Apex 环境 ID',''),('PostgreSQL地址',''),('Redis地址',''),
       ('LM_AUTH_UPSTREAM: "https://phoenix.lingmind.cn"',None),('DATABASE_HOST: "postgres.lingmind-postgres"',None),
       ('REDIS_HOST: "redis.lingmind-redis"',None),('[Y/n]','')]
log=run(start+[('Onyx 客户端密钥（',''),('未取得有效的Onyx',None),
               ('Onyx 客户端密钥（','visible-client'),('初始管理员','test-sub')],True)
assert 'APEX_API_URL: "https://apex.lingmind.cn"' in log
assert 'APEX_ENVIRONMENT_ID:' not in log
assert 'postgres.lingmind-postgres:5432' in log and 'redis.lingmind-redis:6379' in log
assert 'Onyx 客户端密钥（输入可见）：' in log and '初始管理员 sub（输入可见）：' in log
assert '每 30 秒检查一次' in log and '[Helm 00:00] 正在检查' in log
assert '查询耗时' in log, log
assert 'visible-client' in log and 'test-sub' in log, log
assert all(x in log for x in ['当前就绪 1/7','等待 Radix','前置迁移','ImagePullBackOff']),log
assert Path('lingmind-onyx.inference-onyx-credentials').read_text()=='KEYCLOAK_CLIENT_SECRET=visible-client\n'
db=Path('lingmind-postgres.inference-postgres-credentials').read_text()
assert db.startswith('DATABASE_PASSWORD=') and len(db.splitlines())==1
assert db in Path('lingmind-radix.inference-radix-credentials').read_text()
assert len(set(p.read_text() for p in Path('.').glob('*.inference-redis-credentials')))==1
assert {f.name for f in Path('.').glob('ns-*')}=={'ns-lingmind'+suffix for suffix in ['', '-onyx','-radix','-flux','-cortex-infer','-postgres','-redis']}
assert len(list(Path('.').glob('*.inference-redis-credentials')))==3
def clear_fixture():
    Path('upgraded').unlink()
    for f in Path('.').glob('*.inference-*-credentials'):
        f.unlink()
clear_fixture()
log=run([('认证入口',''),('Apex 地址',''),('Apex 环境 ID',''),('PostgreSQL地址','db.local'),('数据库名',''),('数据库用户',''),
         ('Redis地址','cache.local:16379'),('[Y/n]',''),('Onyx 客户端密钥（','manual-client'),
         ('初始管理员','manual-admin'),('PostgreSQL 密码（','manual-db-pass'),('Redis 密码（','manual-cache-pass')],True)
assert all(x in log for x in ['db.local:5432','cache.local:16379','manual-client','manual-admin','manual-db-pass','manual-cache-pass'])
assert '输入隐藏' not in log and '显示明文？' not in log
def automatic():
    log=run(start+[('Onyx 客户端密钥（',''),('初始管理员','')],True)
    assert 'seeded-client' not in log and 'seeded-admin' not in log
    assert 'KEYCLOAK_CLIENT_SECRET=seeded-client' in Path('lingmind-onyx.inference-onyx-credentials').read_text()
    assert 'LM_BOOTSTRAP_ADMIN_SUBJECT=seeded-admin' in Path('lingmind-radix.inference-radix-credentials').read_text()
clear_fixture()
Path('seed/onyx-client').write_text('seeded-client')
Path('seed/admin-sub').write_text('seeded-admin')
automatic()
clear_fixture()
Path('seed/onyx-client').unlink()
Path('seed/admin-sub').unlink()
Path('use_seed').touch()
automatic()
PTY
grep -Eq '^DATABASE_PASSWORD=[0-9a-f]{64}$' lingmind-radix.inference-radix-credentials
grep -Eq '^REDIS_PASSWORD=[0-9a-f]{64}$' lingmind-redis.inference-redis-credentials
grep -q 'upgrade --install inference' upgraded
grep -q -- '-n lingmind' upgraded
# A slow query must reduce the sleep before the next poll.
: > interval
SLOW_CHECK=1 MOCK_HELM_SECONDS=5 ./run.sh </dev/null 2>slow.log
elapsed=$(awk '/查询耗时/ {print $2; exit}' slow.log)
[[ -n $elapsed && -s interval ]]
((elapsed >= 2 && elapsed + $(cat interval) == 30))
grep -q -- '--atomic' upgraded
if grep -q 'APEX_ENVIRONMENT_ID:' applied; then exit 1; fi
echo '{"apex":{"apiUrl":"https://custom.example.org","environmentId":"abcdef0123456789abcdef01"}}' > previous.json
MOCK_HELM_SECONDS=0 ./run.sh </dev/null
grep -Fqx '  APEX_API_URL: "https://custom.example.org"' applied
grep -Fqx '  APEX_ENVIRONMENT_ID: "abcdef0123456789abcdef01"' applied
MOCK_HELM_SECONDS=0 ./run.sh --set-string apex.environmentId=111111111111111111111111 </dev/null
grep -Fqx '  APEX_ENVIRONMENT_ID: "111111111111111111111111"' applied
MOCK_HELM_SECONDS=0 ./run.sh --set-string apex.environmentId= </dev/null
if grep -q 'APEX_ENVIRONMENT_ID:' applied; then exit 1; fi
grep -Fqx '  APEX_API_URL: "https://custom.example.org"' applied
rm previous.json
./run.sh offline </dev/null
grep -q 'pullPolicy=Never' upgraded
if CHART_URL=https://invalid.example/chart.tgz ./run.sh offline </dev/null; then exit 1; fi
./run.sh intranet </dev/null
rc=0
MOCK_RESULT=17 ./run.sh </dev/null 2>error.log || rc=$?
[[ $rc == 17 ]] || { echo "unexpected rc=$rc"; cat error.log; exit 1; }
grep -q '发布失败' error.log
mv lingmind-onyx.inference-redis-credentials missing
if ./run.sh </dev/null; then exit 1; fi
mv missing lingmind-onyx.inference-redis-credentials
for name in onyx radix redis; do
  cp "lingmind-$name.inference-$name-credentials" "lingmind.inference-$name-credentials"
done
MOCK_ONYX_NS=lingmind ./run.sh </dev/null
grep -q 'splitNamespaces=false' upgraded
echo "Standalone installer checks passed"
