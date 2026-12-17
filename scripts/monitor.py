#!/usr/bin/env python3
"""
BTC LONG Signal Monitor
------------------------
Chequea cada hora (ventana 07:00-11:00 CDMX) si el indicador
BTC Paper H4 Trend cumple las condiciones de entrada LONG.

Arquitectura:
  Este script  →  MCP server (stdio)  →  CDP :9222  →  TradingView Desktop
                      ↓
                  Claude API (análisis + resumen)

Dependencias:
  pip install anthropic pywin10toast pytz
  (Telegram opcional: pip install python-telegram-bot)

Configuración:
  Crear .env en la misma carpeta con:
    ANTHROPIC_API_KEY=sk-ant-...
    TELEGRAM_BOT_TOKEN=...   (opcional)
    TELEGRAM_CHAT_ID=...     (opcional)
"""

import json
import os
import subprocess
import sys
import time
import threading
import logging
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

# ── Configuración ──────────────────────────────────────────────────────────────

SCRIPT_DIR   = Path(__file__).parent
ROOT_DIR     = SCRIPT_DIR.parent
MCP_SERVER   = Path(r"C:\Users\manol\tradingview-mcp\build\index.js")
CDP_URL      = "http://localhost:9222"
TV_LAUNCH_PS = SCRIPT_DIR / "windows" / "launch_tv.ps1"
TV_RESET_PS  = SCRIPT_DIR / "windows" / "reset_tv.ps1"
LOG_FILE     = ROOT_DIR / "monitor.log"

CDMX_TZ             = ZoneInfo("America/Mexico_City")
TRADING_HOUR_START  = 7    # 07:00 CDMX
TRADING_HOUR_END    = 11   # 11:00 CDMX
CHECK_INTERVAL_SEC  = 3600 # cada hora

# Condiciones de señal LONG (replicamos la lógica del indicador)
ADX_4H_MIN    = 25.0   # ADX en 4H debe superar este valor
RSI_1H_MIN    = 30.0   # RSI 1H no debe estar sobrevendido extremo
RSI_1H_MAX    = 55.0   # RSI 1H no debe estar sobrecomprado en la entrada
MCP_RETRIES   = 2      # intentos antes de hacer reset

# ── Logging ───────────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
log = logging.getLogger("btc-monitor")

# ── Cliente MCP (JSON-RPC sobre stdio) ────────────────────────────────────────

class MCPClient:
    """Cliente mínimo para el MCP server de TradingView (stdio/NDJSON)."""

    def __init__(self, server_path: Path):
        self.server_path = server_path
        self.proc = None
        self._id  = 0
        self._lock = threading.Lock()

    def start(self):
        log.info("Iniciando MCP server...")
        self.proc = subprocess.Popen(
            ["node", str(self.server_path)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
            encoding="utf-8",
        )
        # Handshake MCP
        self._rpc("initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "btc-monitor", "version": "1.0"},
        })
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}})
        log.info("MCP server listo.")

    def stop(self):
        if self.proc:
            self.proc.terminate()
            self.proc = None

    def call(self, tool: str, args: dict = None) -> dict:
        """Llama una herramienta MCP y devuelve el contenido parseado."""
        result = self._rpc("tools/call", {"name": tool, "arguments": args or {}})
        # El MCP devuelve content[0].text como JSON string
        try:
            raw = result.get("result", {}).get("content", [{}])[0].get("text", "{}")
            return json.loads(raw)
        except Exception:
            return result

    def _next_id(self) -> int:
        self._id += 1
        return self._id

    def _send(self, msg: dict):
        line = json.dumps(msg, ensure_ascii=False)
        self.proc.stdin.write(line + "\n")
        self.proc.stdin.flush()

    def _read(self) -> dict:
        line = self.proc.stdout.readline()
        return json.loads(line) if line.strip() else {}

    def _rpc(self, method: str, params: dict) -> dict:
        with self._lock:
            msg_id = self._next_id()
            self._send({"jsonrpc": "2.0", "method": method, "params": params, "id": msg_id})
            # Leer hasta encontrar la respuesta con nuestro id
            for _ in range(20):
                resp = self._read()
                if resp.get("id") == msg_id:
                    return resp
            return {}

# ── Helpers de TradingView ─────────────────────────────────────────────────────

def tv_is_running() -> bool:
    """Comprueba si CDP está activo."""
    try:
        import urllib.request
        urllib.request.urlopen(CDP_URL + "/json", timeout=3)
        return True
    except Exception:
        return False

def launch_tv():
    log.info("Lanzando TradingView...")
    subprocess.run(["powershell", "-File", str(TV_LAUNCH_PS)], check=False)
    time.sleep(10)

def reset_tv():
    log.warning("Ejecutando reset de TradingView (popup / error MCP)...")
    subprocess.run(["powershell", "-File", str(TV_RESET_PS)], check=False)
    time.sleep(10)

def notify(message: str):
    """Notificación: consola + Windows toast + Telegram (si configurado)."""
    log.info(f"🔔 SEÑAL: {message}")

    # Windows toast notification
    try:
        from win10toast import ToastNotifier
        ToastNotifier().show_toast(
            "BTC LONG Signal",
            message,
            duration=15,
            threaded=True,
        )
    except Exception:
        pass

    # Telegram (opcional)
    token   = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    if token and chat_id:
        try:
            import urllib.request, urllib.parse
            payload = urllib.parse.urlencode({"chat_id": chat_id, "text": f"🟢 BTC LONG\n{message}"})
            urllib.request.urlopen(
                f"https://api.telegram.org/bot{token}/sendMessage?{payload}",
                timeout=5,
            )
        except Exception as e:
            log.warning(f"Telegram error: {e}")

# ── Lógica de señal ───────────────────────────────────────────────────────────

def in_trading_window() -> bool:
    now = datetime.now(CDMX_TZ)
    return TRADING_HOUR_START <= now.hour < TRADING_HOUR_END

def extract_float(value_str: str) -> float:
    """Convierte '47,050.14' → 47050.14"""
    try:
        return float(str(value_str).replace(",", ""))
    except Exception:
        return 0.0

def get_study_values(mcp: MCPClient, timeframe: str) -> dict:
    """Cambia timeframe y lee los valores del indicador."""
    mcp.call("chart_set_timeframe", {"timeframe": timeframe})
    time.sleep(2)
    result = mcp.call("data_get_study_values")
    studies = result.get("studies", [])
    if studies:
        return studies[0].get("values", {})
    return {}

def check_long_signal(mcp: MCPClient) -> dict:
    """
    Evalúa las condiciones de señal LONG.
    Devuelve dict con 'signal' (bool), 'reason', y los valores leídos.
    """
    log.info("Leyendo indicadores...")

    # 4H — para ADX y EMA200
    vals_4h = get_study_values(mcp, "240")
    adx_4h  = extract_float(vals_4h.get("ADX 14", 0))
    ema200_4h = extract_float(vals_4h.get("EMA 200", 0))
    atr_4h  = extract_float(vals_4h.get("ATR 14", 0))

    # 1H — para RSI y precio actual
    vals_1h = get_study_values(mcp, "60")
    rsi_1h  = extract_float(vals_1h.get("RSI 14", 0))
    ema20_1h = extract_float(vals_1h.get("EMA 20", 0))

    quote = mcp.call("quote_get")
    price = extract_float(quote.get("last", 0))

    # Condiciones
    cond_adx     = adx_4h > ADX_4H_MIN
    cond_price   = price > ema200_4h if ema200_4h > 0 else False
    cond_rsi     = RSI_1H_MIN <= rsi_1h <= RSI_1H_MAX
    cond_window  = in_trading_window()

    signal = cond_adx and cond_price and cond_rsi and cond_window

    # Niveles si hay señal
    entry = price
    sl    = round(entry - 1.5 * atr_4h, 2) if atr_4h else None
    t1    = round(entry + 1.5 * atr_4h, 2) if atr_4h else None
    t2    = round(entry + 2.5 * atr_4h, 2) if atr_4h else None

    reasons = []
    if not cond_adx:    reasons.append(f"ADX 4H {adx_4h:.1f} < {ADX_4H_MIN}")
    if not cond_price:  reasons.append(f"Precio ${price:,.0f} < EMA200 4H ${ema200_4h:,.0f}")
    if not cond_rsi:    reasons.append(f"RSI 1H {rsi_1h:.1f} fuera de rango {RSI_1H_MIN}-{RSI_1H_MAX}")
    if not cond_window:
        now = datetime.now(CDMX_TZ)
        reasons.append(f"Fuera de ventana CDMX (hora actual: {now.hour}:00)")

    return {
        "signal":    signal,
        "price":     price,
        "adx_4h":   adx_4h,
        "rsi_1h":   rsi_1h,
        "atr_4h":   atr_4h,
        "ema200_4h": ema200_4h,
        "ema20_1h":  ema20_1h,
        "entry":     entry,
        "sl":        sl,
        "t1":        t1,
        "t2":        t2,
        "reason":    " | ".join(reasons) if reasons else "Todas las condiciones OK",
    }

def summarize_with_claude(result: dict) -> str:
    """Pide a Claude un resumen conciso del análisis (opcional)."""
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        return ""
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=api_key)
        resp = client.messages.create(
            model="claude-haiku-4-5",
            max_tokens=200,
            messages=[{
                "role": "user",
                "content": (
                    f"Résumen en 2 líneas del análisis BTC:\n"
                    f"Señal LONG: {'SÍ' if result['signal'] else 'NO'}\n"
                    f"Precio: ${result['price']:,.0f} | ADX 4H: {result['adx_4h']:.1f} | "
                    f"RSI 1H: {result['rsi_1h']:.1f} | ATR 4H: ${result['atr_4h']:,.0f}\n"
                    f"Razón: {result['reason']}"
                ),
            }],
        )
        return resp.content[0].text
    except Exception as e:
        log.warning(f"Claude API error: {e}")
        return ""

# ── Loop principal ─────────────────────────────────────────────────────────────

def run_check(mcp: MCPClient, fail_count: list):
    """Un ciclo de chequeo completo con manejo de errores y reset."""
    try:
        result = check_long_signal(mcp)
        fail_count[0] = 0  # reset contador de fallos

        ts = datetime.now(CDMX_TZ).strftime("%H:%M CDMX")
        log.info(
            f"[{ts}] Señal: {'🟢 LONG' if result['signal'] else '🔴 NO'} | "
            f"Precio: ${result['price']:,.0f} | ADX 4H: {result['adx_4h']:.1f} | "
            f"RSI 1H: {result['rsi_1h']:.1f} | {result['reason']}"
        )

        if result["signal"]:
            summary = summarize_with_claude(result)
            msg = (
                f"Precio: ${result['entry']:,.0f}\n"
                f"SL:     ${result['sl']:,.0f}  (-1.5×ATR)\n"
                f"T1:     ${result['t1']:,.0f}  (+1.5×ATR)\n"
                f"T2:     ${result['t2']:,.0f}  (+2.5×ATR)\n"
                f"ATR 4H: ${result['atr_4h']:,.0f}\n"
            )
            if summary:
                msg += f"\n{summary}"
            notify(msg)

    except Exception as e:
        fail_count[0] += 1
        log.error(f"Error en chequeo (intento {fail_count[0]}): {e}")
        if fail_count[0] >= MCP_RETRIES:
            log.warning("Demasiados fallos consecutivos — ejecutando reset de TradingView")
            mcp.stop()
            reset_tv()
            mcp.start()
            fail_count[0] = 0


def main():
    log.info("=" * 60)
    log.info("BTC Long Monitor — iniciando")
    log.info(f"Ventana de trading: {TRADING_HOUR_START}:00-{TRADING_HOUR_END}:00 CDMX")
    log.info(f"Intervalo de chequeo: {CHECK_INTERVAL_SEC // 60} min")
    log.info("=" * 60)

    # Cargar .env si existe (busca en scripts/ y en la raíz del proyecto)
    env_file = SCRIPT_DIR / ".env"
    if not env_file.exists():
        env_file = ROOT_DIR / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())

    # Asegurar que TV esté corriendo
    if not tv_is_running():
        launch_tv()
    if not tv_is_running():
        log.error("No se pudo conectar a TradingView. Abrir manualmente y reintentar.")
        sys.exit(1)

    mcp = MCPClient(MCP_SERVER)
    mcp.start()

    fail_count = [0]

    try:
        while True:
            run_check(mcp, fail_count)
            log.info(f"Próximo chequeo en {CHECK_INTERVAL_SEC // 60} min...")
            time.sleep(CHECK_INTERVAL_SEC)
    except KeyboardInterrupt:
        log.info("Monitor detenido por el usuario.")
    finally:
        mcp.stop()


if __name__ == "__main__":
    main()
