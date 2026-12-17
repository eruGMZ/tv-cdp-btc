#!/usr/bin/env bash
# Lanzar TradingView Desktop con CDP en Linux.
# Variables: TV_BIN, TV_CDP_PORT (del entorno o del .env)
set -u

dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# Mismo orden que monitor.mjs: scripts/.env y luego la raíz. El entorno tiene prioridad.
for f in "$dir/../.env" "$dir/../../.env"; do
  [[ -f "$f" ]] || continue
  for k in TV_BIN TV_CDP_PORT; do
    [[ -n "${!k:-}" ]] && continue
    v="$(sed -n "s/^[[:space:]]*$k[[:space:]]*=[[:space:]]*//p" "$f" | head -n1 | tr -d '\r')"
    [[ -n "$v" ]] && export "$k=$v"
  done
  break
done

bin="${TV_BIN:-/usr/bin/tradingview}"
port="${TV_CDP_PORT:-9222}"
url="http://localhost:$port/json"

real="$(readlink -f "$bin")"
if [[ ! -x "$real" ]]; then
  echo "ERROR: no se encontro TradingView en $bin (define TV_BIN en .env)" >&2
  exit 1
fi

if curl -sf -m 3 "$url" >/dev/null; then
  echo "TradingView ya esta corriendo con CDP en el puerto $port."
  exit 0
fi

for p in /proc/[0-9]*; do
  if [[ "$(readlink "$p/exe" 2>/dev/null)" == "$real" ]]; then
    echo "ERROR: TradingView esta abierto sin CDP en el puerto $port." >&2
    echo "Cierralo, o ejecuta: $dir/reset_tv.sh" >&2
    exit 1
  fi
done

echo "Lanzando TradingView con CDP (puerto $port)..."
setsid nohup "$bin" "--remote-debugging-port=$port" >/dev/null 2>&1 &

for i in 1 2 3 4 5 6 7; do
  sleep 3
  if curl -sf -m 3 "$url" >/dev/null; then
    echo "TradingView listo."
    exit 0
  fi
  echo "Intento $i/7 - CDP no responde aun..."
done

echo "ERROR: CDP no respondio en el puerto $port" >&2
exit 1
