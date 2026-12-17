#!/usr/bin/env bash
# Kill + relaunch de TradingView en Linux (quita popups de upgrade y app colgada).
# Pierde: drawings de sesión sin guardar.
set -u

dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
bin="${TV_BIN:-}"
if [[ -z "$bin" ]]; then
  for f in "$dir/../.env" "$dir/../../.env"; do
    [[ -f "$f" ]] || continue
    bin="$(sed -n 's/^[[:space:]]*TV_BIN[[:space:]]*=[[:space:]]*//p' "$f" | head -n1 | tr -d '\r')"
    break
  done
fi
real="$(readlink -f "${bin:-/usr/bin/tradingview}")"

pids() {
  local p
  for p in /proc/[0-9]*; do
    [[ "$(readlink "$p/exe" 2>/dev/null)" == "$real" ]] && echo "${p#/proc/}"
  done
}

echo "Reiniciando TradingView..."
list="$(pids)"
if [[ -n "$list" ]]; then
  kill $list 2>/dev/null
  for _ in 1 2 3 4 5; do
    [[ -z "$(pids)" ]] && break
    sleep 1
  done
  list="$(pids)"
  [[ -n "$list" ]] && { kill -9 $list 2>/dev/null; sleep 1; }
  echo "Proceso terminado."
else
  echo "TradingView no estaba corriendo."
fi

exec "$dir/launch_tv.sh"
