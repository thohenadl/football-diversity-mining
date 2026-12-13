#!/bin/sh
# Startet das Dashboard aus jedem Verzeichnis: ./dashboard/start.sh [--no-open] [--port N]
# Installiert beim ersten Mal die Abhängigkeiten, baut bei Bedarf und öffnet den Browser.
set -e
DIR="$(cd "$(dirname "$0")" && pwd -P)"
cd "$DIR"
command -v node >/dev/null || { echo "Node.js fehlt (benötigt ≥ 22.5)." >&2; exit 1; }
[ -d node_modules ] || npm install --no-fund --no-audit
exec node server.mjs "$@"
