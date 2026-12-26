{{- define "inference.radixInit" -}}
- name: radix-pre-migrate
  image: {{ .image | quote }}
  imagePullPolicy: {{ .root.Values.pullPolicy }}
  envFrom:
    - configMapRef:
        name: {{ .root.Release.Name }}-radix
    - secretRef:
        name: {{ .root.Release.Name }}-radix-credentials
  env:
    - name: RADIX_MIGRATION_MODE
      value: direct
  command: ["/bin/bash", "-ec"]
  args:
    - |
      cd /app
      export PGPASSWORD="$DATABASE_PASSWORD" PGCONNECT_TIMEOUT=4
      db=(psql -XAtq -v ON_ERROR_STOP=1 -h "$DATABASE_HOST" -p "$DATABASE_PORT" -U "$DATABASE_USERNAME" -d "$DATABASE_NAME")
      for attempt in {1..90}; do
        if "${db[@]}" -c 'SELECT 1' >/dev/null 2>&1; then break; fi
        sleep 2
      done
      # On an empty database Strapi must create its base schema first.
      existing=$("${db[@]}" -c "SELECT to_regclass('public.strapi_database_schema') IS NOT NULL")
      if [[ $existing == t ]]; then
        exec scripts/run-database-migrations.sh
      fi
      echo 'Initial Strapi bootstrap. No existing schema to upgrade.'
{{- end }}

{{- define "inference.radixStartup" -}}
lifecycle:
  postStart:
    exec:
      command:
        - /bin/bash
        - -ec
        - |
          cd /app
          exec >>/proc/1/fd/1 2>&1
          for attempt in {1..150}; do
            if curl --noproxy '*' -fsS --max-time 3 http://127.0.0.1:1337/_health >/dev/null 2>&1; then
              # b760 ships an UPDATE for a legacy table absent on new Strapi installations.
              legacy=database/post-schema-migrations/202610140002_raise_legacy_tracking_low_threshold.sql
              if [[ -f $legacy ]]; then
                exists=$(PGPASSWORD="$DATABASE_PASSWORD" PGCONNECT_TIMEOUT=5 psql -XAtq -v ON_ERROR_STOP=1 -h "$DATABASE_HOST" -p "$DATABASE_PORT" -U "$DATABASE_USERNAME" -d "$DATABASE_NAME" -c "SELECT to_regclass('public.inference_configs') IS NOT NULL")
                if [[ $exists == f ]]; then
                  echo "No legacy inference_configs table. Skipping $legacy"
                  mv "$legacy" "$legacy.skip"
                  trap 'mv "$legacy.skip" "$legacy"' EXIT
                fi
              fi
              RADIX_MIGRATION_MODE=direct scripts/run-post-schema-migrations.sh
              touch /tmp/radix-schema-ready
              exit 0
            fi
            sleep 2
          done
          echo 'Radix did not reach /_health before post-schema migration'
          exit 1
startupProbe:
  exec:
    command: ["test", "-f", "/tmp/radix-schema-ready"]
  periodSeconds: 5
  failureThreshold: 100
{{- end }}

{{- define "inference.onyxInit" -}}
- name: wait-for-radix
  image: {{ .image | quote }}
  imagePullPolicy: {{ .root.Values.pullPolicy }}
  command: ["python", "-c"]
  args:
    - |
      import time, urllib.request
      client = urllib.request.build_opener(urllib.request.ProxyHandler({}))
      for _ in range(180):
          try:
              with client.open("http://{{ include "inference.host" (dict "root" .root "name" "radix") }}/_health", timeout=3) as response:
                  if 200 <= response.status < 300:
                      break
          except OSError:
              pass
          time.sleep(2)
      else:
          raise SystemExit("Radix schema is not ready")
{{- end }}
