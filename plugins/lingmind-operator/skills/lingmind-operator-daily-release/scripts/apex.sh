#!/bin/bash
set -eu
set +x
umask 077
if [[ -r "$HOME/env/lingmind.env" ]]; then
  set -a
  source "$HOME/env/lingmind.env"
  set +a
fi
exec python3 -B "$(dirname "$0")/apex.py" "$@"
