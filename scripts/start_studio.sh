#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${REPO_ROOT}"

REQUESTED_PORT="${1:-8765}"
MAX_PORT=8780

if ! [[ "${REQUESTED_PORT}" =~ ^[0-9]+$ ]] || (( REQUESTED_PORT < 1 || REQUESTED_PORT > 65535 )); then
  echo "Error: invalid port '${REQUESTED_PORT}'. Usage: $0 [port]" >&2
  exit 2
fi

echo "==> Running Report Paper Studio self-diagnostic (doctor)..."
PYTHONPATH=src python3 -m report_paper doctor --port "${REQUESTED_PORT}" --repo-root "${REPO_ROOT}"

PORT="$(
  python3 - "${REQUESTED_PORT}" "${MAX_PORT}" <<'PY'
import socket
import sys

start = int(sys.argv[1])
end = max(start, int(sys.argv[2]))
for candidate in range(start, end + 1):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.settimeout(0.2)
        if probe.connect_ex(("127.0.0.1", candidate)) == 0:
            continue
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(("127.0.0.1", candidate))
        except OSError:
            continue
        print(candidate)
        sys.exit(0)
sys.exit(1)
PY
)" || {
  echo "Error: no available local port found between ${REQUESTED_PORT} and ${MAX_PORT}." >&2
  exit 1
}

if [[ "${PORT}" != "${REQUESTED_PORT}" ]]; then
  echo "==> Port ${REQUESTED_PORT} is busy; automatically switched to free port ${PORT}."
fi

echo "==> Starting Report Paper Studio at http://127.0.0.1:${PORT}"
echo "    Press Ctrl+C to stop."
PYTHONPATH=src exec python3 -m report_paper serve --host 127.0.0.1 --port "${PORT}" --repo-root "${REPO_ROOT}"
