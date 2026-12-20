#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mode="${1:---build}"
case "$mode" in --build|--open) ;; *) echo "Usage: ./dev.sh [--build|--open]" >&2; exit 1 ;; esac
python3 build.py
if [ "$mode" = "--open" ]; then
  open "$PWD/dist/Singapore-Bus.alfredworkflow"
fi
