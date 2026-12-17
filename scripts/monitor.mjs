#!/usr/bin/env node
/**
 * BTC LONG Signal Monitor
 * -----------------------
 * Chequea cada hora (ventana 07:00-11:00 CDMX) si las condiciones
 * de entrada LONG están activas usando el indicador BTC Paper H4 Trend.
 *
 * Dependencias: solo Node.js (ya instalado). Sin npm install.
 *
 * Uso:
 *   node monitor.mjs
 *
 * .env en scripts/ o en tv-cdp-btc/:
 *   ANTHROPIC_API_KEY=sk-ant-...
 *   TELEGRAM_BOT_TOKEN=...   (opcional)
 *   TELEGRAM_CHAT_ID=...     (opcional)
 */

import { spawn }                          from "node:child_process";
import { readFileSync, existsSync,
         writeFileSync, mkdirSync,
         appendFileSync }                 from "node:fs";
import { resolve, dirname }              from "node:path";
import { fileURLToPath }                 from "node:url";

// ── Rutas ──────────────────────────────────────────────────────────────────────

const SCRIPT_DIR  = dirname(fileURLToPath(import.meta.url));
const ROOT_DIR    = resolve(SCRIPT_DIR, "..");
const IS_WIN      = process.platform === "win32";
const OS_DIR      = resolve(SCRIPT_DIR, IS_WIN ? "windows" : "linux");
const EXT         = IS_WIN ? "ps1" : "sh";
const TV_LAUNCH   = resolve(OS_DIR, `launch_tv.${EXT}`);
const TV_RESET    = resolve(OS_DIR, `reset_tv.${EXT}`);
const PAPERS_DIR  = resolve(ROOT_DIR, "papers");
const PAPERS_LOG  = resolve(PAPERS_DIR, "papers.csv");

// ── Configuración ──────────────────────────────────────────────────────────────

const TRADING_HOUR_START = 7;    // 07:00 CDMX = 13:00 UTC (pico de volumen institucional)
const TRADING_HOUR_END   = 11;   // 11:00 CDMX = 17:00 UTC
const CHECK_INTERVAL_MS  = 60 * 60 * 1000;  // 1 hora
const ADX_4H_MIN         = 25;
const RSI_1H_MIN         = 30;
const RSI_1H_MAX         = 55;
const RR_T1_MIN          = 1;    // R:R mínimo en T1 para abrir paper
const MCP_RETRIES        = 2;
const AUTOSAVE_MS        = 2 * 60 * 1000;  // guardar el layout cada 2 min
const SAVE_WAIT_MS       = 3_000;          // tiempo para que TV suba el layout

// ── .env loader ───────────────────────────────────────────────────────────────

function loadEnv() {
  const candidates = [
    resolve(SCRIPT_DIR, ".env"),
    resolve(ROOT_DIR,   ".env"),
  ];
  for (const f of candidates) {
    if (existsSync(f)) {
      for (const line of readFileSync(f, "utf8").split("\n")) {
        const trimmed = line.trim();
        if (!trimmed || trimmed.startsWith("#")) continue;
        const [k, ...rest] = trimmed.split("=");
        if (k && rest.length) process.env[k.trim()] ??= rest.join("=").trim();
      }
      log(`Env cargado desde: ${f}`);
      return;
    }
  }
}

// Se llama después de loadEnv(), para que tome los valores del .env
let MCP_SERVER, CDP_URL;

function loadConfig() {
  const server = process.env.TV_MCP_SERVER
    || (IS_WIN ? "C:/Users/manol/tradingview-mcp/src/server.js" : "");
  if (!server) throw new Error("Falta TV_MCP_SERVER en el .env (ver .env.example)");
  MCP_SERVER = resolve(server);
  if (!existsSync(MCP_SERVER)) throw new Error(`No existe el MCP server: ${MCP_SERVER}`);
  // En Windows el puerto está fijo en scripts/windows/launch_tv.ps1
  const port = (!IS_WIN && process.env.TV_CDP_PORT) || "9222";
  CDP_URL = `http://localhost:${port}`;
}

// ── Logger ────────────────────────────────────────────────────────────────────

function log(msg, level = "INFO") {
  const ts = new Date().toLocaleString("es-MX", { timeZone: "America/Mexico_City" });
  console.log(`${ts} [${level}] ${msg}`);
}

// ── Cliente MCP (JSON-RPC sobre stdio) ────────────────────────────────────────

class MCPClient {
  constructor(serverPath) {
    this.serverPath = serverPath;
    this.proc       = null;
    this._id        = 0;
    this._pending   = new Map();   // id → { resolve, reject }
    this._buf       = "";
  }

  start() {
    return new Promise((resolve, reject) => {
      log("Iniciando MCP server...");
      this.proc = spawn("node", [this.serverPath], {
        stdio: ["pipe", "pipe", "pipe"],
      });

      this.proc.stdout.setEncoding("utf8");
      this.proc.stdout.on("data", (chunk) => {
        this._buf += chunk;
        const lines = this._buf.split("\n");
        this._buf = lines.pop();              // último fragmento incompleto
        for (const line of lines) {
          if (!line.trim()) continue;
          try {
            const msg = JSON.parse(line);
            const cb  = this._pending.get(msg.id);
            if (cb) { this._pending.delete(msg.id); cb.resolve(msg); }
          } catch { /* notificaciones sin id, ignorar */ }
        }
      });

      this.proc.stderr.on("data", (d) => {
        const msg = d.toString();
        if (msg.includes("error") || msg.includes("Error")) log(msg.trim(), "WARN");
      });

      this.proc.on("error", reject);

      // Handshake
      this._rpc("initialize", {
        protocolVersion: "2024-11-05",
        capabilities: {},
        clientInfo: { name: "btc-monitor", version: "1.0" },
      }).then(() => {
        this._send({ jsonrpc: "2.0", method: "notifications/initialized", params: {} });
        log("MCP server listo.");
        resolve();
      }).catch(reject);
    });
  }

  stop() {
    this.proc?.kill();
    this.proc = null;
  }

  async call(tool, args = {}) {
    const result = await this._rpc("tools/call", { name: tool, arguments: args });
    try {
      const text = result?.result?.content?.[0]?.text ?? "{}";
      return JSON.parse(text);
    } catch {
      return result ?? {};
    }
  }

  _nextId() { return ++this._id; }

  _send(msg) {
    this.proc.stdin.write(JSON.stringify(msg) + "\n");
  }

  _rpc(method, params) {
    return new Promise((resolve, reject) => {
      const id = this._nextId();
      this._pending.set(id, { resolve, reject });
      this._send({ jsonrpc: "2.0", method, params, id });
      setTimeout(() => {
        if (this._pending.has(id)) {
          this._pending.delete(id);
          reject(new Error(`Timeout esperando respuesta para: ${method}`));
        }
      }, 15_000);
    });
  }
}

// ── Helpers ───────────────────────────────────────────────────────────────────

function toFloat(val) {
  return parseFloat(String(val ?? 0).replace(/,/g, "")) || 0;
}

function inTradingWindow() {
  const now     = new Date();
  const utcDay  = now.getUTCDay();   // 0=Dom, 1=Lun, ..., 5=Sáb, 6=Dom
  const utcHour = now.getUTCHours();

  // Bloquear fines de semana (liquidez mínima, slippage alto)
  if (utcDay === 0 || utcDay === 6) return false;

  // Bloquear viernes tarde ≥ 13:00 UTC (cierre de posiciones institucionales)
  if (utcDay === 5 && utcHour >= 13) return false;

  // Ventana óptima: 07:00–11:00 CDMX = 13:00–17:00 UTC
  const cdmxHour = new Date(now.toLocaleString("en-US", { timeZone: "America/Mexico_City" })).getHours();
  return cdmxHour >= TRADING_HOUR_START && cdmxHour < TRADING_HOUR_END;
}

async function tvIsRunning() {
  try {
    const r = await fetch(`${CDP_URL}/json`, { signal: AbortSignal.timeout(3000) });
    return r.ok;
  } catch { return false; }
}

function runScript(scriptPath) {
  return new Promise((resolve, reject) => {
    const [cmd, args] = IS_WIN ? ["powershell", ["-File", scriptPath]] : ["bash", [scriptPath]];
    const p = spawn(cmd, args, { stdio: "inherit" });
    p.on("error", reject);
    p.on("close", resolve);
  });
}

async function launchTV() {
  log("Lanzando TradingView...");
  await runScript(TV_LAUNCH);
  await sleep(10_000);
}

async function resetTV() {
  log("Ejecutando reset de TradingView...", "WARN");
  await runScript(TV_RESET);
  await sleep(10_000);
}

// ── Guardado del layout (Ctrl+S vía CDP) ──────────────────────────────────────
// El plan Basic muestra un popup sin botón de cerrar y la única salida es
// reiniciar la app, así que los dibujos se guardan antes de que eso pase.

function sendCtrlS(wsUrl) {
  return new Promise((resolve, reject) => {
    const ws = new WebSocket(wsUrl);
    const key = { modifiers: 2, key: "s", code: "KeyS", windowsVirtualKeyCode: 83 };
    let pending = 2;
    const done = (err) => {
      clearTimeout(timer);
      ws.close();
      err ? reject(err) : resolve();
    };
    const timer = setTimeout(() => done(new Error("timeout de CDP")), 5_000);
    ws.onerror = () => done(new Error("error de WebSocket CDP"));
    ws.onopen = () => {
      ["rawKeyDown", "keyUp"].forEach((type, i) => ws.send(JSON.stringify({
        id: i + 1, method: "Input.dispatchKeyEvent", params: { type, ...key },
      })));
    };
    ws.onmessage = (ev) => {
      const msg = JSON.parse(ev.data);
      if (!msg.id) return;
      if (msg.error) return done(new Error(msg.error.message));
      if (--pending === 0) done();
    };
  });
}

async function saveLayout() {
  try {
    const r = await fetch(`${CDP_URL}/json`, { signal: AbortSignal.timeout(3000) });
    const charts = (await r.json()).filter(t =>
      t.type === "page" && t.webSocketDebuggerUrl && /tradingview\.com\/chart/.test(t.url));
    if (!charts.length) throw new Error("no hay ningún chart abierto");
    for (const t of charts) await sendCtrlS(t.webSocketDebuggerUrl);
    await sleep(SAVE_WAIT_MS);
    return true;
  } catch (e) {
    log(`No se pudo guardar el layout: ${e.message}`, "WARN");
    return false;
  }
}

function sleep(ms) { return new Promise(r => setTimeout(r, ms)); }

// ── Notificaciones ────────────────────────────────────────────────────────────

async function notify(title, body) {
  log(`🔔 SEÑAL: ${title} — ${body}`);

  desktopNotify(title, body);

  // Telegram (opcional)
  const token  = process.env.TELEGRAM_BOT_TOKEN;
  const chatId = process.env.TELEGRAM_CHAT_ID;
  if (token && chatId) {
    try {
      const text = encodeURIComponent(`🟢 BTC LONG\n${title}\n${body}`);
      await fetch(`https://api.telegram.org/bot${token}/sendMessage?chat_id=${chatId}&text=${text}`,
        { signal: AbortSignal.timeout(5000) });
    } catch (e) { log(`Telegram error: ${e.message}`, "WARN"); }
  }
}

function desktopNotify(title, body) {
  if (!IS_WIN) {
    const p = spawn("notify-send", ["--urgency=critical", "--app-name=BTC Monitor", "--", title, body],
      { stdio: "ignore", detached: true });
    p.on("error", (e) => log(`notify-send error: ${e.message}`, "WARN"));
    p.unref();
    return;
  }

  // Windows toast via PowerShell (sin dependencias extra)
  const ps = `
    Add-Type -AssemblyName System.Windows.Forms
    $n = New-Object System.Windows.Forms.NotifyIcon
    $n.Icon = [System.Drawing.SystemIcons]::Information
    $n.BalloonTipTitle = '${title.replace(/'/g, "''")}'
    $n.BalloonTipText  = '${body.replace(/'/g, "''")}'
    $n.Visible = $true
    $n.ShowBalloonTip(10000)
    Start-Sleep -Seconds 12
    $n.Dispose()
  `.trim();
  spawn("powershell", ["-Command", ps], { stdio: "ignore", detached: true }).unref();
}

// ── Lógica de señal ───────────────────────────────────────────────────────────

// Lee los plots del indicador en la ÚLTIMA vela, directo de su serie de datos.
// No usar data_get_study_values: lee la Data Window, que muestra los valores
// de la vela que esté bajo el cursor.
const STUDY_NAME = "BTC Paper H4 Trend";
const READ_LAST_BAR_JS = `(() => {
  const widget = window.TradingViewApi._activeChartWidgetWV.value();
  const model  = widget._chartWidget.model();
  const bars   = model.mainSeries().bars();
  const study  = model.model().dataSources()
    .find(s => s.metaInfo && s.metaInfo().description === ${JSON.stringify(STUDY_NAME)});
  if (!study) return { error: "indicador no encontrado en el chart" };
  const bar = bars.valueAt(bars.lastIndex());
  const row = study.data().valueAt(study.data().lastIndex());
  if (!bar || !row) return { error: "sin datos todavía" };
  if (row[0] !== bar[0]) return { error: "el indicador aún no llega a la última vela" };
  const meta = study.metaInfo(), values = {};
  meta.plots.forEach((p, i) => {
    const title = meta.styles && meta.styles[p.id] && meta.styles[p.id].title;
    if (title && Number.isFinite(row[i + 1])) values[title] = row[i + 1];
  });
  return { resolution: widget.resolution(), values };
})()`;

async function getStudyValues(mcp, timeframe) {
  await mcp.call("chart_set_timeframe", { timeframe });
  const wanted = timeframe === "1D" ? ["1D", "D"] : [timeframe];
  let last = "sin respuesta";
  for (let i = 0; i < 10; i++) {
    await sleep(i ? 1000 : 2000);
    const res = await mcp.call("ui_evaluate", { expression: READ_LAST_BAR_JS });
    const r = res?.result;
    if (r?.values && wanted.includes(r.resolution)) return r.values;
    last = r?.error ?? (r?.resolution ? `el chart sigue en ${r.resolution}` : JSON.stringify(res));
  }
  // Mejor fallar el chequeo que calcular una señal con valores incompletos
  throw new Error(`No se pudo leer ${STUDY_NAME} en ${timeframe}: ${last}`);
}

async function checkLongSignal(mcp) {
  log("Leyendo indicadores...");

  // ── 4H: contexto y niveles estructurales ──────────────────────────────────
  const v4h       = await getStudyValues(mcp, "240");
  const adx4h     = toFloat(v4h["ADX 14"]);
  const ema200_4h = toFloat(v4h["EMA 200"]);
  const ema20_4h  = toFloat(v4h["EMA 20"]);
  const bbInf_4h  = toFloat(v4h["BB Inferior"]);
  const bbSup_4h  = toFloat(v4h["BB Superior"]);
  const atr4h     = toFloat(v4h["ATR 14"]);

  // ── 1D: ATR diario como tope del buffer (evita R:R comprimido en spikes) ─────
  const v1d  = await getStudyValues(mcp, "1D");
  const atr1d = toFloat(v1d["ATR 14"]);

  // ── 1H: ejecución y resistencias inmediatas ────────────────────────────────
  const v1h      = await getStudyValues(mcp, "60");
  const rsi1h    = toFloat(v1h["RSI 14"]);
  const ema20_1h = toFloat(v1h["EMA 20"]);
  const ema50_1h = toFloat(v1h["EMA 50"]);

  const quote = await mcp.call("quote_get");
  const price = toFloat(quote.last);

  // ── Condiciones de señal ───────────────────────────────────────────────────
  const condAdx    = adx4h    > ADX_4H_MIN;
  const condPrice  = ema200_4h > 0 && price > ema200_4h;
  const condRsi    = rsi1h >= RSI_1H_MIN && rsi1h <= RSI_1H_MAX;
  const condWindow = inTradingWindow();

  // T1: primera resistencia ARRIBA del precio — EMA 20 1H, si no EMA 50 1H.
  // Sin resistencia arriba no hay target válido y no se abre paper.
  const t1Res   = [["EMA 20 1H", ema20_1h], ["EMA 50 1H", ema50_1h]]
    .find(([, v]) => Math.round(v) > price);
  const t1      = t1Res ? Math.round(t1Res[1]) : null;
  const t1Label = t1Res ? t1Res[0] : null;
  const condT1  = t1 !== null;

  const reasons = [];
  if (!condAdx)    reasons.push(`ADX 4H ${adx4h.toFixed(1)} < ${ADX_4H_MIN}`);
  if (!condPrice)  reasons.push(`Precio $${price.toLocaleString()} < EMA200 4H $${ema200_4h.toLocaleString()}`);
  if (!condRsi)    reasons.push(`RSI 1H ${rsi1h.toFixed(1)} fuera de rango ${RSI_1H_MIN}-${RSI_1H_MAX}`);
  if (!condT1)     reasons.push("Sin resistencia arriba del precio para T1 (EMA 20 / EMA 50 1H)");
  if (!condWindow) {
    const utcDay  = new Date().getUTCDay();
    const utcHour = new Date().getUTCHours();
    if (utcDay === 0 || utcDay === 6)
      reasons.push("Fin de semana — señales desactivadas");
    else if (utcDay === 5 && utcHour >= 13)
      reasons.push("Viernes tarde ≥13:00 UTC — señales desactivadas");
    else
      reasons.push(`Fuera de ventana CDMX (${TRADING_HOUR_START}:00-${TRADING_HOUR_END}:00)`);
  }

  // ── Niveles estructurales (no simétricos) ──────────────────────────────────
  const entry = price;

  // SL: el más conservador entre BB inferior 4H (−buffer) y 2×ATR
  // Buffer = min(0.5×ATR_4H, 1×ATR_1D) — tope diario evita R:R < 1 en spikes de volatilidad
  const bbBuffer = (atr4h > 0 && atr1d > 0) ? Math.min(0.5 * atr4h, atr1d)
                 : (atr4h > 0)               ? 0.5 * atr4h
                 : 0;
  const slByBB  = (bbInf_4h > 0 && bbBuffer > 0) ? Math.round(bbInf_4h - bbBuffer) : null;
  const slByATR = atr4h    > 0 ? Math.round(entry - 2 * atr4h) : null;
  const sl = slByBB && slByATR ? Math.max(slByBB, slByATR) : (slByBB ?? slByATR);

  // T2: resistencia media — EMA 20 4H (si está sobre precio) o BB superior 4H
  const t2 = (ema20_4h > entry)
    ? Math.round(ema20_4h)
    : (bbSup_4h > entry ? Math.round(bbSup_4h) : null);

  // R:R
  const risk = sl   ? entry - sl : null;
  const rrT1 = (risk && t1) ? ((t1 - entry) / risk).toFixed(2) : null;
  const rrT2 = (risk && t2) ? ((t2 - entry) / risk).toFixed(2) : null;

  // ratio > 1 → tope ATR_1D entró en acción (spike de volatilidad)
  const bbRatio = (atr4h > 0 && atr1d > 0) ? +((0.5 * atr4h) / atr1d).toFixed(3) : null;

  // R:R mínimo, sin redondear (0.996 no debe pasar como 1.00)
  const rr     = (t1 && risk > 0) ? (t1 - entry) / risk : null;
  const condRR = rr !== null && rr >= RR_T1_MIN;
  if (condT1 && !condRR)
    reasons.push(rr === null ? "Sin SL válido bajo la entrada" : `R:R T1 ${rr.toFixed(3)} < ${RR_T1_MIN}`);

  const signal = condAdx && condPrice && condRsi && condWindow && condT1 && condRR;

  return {
    signal, price, adx4h, rsi1h, atr4h, atr1d, bbBuffer, bbRatio,
    ema200_4h, ema20_4h, ema20_1h, bbInf_4h, bbSup_4h,
    entry, sl, t1, t1Label, t2, risk, rrT1, rrT2,
    reason: reasons.length ? reasons.join(" | ") : "Todas las condiciones OK",
  };
}

function savePaper(result, summary = "") {
  mkdirSync(PAPERS_DIR, { recursive: true });

  const now    = new Date();
  const cdmx   = new Date(now.toLocaleString("en-US", { timeZone: "America/Mexico_City" }));
  const stamp  = cdmx.toISOString().slice(0, 19).replace("T", "_").replace(/:/g, "-");
  const id     = `LONG_${stamp}`;

  // ── JSON completo del paper ──────────────────────────────────────────────
  const paper = {
    id,
    symbol:    "BINANCE:BTCUSDT",
    side:      "LONG",
    timeframe: "1H",
    opened_at: now.toISOString(),
    opened_at_cdmx: cdmx.toLocaleString("es-MX", { timeZone: "America/Mexico_City" }),
    status:       "OPEN",        // OPEN | WIN | LOSS | EXPIRED
    size_modifier: 1.0,         // 0.5 en viernes tarde (cuando se implemente reducción)
    entry:     result.entry,
    sl:        result.sl,
    t1:        result.t1,
    t2:        result.t2,
    atr_4h:    result.atr4h,
    atr_1d:    result.atr1d,
    bb_buffer: result.bbBuffer,
    bb_ratio:  result.bbRatio,   // >1 → tope ATR_1D activo (spike de volatilidad)
    risk:      result.entry && result.sl ? Math.abs(result.entry - result.sl) : null,
    rr_t1:     result.rrT1,
    rr_t2:     result.rrT2,
    indicators: {
      adx_4h:    result.adx4h,
      rsi_1h:    result.rsi1h,
      ema200_4h: result.ema200_4h,
      price:     result.price,
    },
    notes:     summary,
    closed_at: null,
    close_price: null,
    pnl_pct:   null,
  };

  // ── Archivo JSON individual ──────────────────────────────────────────────
  const jsonPath = resolve(PAPERS_DIR, `${id}.json`);
  writeFileSync(jsonPath, JSON.stringify(paper, null, 2), "utf8");

  // ── Fila en CSV resumen ──────────────────────────────────────────────────
  const csvHeader = "id,opened_at_cdmx,symbol,side,entry,sl,t1,t2,atr_4h,atr_1d,bb_ratio,bb_cap_active,rr_t1,rr_t2,adx_4h,rsi_1h,status,pnl_pct\n";
  if (!existsSync(PAPERS_LOG)) writeFileSync(PAPERS_LOG, csvHeader, "utf8");
  const row = [
    id, paper.opened_at_cdmx, paper.symbol, paper.side,
    paper.entry, paper.sl, paper.t1, paper.t2,
    paper.atr_4h, paper.atr_1d,
    paper.bb_ratio, paper.bb_ratio > 1 ? "YES" : "NO",
    paper.rr_t1, paper.rr_t2,
    paper.indicators.adx_4h, paper.indicators.rsi_1h,
    paper.status, "",
  ].join(",") + "\n";
  appendFileSync(PAPERS_LOG, row, "utf8");

  log(`Paper guardado → papers/${id}.json`);
  return { id, jsonPath };
}

async function drawLevels(mcp, result) {
  const ts  = Math.floor(Date.now() / 1000);
  // point2 = 50 velas 1H hacia adelante como ancho visual del elemento
  const ts2 = ts + 50 * 3600;

  // No se borra ningún dibujo: los del usuario y los de señales anteriores
  // son el historial de papers para backtest. No usar draw_clear.

  // Long Position nativo de TradingView (elemento de Forecasting)
  // Muestra zona verde (profit) y roja (loss) con R:R visual integrado
  await mcp.call("draw_shape", {
    shape:    "long_position",
    point:  { time: ts,  price: result.entry },
    point2: { time: ts2, price: result.sl },
    overrides: JSON.stringify({
      profitLevel: result.t1,   // T1 como primer target
      stopLevel:   result.sl,
    }),
  });

  // T2 como línea adicional (el elemento nativo solo soporta 1 target)
  if (result.t2) {
    await mcp.call("draw_shape", {
      shape: "horizontal_line",
      point: { time: ts, price: result.t2 },
      overrides: JSON.stringify({
        linecolor: "#AAFFCC",
        linewidth: 1,
        linestyle: 1,
        text: `T2 $${result.t2?.toLocaleString()} (+2.5×ATR)`,
      }),
    });
  }

  log(`Long Position dibujado — Entrada: $${result.entry?.toLocaleString()} | SL: $${result.sl?.toLocaleString()} | T1: $${result.t1?.toLocaleString()} | T2: $${result.t2?.toLocaleString()}`);
}

async function summarizeWithClaude(result) {
  const apiKey = process.env.ANTHROPIC_API_KEY;
  if (!apiKey) return "";
  try {
    const res = await fetch("https://api.anthropic.com/v1/messages", {
      method: "POST",
      headers: {
        "x-api-key": apiKey,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
      },
      body: JSON.stringify({
        model: "claude-haiku-4-5",
        max_tokens: 150,
        messages: [{
          role: "user",
          content: `Resumen en 2 líneas del análisis BTC:\n`
            + `Señal LONG: ${result.signal ? "SÍ" : "NO"}\n`
            + `Precio: $${result.price?.toLocaleString()} | ADX 4H: ${result.adx4h?.toFixed(1)}`
            + ` | RSI 1H: ${result.rsi1h?.toFixed(1)} | ATR 4H: $${result.atr4h?.toLocaleString()}\n`
            + `Razón: ${result.reason}`,
        }],
      }),
      signal: AbortSignal.timeout(10_000),
    });
    const data = await res.json();
    return data?.content?.[0]?.text ?? "";
  } catch (e) {
    log(`Claude API error: ${e.message}`, "WARN");
    return "";
  }
}

// ── Loop principal ─────────────────────────────────────────────────────────────

async function runCheck(mcp, state, { silentAlert = false } = {}) {
  state.busy = true;   // pausa el autoguardado mientras se usa o reinicia TV
  try {
    const result = await checkLongSignal(mcp);
    state.fails = 0;

    const icon = result.signal ? "🟢 LONG" : "🔴 NO";
    const rrInfo = result.rrT1 ? ` | R:R T1 ${result.rrT1} / T2 ${result.rrT2}` : "";
    log(`Señal: ${icon} | Precio: $${result.price?.toLocaleString()} | ADX 4H: ${result.adx4h?.toFixed(1)} | RSI 1H: ${result.rsi1h?.toFixed(1)}${rrInfo} | ${result.reason}`);
    if (silentAlert && result.signal) log("(señal detectada en chequeo inicial — alerta suprimida, se activará en el próximo ciclo automático)");

    if (result.signal && !silentAlert) {
      // 1. Resumen con Claude (opcional)
      const summary = await summarizeWithClaude(result);
      // 2. Guardar paper en disco
      const { id } = savePaper(result, summary);
      // 3. Notificar (antes del reinicio, para no retrasar la alerta)
      const body = [
        `📋 ${id}`,
        `Entrada: $${result.entry?.toLocaleString()}`,
        `SL:      $${result.sl?.toLocaleString()}  (BB inf 4H − 0.5×ATR / 2×ATR)`,
        `T1:      $${result.t1?.toLocaleString()}  (${result.t1Label})  R:R ${result.rrT1}`,
        `T2:      $${result.t2?.toLocaleString()}  (EMA 20 4H)  R:R ${result.rrT2}`,
        `ATR 4H:  $${result.atr4h?.toLocaleString()}`,
        summary,
      ].filter(Boolean).join("\n");
      await notify("BTC LONG Signal", body);

      // 4. Guardar papers anteriores → reiniciar (quita el popup) → dibujar → guardar
      if (await saveLayout()) {
        mcp.stop();
        await resetTV();
        if (!await tvIsRunning()) throw new Error("TradingView no volvió tras el reinicio");
        await mcp.start();
      } else {
        log("Sin guardado previo: no se reinicia, para no perder dibujos.", "WARN");
      }
      await drawLevels(mcp, result);
      if (!await saveLayout())
        desktopNotify("BTC Monitor", `El paper ${id} no se pudo guardar. Guarda con Ctrl+S.`);
    }

  } catch (err) {
    state.fails++;
    log(`Error en chequeo (${state.fails}/${MCP_RETRIES}): ${err.message}`, "ERROR");
    if (state.fails >= MCP_RETRIES) {
      log("Demasiados fallos — reiniciando TradingView y MCP...", "WARN");
      await saveLayout();   // último intento; si la app está colgada se reinicia igual
      mcp.stop();
      await resetTV();
      await mcp.start();
      state.fails = 0;
    }
  } finally {
    state.busy = false;
  }
}

function msUntilNextHour() {
  const now = new Date();
  const ms  = (60 - now.getMinutes()) * 60_000
              - now.getSeconds() * 1000
              - now.getMilliseconds()
              + 5_000;  // 5s de margen tras el cierre de vela
  return ms > 0 ? ms : ms + 3_600_000;
}

function nextHourLabel() {
  const next = new Date(Date.now() + msUntilNextHour());
  return next.toLocaleTimeString("es-MX", { timeZone: "America/Mexico_City", hour: "2-digit", minute: "2-digit" });
}

async function main() {
  log("=".repeat(60));
  log("BTC Long Monitor — iniciando");
  log(`Ventana de trading: ${TRADING_HOUR_START}:00-${TRADING_HOUR_END}:00 CDMX`);
  log(`Intervalo: ${CHECK_INTERVAL_MS / 60_000} min`);
  log("=".repeat(60));

  loadEnv();
  loadConfig();

  if (!await tvIsRunning()) await launchTV();
  if (!await tvIsRunning()) {
    log("No se pudo conectar a TradingView. Ábrelo manualmente.", "ERROR");
    process.exit(1);
  }

  const mcp   = new MCPClient(MCP_SERVER);
  const state = { fails: 0, busy: false };
  await mcp.start();

  await saveLayout();
  setInterval(() => { if (!state.busy) saveLayout(); }, AUTOSAVE_MS);

  // Chequeo inicial inmediato (solo estado, sin alertar aunque haya señal)
  log("--- Chequeo inicial de estado ---");
  await runCheck(mcp, state, { silentAlert: true });
  log("---------------------------------");

  // Esperar al próximo cierre de vela 1H (HH:00:05 para dar 5s de margen)
  const msToNextHour = msUntilNextHour();
  log(`Próximo chequeo automático en ${Math.round(msToNextHour / 60_000)} min (cierre de vela ${nextHourLabel()})...`);
  setTimeout(async () => {
    await runCheck(mcp, state);
    setInterval(() => runCheck(mcp, state), CHECK_INTERVAL_MS);
  }, msToNextHour);
}

main().catch(err => { log(err.message, "ERROR"); process.exit(1); });
