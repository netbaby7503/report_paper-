#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${REPO_ROOT}"

HOST="${HOST:-127.0.0.1}"
PORT="${1:-${PORT:-8765}}"

if ! [[ "${PORT}" =~ ^[0-9]+$ ]] || (( PORT < 1 || PORT > 65535 )); then
  echo "Error: invalid port '${PORT}'. Usage: $0 [port]" >&2
  exit 2
fi

BIN="${REPO_ROOT}/target/release/report-paper"
if [[ ! -x "${BIN}" ]]; then
  echo "==> Building Report Paper Rust Studio (release)..."
  cargo build --release
fi

echo "==> Starting Report Paper Rust Studio at http://${HOST}:${PORT}"
echo "    Press Ctrl+C to stop."
exec "${BIN}" serve --host "${HOST}" --port "${PORT}"
