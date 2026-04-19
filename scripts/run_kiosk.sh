#!/usr/bin/env bash
# Launch the full kiosk pipeline (arm agent + intake agent) in two
# background processes. Ctrl+C stops both cleanly.

set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"

cleanup() {
  echo "[run_kiosk] Stopping agents..."
  kill "${ARM_PID:-0}" "${INTAKE_PID:-0}" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "[run_kiosk] Starting arm_agent..."
python "${ROOT}/arm_agent.py" &
ARM_PID=$!
sleep 2

echo "[run_kiosk] Starting intake_agent..."
python "${ROOT}/intake_agent.py" &
INTAKE_PID=$!

echo "[run_kiosk] Both agents running (arm PID=${ARM_PID}, intake PID=${INTAKE_PID})."
echo "[run_kiosk] Press Ctrl+C to stop."
wait
