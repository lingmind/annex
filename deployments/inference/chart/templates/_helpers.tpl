{{- define "inference.identity" -}}
{{- $auth := .root.Values.authentication -}}
{{- $s := $auth.services -}}
{{- $u := $auth.users -}}
{{- $issuer := required "services.issuer required" $s.issuer -}}
{{- $person := default $issuer $u.issuer -}}
{{- $aud := required "service audience required" (index $s (printf "%sAudience" .name)) -}}
{{- $userAud := required "user audience required" (index $u (printf "%sAudience" .name)) -}}
{{- if and (eq $issuer $person) (ne $aud $userAud) }}{{ fail "shared issuer requires matching user and service audiences" }}{{ end -}}
{{- $allowed := required "allowed clients required" (index $s (printf "%sAllowedClients" .name)) -}}
{{- $jwks := default (printf "%s/protocol/openid-connect/certs" $issuer) $s.jwksUri -}}
{{- $token := default (printf "%s/protocol/openid-connect/token" $issuer) $s.tokenEndpoint -}}
{{- $userKeys := default (printf "%s/protocol/openid-connect/certs" $person) $u.jwksUri -}}
{{- range $url := list $issuer $person $jwks $token $userKeys }}
{{- if not (regexMatch "^https://[a-zA-Z0-9.-]+(:[0-9]+)?(/[a-zA-Z0-9._~/-]*)?$" $url) }}{{ fail "OIDC endpoints must be HTTPS URLs without credentials, query or fragment" }}{{ end }}
{{- end }}
{{- if not (regexMatch "^[^[:space:]]+$" $s.scope) }}{{ fail "one service scope required" }}{{ end }}
LM_APPLICATION: inference
LM_SERVICE_SCOPE: {{ $s.scope | quote }}
KEYCLOAK_AUTH_SERVER_URL: {{ $issuer | quote }}
KEYCLOAK_ISSUER_URL: {{ $issuer | quote }}
KEYCLOAK_CLIENT_ID: {{ $aud | quote }}
KEYCLOAK_ALLOWED_SERVICE_CLIENTS: {{ $allowed | quote }}
{{- if eq $issuer $person }}
LM_AUTH_PROVIDER: lingmind
{{- else }}
LM_AUTH_PROVIDER: external
LM_USER_ISSUER: {{ $person | quote }}
LM_USER_JWKS_URI: {{ $userKeys | quote }}
LM_USER_AUDIENCE: {{ $userAud | quote }}
{{- end }}
{{- if eq .name "onyx" }}
LM_SERVICE_CLIENT_ID: {{ required "Onyx clientId required" $s.clientId | quote }}
LM_SERVICE_TOKEN_ENDPOINT: {{ $token | quote }}
LM_SERVICE_JWKS_URI: {{ $jwks | quote }}
{{- else }}
KEYCLOAK_JWKS_URI: {{ $jwks | quote }}
KEYCLOAK_ENABLED: "true"
KEYCLOAK_SERVICE_ACCOUNTS_ENABLED: "true"
KEYCLOAK_VERIFY_TOKEN_AUDIENCE: "true"
KEYCLOAK_SYNC_USERS: "false"
LM_IDENTITY_MANAGEMENT: external
{{- if $auth.trustedProvisioning }}
{{- if ne $issuer $person }}{{ fail "trusted provisioning requires a shared issuer" }}{{ end }}
LM_TRUSTED_PROVISIONING_ISSUER: {{ $issuer | quote }}
{{- end }}
{{- end }}
{{- end }}

{{- define "inference.namespace" -}}
{{- if and .root.Values.splitNamespaces (not .root.Values.inferOnly) -}}
{{- $ns := printf "%s-%s" .root.Release.Namespace .name -}}
{{- if gt (len $ns) 63 }}{{ fail "component namespace exceeds 63 characters" }}{{ end -}}
{{- $ns -}}
{{- else -}}
{{- .root.Release.Namespace -}}
{{- end -}}
{{- end -}}

{{- define "inference.host" -}}
{{- .name -}}
{{- if .root.Values.splitNamespaces }}.{{ include "inference.namespace" . }}{{ end -}}
{{- end -}}
