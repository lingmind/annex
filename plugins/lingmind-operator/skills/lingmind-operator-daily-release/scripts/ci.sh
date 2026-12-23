#!/bin/bash
set -eu
set +x
if [[ -f "$HOME/env/jenkins.env" ]]; then
  set -a
  source "$HOME/env/jenkins.env"
  set +a
fi
if [[ "${1:-}" == lock || "${1:-}" == verify-lock ]]; then
  mode="$1"; shift
  exec python3 -B "$(dirname "$0")/release.py" "${mode%-lock}" "$@"
fi
exec python3 "$(dirname "$0")/daily.py" "$@"
