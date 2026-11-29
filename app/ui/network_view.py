"""Simplified Rear-Echelon Live Hardware Admin Console (Zero Imaginary Topology)."""

from __future__ import annotations

NETWORK_VIEW_HTML = r"""<!doctype html>
<html lang="uk">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Stealth Mesh · Тилова Адмін-Панель</title>
<style>
*{box-sizing:border-box}
:root{
  --bg:#070a0f;--panel:#0e141d;--panel2:#131c28;--border:#1f2e40;
  --accent:#38bdf8;--violet:#8b5cf6;--ok:#22c55e;--warn:#f59e0b;--err:#ef4444;
  --txt:#e8f0f8;--muted:#8fa3b8;
}
body{margin:0;background:var(--bg);color:var(--txt);font:14px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
header{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:12px;padding:13px 22px;background:var(--panel);border-bottom:1px solid var(--border)}
.brand{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
h1{margin:0;font-size:1.18rem;font-weight:700;color:var(--accent);letter-spacing:.01em}
.badge{display:inline-flex;align-items:center;gap:6px;padding:4px 10px;border-radius:999px;font-size:.78rem;font-weight:600;border:1px solid var(--border);background:var(--panel2)}
.badge.ok{border-color:rgba(34,197,94,.4);color:#4ade80;background:rgba(34,197,94,.08)}
.badge.locked{border-color:rgba(245,158,11,.4);color:#fbbf24;background:rgba(245,158,11,.08)}
.badge.err{border-color:rgba(239,68,68,.4);color:#f87171;background:rgba(239,68,68,.08)}
.hdr-actions{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
a.btn-link,button,select,input,textarea{font:inherit;padding:8px 12px;border-radius:9px;border:1px solid #2b3f56;background:#0a1018;color:var(--txt)}
a.btn-link{text-decoration:none;background:var(--panel2);font-weight:500}
button{cursor:pointer;background:#162231;font-weight:600;transition:all .15s}
button:hover{background:#1e3046;border-color:#3d5a7a}
button.primary{background:linear-gradient(135deg,#0284c7,#2563eb);border-color:#38bdf8;color:#fff}
button.primary:hover{filter:brightness(1.08)}
button.violet{background:linear-gradient(135deg,#6d28d9,#4f46e5);border-color:#8b5cf6;color:#fff}
button.danger{background:#451218;border-color:#dc2626;color:#fca5a5}
.wrap{max-width:1380px;margin:16px auto;padding:0 16px;display:grid;grid-template-columns:1fr 410px;gap:16px}
@media(max-width:1080px){.wrap{grid-template-columns:1fr}}
.card{background:var(--panel);border:1px solid var(--border);border-radius:14px;padding:16px;margin-bottom:16px}
.card h2{margin:0 0 10px;font-size:1.02rem;color:var(--accent);display:flex;justify-content:space-between;align-items:center;gap:8px}
.toolbar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;justify-content:space-between;margin-bottom:12px}
.kpi-row{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-bottom:12px}
@media(max-width:640px){.kpi-row{grid-template-columns:1fr 1fr}}
.kpi{background:var(--panel2);border:1px solid var(--border);border-radius:10px;padding:10px 12px}
.kpi .lbl{font-size:.74rem;color:var(--muted);text-transform:uppercase;letter-spacing:.04em}
.kpi .val{font-size:1.25rem;font-weight:700;margin-top:2px}
#map-box{position:relative;border:1px solid var(--border);border-radius:12px;overflow:hidden;background:radial-gradient(circle at 50% 50%,#101b29 0%,#06090e 100%)}
canvas{display:block;width:100%;height:430px}
.empty-overlay{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;padding:24px;background:rgba(7,10,15,.72);pointer-events:none}
.empty-overlay h3{margin:0 0 6px;color:var(--txt);font-size:1.05rem}
.empty-overlay p{margin:0;max-width:520px;color:var(--muted);font-size:.88rem}
.legend{display:flex;flex-wrap:wrap;gap:14px;margin-top:10px;font-size:.81rem;color:var(--muted)}
.dot{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:5px;vertical-align:middle}
table{width:100%;border-collapse:collapse;font-size:.85rem}
th,td{padding:9px 8px;border-bottom:1px solid #182433;text-align:left;vertical-align:middle}
th{color:var(--muted);font-weight:600;font-size:.76rem;text-transform:uppercase}
.pill{display:inline-block;padding:2px 8px;border-radius:6px;font-size:.75rem;font-weight:600}
.pill.ok{background:rgba(34,197,94,.14);color:#4ade80}
.pill.warn{background:rgba(245,158,11,.16);color:#fbbf24}
.pill.err{background:rgba(239,68,68,.16);color:#f87171}
.pill.idle{background:#182433;color:var(--muted)}
.hint{font-size:.81rem;color:var(--muted);margin:6px 0}
.field-grid{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:8px}
.share-box{background:#06090e;border:1px solid #2b3f56;border-radius:9px;padding:9px;margin-top:8px;font-family:ui-monospace,monospace;font-size:.76rem;word-break:break-all;color:#a5f3fc}
.toast{position:fixed;bottom:18px;right:18px;background:#132235;border:1px solid var(--accent);color:#fff;padding:10px 16px;border-radius:10px;font-size:.86rem;box-shadow:0 8px 24px rgba(0,0,0,.5);display:none;z-index:99}
.modal-bg{position:fixed;inset:0;background:rgba(0,0,0,.76);display:none;align-items:center;justify-content:center;z-index:90;padding:16px}
.modal{background:var(--panel);border:1px solid var(--border);border-radius:14px;max-width:440px;width:100%;padding:20px}
</style>
</head>
<body>
<header>
  <div class="brand">
    <h1 data-en="Stealth Mesh · Live Rear-Echelon Admin">Stealth Mesh · Тилова Адмін-Панель</h1>
    <span id="gw-badge" class="badge err">Шлюз: не підключено</span>
    <span id="quorum-badge" class="badge locked">🔒 Координати зашифровано (k-з-n)</span>
  </div>
  <div class="hdr-actions">
    <button id="btn-auth" type="button" data-en="🔑 Server Token">🔑 Токен сервера</button>
    <a class="btn-link" href="/" data-en="Fighter Messenger →">Клієнтський месенджер →</a>
    <button id="lang-btn" type="button">EN</button>
  </div>
</header>

<div class="wrap">
  <div>
    <section class="card">
      <div class="toolbar">
        <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
          <button class="primary" id="btn-probe" data-en="📡 Send LPI Stealth Probe">📡 Тихий LPI-опит нод</button>
          <select id="probe-sector" title="Sector filter">
            <option value="all" data-en="All Sectors">Усі сектори</option>
            <option value="sector-north">sector-north</option>
            <option value="sector-east">sector-east</option>
            <option value="sector-south">sector-south</option>
          </select>
          <span id="probe-status" class="hint"></span>
        </div>
        <button id="btn-clear-stale" data-en="Clear Transient Logs">Очистити тимчасові</button>
      </div>

      <div class="kpi-row">
        <div class="kpi">
          <div class="lbl" data-en="Discovered Nodes">Виявлені ноди</div>
          <div class="val" id="kpi-total">0</div>
        </div>
        <div class="kpi">
          <div class="lbl" data-en="Alive / Responding">На зв'язку</div>
          <div class="val" style="color:#4ade80" id="kpi-alive">0</div>
        </div>
        <div class="kpi">
          <div class="lbl" data-en="Low Battery / Warn">Увага (АКБ/t°)</div>
          <div class="val" style="color:#fbbf24" id="kpi-warn">0</div>
        </div>
        <div class="kpi">
          <div class="lbl" data-en="Silent / Replace">Мовчать (Заміна)</div>
          <div class="val" style="color:#f87171" id="kpi-silent">0</div>
        </div>
      </div>

      <div id="map-box">
        <canvas id="live-canvas" width="900" height="430"></canvas>
        <div class="empty-overlay" id="empty-state">
          <h3 data-en="Zero Physical Nodes Discovered Yet">Немає виявлених фізичних підключень</h3>
          <p data-en="Imaginary nodes are disabled. Connect a rear-echelon ESP32-C3 LoRa gateway via USB-C or run app.gateway_agent to see real live radio links.">Уявні вузли повністю вимкнено. Підключіть тилову шлюзову ноду ESP32-C3 по кабелю USB-C або запустіть агент шлюзу, щоб бачити виключно реальні радіоз'єднання.</p>
        </div>
      </div>

      <div class="legend">
        <span><i class="dot" style="background:#38bdf8"></i><span data-en="Rear Gateway (USB/HTTPS)">Тиловий шлюз</span></span>
        <span><i class="dot" style="background:#22c55e"></i><span data-en="Live Relay / Verified LPI ACK">Активна нода (підтверджено)</span></span>
        <span><i class="dot" style="background:#f59e0b"></i><span data-en="Low Battery / Awaiting Jitter">Низький заряд / очікування відповіді</span></span>
        <span><i class="dot" style="background:#ef4444"></i><span data-en="Silent / Needs Replacement">Не відповідає (виїзд техніків)</span></span>
        <span id="map-mode-label" style="margin-left:auto;color:#38bdf8;font-weight:600"></span>
      </div>
      <p class="hint" data-en="LPI Probe note: sends a 12-byte AES-256-GCM frame over key-derived FHSS invisible to fighters; nodes reply at reduced TX power (+5 dBm when strong) with 0.65–5.2 s randomized anti-correlation jitter.">
        Примітка LPI-опиту: надсилає 12-байтний AES-256-GCM імпульс по FHSS, повністю невидимий у чаті бійців; ретранслятори відповідають на зниженій потужності (+5 дБм при близькому лінку) з рандомізованою затримкою 0.65–5.2 с проти радіопеленгації.
      </p>
    </section>

    <section class="card">
      <h2>
        <span data-en="Discovered Hardware Nodes & Technician Dispatch">Реальні виявлені ноди та стан для техніків</span>
      </h2>
      <div style="overflow-x:auto">
        <table>
          <thead>
            <tr>
              <th data-en="Node / Role">Нода / Роль</th>
              <th data-en="Sector">Сектор</th>
              <th data-en="Health / Probe">Стан / LPI-опит</th>
              <th data-en="Battery / Temp">АКБ / Темп</th>
              <th data-en="RF Link">Радіоканал</th>
              <th data-en="Coordinates (k-of-n)">Координати (k-з-n)</th>
            </tr>
          </thead>
          <tbody id="nodes-tbody">
            <tr><td colspan="6" style="color:var(--muted);text-align:center;padding:18px" data-en="No live hardware nodes reported yet.">Поки немає даних від фізичних нод.</td></tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>

  <aside>
    <section class="card">
      <h2>
        <span data-en="🔐 Multi-Admin Quorum (k-of-n)">🔐 Розподілений доступ (k-з-n Шаміра)</span>
      </h2>
      <p class="hint" data-en="One officer alone CANNOT view or leak network coordinates. Unlocking locations requires k independent key shares.">
        Одна людина фізично НЕ МОЖЕ здати чи переглянути локації мережі. Координати зашифровані AES-256-GCM і розкриваються в RAM лише за кворуму <b>k з n</b> офіцерів для обраного сектору.
      </p>

      <div id="quorum-unlocked-bar" style="display:none;margin:10px 0;padding:10px;border-radius:9px;background:rgba(34,197,94,.1);border:1px solid rgba(34,197,94,.35)">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px">
          <span id="quorum-timer-txt" style="color:#4ade80;font-weight:600;font-size:.84rem">Розблоковано</span>
          <button class="danger" id="btn-lock-vault" style="padding:5px 10px;font-size:.78rem" data-en="🔒 Lock Now">🔒 Заблокувати RAM</button>
        </div>
      </div>

      <details style="margin-top:8px" open>
        <summary style="cursor:pointer;font-weight:600;color:#c4b5fd" data-en="Unlock Sector Coordinates (Enter k Shares)">Ввести частки ключів для розблокування</summary>
        <textarea id="unlock-shares" rows="3" style="width:100%;margin-top:8px;font-family:ui-monospace,monospace;font-size:.76rem" placeholder="SMQ1-2of3-1-...&#10;SMQ1-2of3-2-..."></textarea>
        <div class="field-grid">
          <input id="unlock-sector" value="all" placeholder="all або sector-north">
          <button class="violet" id="btn-unlock" data-en="Unlock Quorum">Розблокувати</button>
        </div>
      </details>

      <details style="margin-top:12px">
        <summary style="cursor:pointer;font-weight:600;color:var(--muted)" data-en="Initialize New k-of-n Officer Quorum">Первинна генерація ключів кворуму (k-з-n)</summary>
        <div class="field-grid">
          <label><span class="hint" data-en="Threshold (k)">Поріг (k)</span><br><input id="init-k" type="number" min="2" max="10" value="2" style="width:100%"></label>
          <label><span class="hint" data-en="Officers (n)">Всього часток (n)</span><br><input id="init-n" type="number" min="2" max="10" value="3" style="width:100%"></label>
        </div>
        <button id="btn-init-quorum" style="width:100%;margin-top:8px" data-en="Generate Officer Shares & Seal Vault">Згенерувати частки для офіцерів</button>
        <div id="generated-shares-wrap" style="display:none;margin-top:8px">
          <div class="hint" style="color:#fbbf24" data-en="Distribute 1 share per officer now! Never store all shares together:">Роздайте по 1 частці різним відповідальним особам (більше не показуються):</div>
          <div id="generated-shares-list"></div>
        </div>
      </details>
    </section>

    <section class="card">
      <h2 data-en="📍 Bind Encrypted Node Coordinates">📍 Прив'язка координат ноди (у сховище)</h2>
      <p class="hint" data-en="Requires unlocked quorum. Coordinates are immediately sealed with sector-derived AES-256-GCM.">
        Доступно лише при відкритому кворумі. Координати одразу шифруються ключем відповідного сектору.
      </p>
      <div class="field-grid">
        <input id="loc-node" placeholder="ID / Позивний (напр. Relay-01)">
        <input id="loc-sector" value="sector-north" placeholder="Сектор (sector-north)">
      </div>
      <div class="field-grid">
        <input id="loc-lat" type="number" step="0.000001" placeholder="Широта (49.8419)">
        <input id="loc-lon" type="number" step="0.000001" placeholder="Довгота (24.0315)">
      </div>
      <input id="loc-label" style="width:100%;margin-top:8px" placeholder="Орієнтир для техніків (напр. Лісосмуга Б-4, дуб)">
      <button class="primary" id="btn-save-loc" style="width:100%;margin-top:8px" data-en="Encrypt & Save Node Location">Зашифрувати та зберегти локацію</button>
    </section>

    <section class="card">
      <h2 data-en="🔌 Local Rear Gateway (USB-C)">🔌 Локальний тиловий шлюз (USB-C)</h2>
      <p class="hint" data-en="If this server has a physical ESP32-C3 gateway plugged in directly via USB-C:">
        Якщо шлюзова плата ESP32-C3 підключена по USB-C прямо до цієї машини:
      </p>
      <div class="field-grid">
        <input id="hw-port" placeholder="/dev/ttyACM0">
        <button id="btn-hw-connect" data-en="Bind USB">Підключити USB</button>
      </div>
      <div class="field-grid">
        <input id="hw-secret" type="password" placeholder="Код групи / ключ RAM (>=8 симв.)">
        <button id="btn-hw-secret" data-en="Provision Key">Ключ у RAM</button>
      </div>
    </section>
  </aside>
</div>

<div class="modal-bg" id="auth-modal">
  <div class="modal">
    <h2 style="margin:0 0 8px;color:var(--accent)" data-en="Admin Server Token Required">Авторизація на Адмін-Сервері</h2>
    <p class="hint" data-en="Enter STEALTH_MESH_ADMIN_TOKEN configured on the server (kept strictly in tab sessionStorage).">
      Введіть серверний токен <code>STEALTH_MESH_ADMIN_TOKEN</code> (зберігається лише в оперативній вкладці браузера):
    </p>
    <input id="inp-admin-token" type="password" style="width:100%;margin:10px 0" placeholder="Вставте X-Admin-Token...">
    <div style="display:flex;gap:8px;justify-content:flex-end">
      <button id="btn-auth-cancel" data-en="Close">Закрити</button>
      <button class="primary" id="btn-auth-save" data-en="Authorize">Увійти</button>
    </div>
  </div>
</div>

<div class="toast" id="toast"></div>

<script>
(() => {
  let lang = 'uk';
  let liveState = { nodes: [], links: [], summary: {}, probe: {}, quorum: {}, hardware: {} };
  let adminToken = '';
  try { adminToken = sessionStorage.getItem('sm_admin_token') || ''; } catch (_) {}

  const $ = id => document.getElementById(id);
  const canvas = $('live-canvas');
  const ctx = canvas.getContext('2d');

  function toast(msg) {
    const t = $('toast');
    t.textContent = msg;
    t.style.display = 'block';
    clearTimeout(toast._tm);
    toast._tm = setTimeout(() => { t.style.display = 'none'; }, 3600);
  }

  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;')
      .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  async function api(path, body = null) {
    const headers = {};
    if (adminToken) headers['X-Admin-Token'] = adminToken;
    const opts = { method: body ? 'POST' : 'GET', headers };
    if (body) {
      headers['Content-Type'] = 'application/json';
      opts.body = JSON.stringify(body);
    }
    const res = await fetch(path, opts);
    if (res.status === 401) {
      $('auth-modal').style.display = 'flex';
      throw new Error(lang === 'en' ? 'Admin token required (401)' : 'Потрібен токен адміністратора (401)');
    }
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || ('HTTP ' + res.status));
    return data;
  }

  function renderHeaderAndKpi() {
    const hw = liveState.hardware || {};
    const q = liveState.quorum || {};
    const s = liveState.summary || {};
    const p = liveState.probe || {};

    $('kpi-total').textContent = s.total_nodes || 0;
    $('kpi-alive').textContent = s.alive_nodes || 0;
    $('kpi-warn').textContent = s.warning_nodes || 0;
    $('kpi-silent').textContent = s.silent_nodes || 0;

    const gwBadge = $('gw-badge');
    const remoteGws = (liveState.nodes || []).filter(n => n.role === 'gateway' && n.available);
    if (hw.connected) {
      gwBadge.className = 'badge ok';
      gwBadge.textContent = (lang === 'en' ? 'USB Gateway: ' : 'USB-Шлюз: ') + (hw.gateway_node_id || 'OK');
    } else if (remoteGws.length > 0) {
      gwBadge.className = 'badge ok';
      gwBadge.textContent = (lang === 'en' ? 'Remote Gateways: ' : 'Тилові шлюзи: ') + remoteGws.length;
    } else {
      gwBadge.className = 'badge err';
      gwBadge.textContent = lang === 'en' ? 'Gateway: awaiting connection' : 'Шлюз: очікування підключення';
    }

    const qBadge = $('quorum-badge');
    const qBar = $('quorum-unlocked-bar');
    if (!q.initialized) {
      qBadge.className = 'badge err';
      qBadge.textContent = lang === 'en' ? 'Quorum: Not initialized' : 'Кворум k-з-n: не ініціалізовано';
      qBar.style.display = 'none';
    } else if (q.unlocked) {
      qBadge.className = 'badge ok';
      qBadge.textContent = `🔓 ${q.threshold}/${q.total_shares} (${q.unlocked_scope}) · ${q.unlock_remaining_sec}s`;
      qBar.style.display = 'block';
      $('quorum-timer-txt').textContent = (lang === 'en'
        ? `Unlocked (${q.unlocked_scope}): ${q.unlock_remaining_sec}s left`
        : `Розблоковано (${q.unlocked_scope}): залишилось ${q.unlock_remaining_sec} с`);
    } else {
      qBadge.className = 'badge locked';
      qBadge.textContent = lang === 'en'
        ? `🔒 Coordinates Locked (${q.threshold}-of-${q.total_shares} Shamir)`
        : `🔒 Координати зашифровано (${q.threshold}-з-${q.total_shares} Шаміра)`;
      qBar.style.display = 'none';
    }

    if (p.active_nonce) {
      $('probe-status').textContent = p.awaiting_jitter
        ? (lang === 'en' ? `LPI #${p.active_nonce}: awaiting jittered ACKs (${p.elapsed_sec}s)...` : `LPI #${p.active_nonce}: збір десинхронізованих відповідей (${p.elapsed_sec} с)...`)
        : (lang === 'en' ? `Last LPI #${p.active_nonce} (${p.elapsed_sec}s ago)` : `Останній LPI #${p.active_nonce} (${p.elapsed_sec} с тому)`);
    } else {
      $('probe-status').textContent = '';
    }
  }

  function computeNodePositions(nodes) {
    const W = canvas.width, H = canvas.height;
    const pos = {};
    const unlockedGeo = nodes.filter(n => n.coords_unlocked && typeof n.lat === 'number' && typeof n.lon === 'number');

    if (unlockedGeo.length >= 1) {
      $('map-mode-label').textContent = lang === 'en' ? '📍 Mode: Decrypted Sector GPS Grid' : '📍 Режим: Розшифрована GPS-сітка сектору';
      let minLat = Infinity, maxLat = -Infinity, minLon = Infinity, maxLon = -Infinity;
      for (const n of unlockedGeo) {
        if (n.lat < minLat) minLat = n.lat;
        if (n.lat > maxLat) maxLat = n.lat;
        if (n.lon < minLon) minLon = n.lon;
        if (n.lon > maxLon) maxLon = n.lon;
      }
      const dLat = Math.max(0.002, maxLat - minLat);
      const dLon = Math.max(0.002, maxLon - minLon);
      for (const n of unlockedGeo) {
        const nx = unlockedGeo.length === 1 ? 0.5 : (n.lon - minLon) / dLon;
        const ny = unlockedGeo.length === 1 ? 0.5 : 1.0 - (n.lat - minLat) / dLat;
        pos[n.node_id] = { x: 110 + nx * (W - 220), y: 75 + ny * (H - 150), geo: true };
      }
      // Place any nodes without GPS neatly along the left margin
      let unmappedIdx = 0;
      for (const n of nodes) {
        if (!pos[n.node_id]) {
          pos[n.node_id] = { x: 65, y: 70 + (unmappedIdx++ * 64) % (H - 120), geo: false };
        }
      }
      return pos;
    }

    $('map-mode-label').textContent = lang === 'en'
      ? '🕸 Mode: Logical RF Graph (Physical Locations Hidden)'
      : '🕸 Режим: Логічний радіограф (фізичні локації приховано)';

    const gateways = nodes.filter(n => n.role === 'gateway');
    const relays = nodes.filter(n => n.role !== 'gateway');
    if (gateways.length === 0) {
      relays.forEach((n, idx) => {
        const ang = (2 * Math.PI * idx) / Math.max(1, relays.length);
        pos[n.node_id] = { x: W / 2 + Math.cos(ang) * 135, y: H / 2 + Math.sin(ang) * 120, geo: false };
      });
      return pos;
    }

    gateways.forEach((gw, i) => {
      const gx = gateways.length === 1 ? W / 2 : (180 + (i * (W - 360)) / Math.max(1, gateways.length - 1));
      pos[gw.node_id] = { x: gx, y: H / 2, geo: false };
    });

    relays.forEach((n, idx) => {
      const anchor = pos[n.gateway_id] || { x: W / 2, y: H / 2 };
      const hopRing = Math.min(3, Math.max(1, n.hops || 1));
      const radius = 85 + (hopRing - 1) * 58;
      const ang = -Math.PI / 2 + (2 * Math.PI * idx) / Math.max(1, relays.length);
      pos[n.node_id] = {
        x: Math.max(55, Math.min(W - 55, anchor.x + Math.cos(ang) * radius)),
        y: Math.max(50, Math.min(H - 50, anchor.y + Math.sin(ang) * radius)),
        geo: false
      };
    });
    return pos;
  }

  function drawLiveMap() {
    const nodes = liveState.nodes || [];
    const links = liveState.links || [];
    $('empty-state').style.display = nodes.length === 0 ? 'flex' : 'none';

    ctx.clearRect(0, 0, canvas.width, canvas.height);

    // Subtle tactical coordinate grid
    ctx.strokeStyle = 'rgba(56,189,248,0.06)';
    ctx.lineWidth = 1;
    for (let x = 0; x < canvas.width; x += 60) {
      ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, canvas.height); ctx.stroke();
    }
    for (let y = 0; y < canvas.height; y += 60) {
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(canvas.width, y); ctx.stroke();
    }
    if (nodes.length === 0) return;

    const pos = computeNodePositions(nodes);

    // Draw real observed RF links
    for (const lnk of links) {
      const a = pos[lnk.source], b = pos[lnk.target];
      if (!a || !b) continue;
      ctx.save();
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.lineTo(b.x, b.y);
      ctx.strokeStyle = lnk.active ? 'rgba(56,189,248,0.65)' : 'rgba(143,163,184,0.28)';
      ctx.lineWidth = lnk.active ? 2.2 : 1.2;
      if ((lnk.hops || 1) > 1) ctx.setLineDash([6, 4]);
      ctx.stroke();

      const mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2;
      ctx.fillStyle = 'rgba(7,10,15,0.82)';
      ctx.fillRect(mx - 42, my - 10, 84, 18);
      ctx.fillStyle = '#bae6fd';
      ctx.font = '11px ui-monospace, monospace';
      ctx.textAlign = 'center';
      ctx.fillText(`${lnk.rssi_dbm}dBm · ${lnk.hops}h`, mx, my + 3);
      ctx.restore();
    }

    // Draw real physical nodes
    for (const n of nodes) {
      const p = pos[n.node_id];
      if (!p) continue;
      let color = '#22c55e';
      if (n.role === 'gateway') color = '#38bdf8';
      else if (n.status === 'offline_replace' || n.probe_state === 'probe_silent') color = '#ef4444';
      else if (n.status === 'low_battery' || n.status === 'thermal_warning' || n.probe_state === 'awaiting_jitter') color = '#f59e0b';

      ctx.save();
      ctx.beginPath();
      ctx.arc(p.x, p.y, n.role === 'gateway' ? 18 : 14, 0, Math.PI * 2);
      ctx.fillStyle = 'rgba(14,20,29,0.95)';
      ctx.fill();
      ctx.lineWidth = 3;
      ctx.strokeStyle = color;
      ctx.stroke();

      ctx.fillStyle = '#fff';
      ctx.font = 'bold 11px system-ui, sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText(n.role === 'gateway' ? 'GW' : (n.battery_mv > 0 ? `${n.battery_pct}%` : 'RF'), p.x, p.y + 4);

      ctx.fillStyle = '#e8f0f8';
      ctx.font = '600 12px system-ui, sans-serif';
      ctx.fillText(n.node_id, p.x, p.y + 30);

      if (n.coords_unlocked && typeof n.lat === 'number') {
        ctx.fillStyle = '#86efac';
        ctx.font = '10px ui-monospace, monospace';
        ctx.fillText(`${n.lat.toFixed(4)}, ${n.lon.toFixed(4)}`, p.x, p.y + 43);
      }
      ctx.restore();
    }
  }

  function renderTable() {
    const nodes = liveState.nodes || [];
    const tb = $('nodes-tbody');
    if (nodes.length === 0) {
      tb.innerHTML = `<tr><td colspan="6" style="color:var(--muted);text-align:center;padding:18px">${
        lang === 'en' ? 'No live hardware nodes reported yet.' : 'Поки немає даних від фізичних нод.'
      }</td></tr>`;
      return;
    }

    tb.innerHTML = nodes.map(n => {
      let pillCls = 'ok', stLabel = lang === 'en' ? n.action_en : n.action_uk;
      if (n.status === 'offline_replace' || n.probe_state === 'probe_silent') pillCls = 'err';
      else if (n.status === 'low_battery' || n.status === 'thermal_warning' || n.probe_state === 'awaiting_jitter') pillCls = 'warn';

      let probeNote = '';
      if (n.probe_state === 'verified_alive') {
        probeNote = `<div class="hint" style="color:#4ade80;margin:2px 0 0">✓ LPI ACK${n.last_probe_rtt_ms ? ' (' + n.last_probe_rtt_ms + ' ms)' : ''}</div>`;
      } else if (n.probe_state === 'awaiting_jitter') {
        probeNote = `<div class="hint" style="color:#fbbf24;margin:2px 0 0">⏳ Очікування LPI-відповіді...</div>`;
      } else if (n.probe_state === 'probe_silent') {
        probeNote = `<div class="hint" style="color:#f87171;margin:2px 0 0">✗ Не відповіла на LPI-опит</div>`;
      }

      const battTxt = n.battery_mv > 0
        ? `${n.battery_pct}% (${n.voltage_v} V) · ${n.temp_c}°C`
        : `USB / ${n.temp_c}°C`;

      const rfTxt = n.role === 'gateway'
        ? `Controller (relayed: ${n.relay_count})`
        : (n.ever_seen ? `${n.rssi_dbm} dBm · SNR ${n.snr_db} · ${n.hops} hop` : 'Не виходила в ефір');

      let locHtml = `<span class="pill idle">Не задано</span>`;
      if (n.coords_unlocked && typeof n.lat === 'number') {
        locHtml = `<div style="font-family:ui-monospace,monospace;color:#86efac">${n.lat.toFixed(5)}, ${n.lon.toFixed(5)}</div>` +
                  (n.label ? `<div class="hint" style="margin:0">${esc(n.label)}</div>` : '');
      } else if (n.has_encrypted_location) {
        locHtml = `<span class="pill warn">🔒 Зашифровано (${esc(n.sector_id)})</span>`;
      }

      return `<tr>
        <td><b>${esc(n.node_id)}</b><div class="hint" style="margin:0">${n.role === 'gateway' ? 'Тиловий шлюз' : 'Ретранслятор / вузол'}</div></td>
        <td><code>${esc(n.sector_id)}</code></td>
        <td><span class="pill ${pillCls}">${esc(stLabel)}</span>${probeNote}</td>
        <td>${esc(battTxt)}</td>
        <td>${esc(rfTxt)}</td>
        <td>${locHtml}</td>
      </tr>`;
    }).join('');
  }

  async function refresh() {
    try {
      liveState = await api('/api/admin/live');
      renderHeaderAndKpi();
      drawLiveMap();
      renderTable();
    } catch (_) {}
  }

  $('btn-probe').onclick = async () => {
    try {
      const sec = $('probe-sector').value;
      const res = await api('/api/admin/probe', { sector_id: sec });
      liveState = res.live || liveState;
      renderHeaderAndKpi();
      drawLiveMap();
      renderTable();
      if (res.local_usb_dispatched) {
        toast(lang === 'en'
          ? `LPI Stealth Probe #${res.probe_nonce} transmitted via USB gateway!`
          : `Тихий LPI-імпульс #${res.probe_nonce} відправлено в ефір через USB-шлюз!`);
      } else {
        toast(lang === 'en'
          ? `LPI Probe #${res.probe_nonce} queued for sector gateways (no local USB node attached)`
          : `LPI-імпульс #${res.probe_nonce} поставлено в чергу для шлюзів (локальна USB-нода не підключена)`);
      }
    } catch (e) { toast(e.message); }
  };

  $('btn-init-quorum').onclick = async () => {
    try {
      const k = parseInt($('init-k').value, 10) || 2;
      const n = parseInt($('init-n').value, 10) || 3;
      const res = await api('/api/admin/quorum/init', { threshold: k, total_shares: n, keep_unlocked_sec: 900 });
      const wrap = $('generated-shares-wrap');
      const list = $('generated-shares-list');
      list.innerHTML = (res.shares || []).map((sh, i) =>
        `<div class="share-box"><div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px"><b>Офіцер #${i + 1}:</b><button type="button" class="copy-share-btn" data-share="${esc(sh)}" style="padding:2px 8px;font-size:.72rem">📋 Копіювати</button></div>${esc(sh)}</div>`
      ).join('');
      list.querySelectorAll('.copy-share-btn').forEach(btn => {
        btn.onclick = () => {
          const val = btn.getAttribute('data-share') || '';
          if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(val).then(() => toast('Частку скопійовано в буфер обміну'));
          } else {
            $('unlock-shares').value += ($('unlock-shares').value ? '\n' : '') + val;
            toast('Частку додано в поле розблокування');
          }
        };
      });
      wrap.style.display = 'block';
      toast(`Згенеровано кворум ${k}-з-${n} (тимчасово відкрито на 15 хв). Роздайте частки різним особам!`);
      refresh();
    } catch (e) { toast(e.message); }
  };

  $('btn-unlock').onclick = async () => {
    try {
      const raw = $('unlock-shares').value.split(/[\r\n,]+/).map(s => s.trim()).filter(Boolean);
      if (raw.length === 0) {
        toast(lang === 'en' ? 'Paste at least k share tokens first' : 'Спочатку вставте частки ключів SMQ1-... (або згенеруйте кворум нижче)');
        return;
      }
      const sec = $('unlock-sector').value.trim() || 'all';
      await api('/api/admin/quorum/unlock', { shares: raw, sector_id: sec, ttl_sec: 900 });
      $('unlock-shares').value = '';
      toast(lang === 'en' ? 'Quorum verified — coordinates unlocked in RAM' : 'Кворум підтверджено — координати розшифровано в RAM на 15 хв');
      refresh();
    } catch (e) { toast(e.message); }
  };

  $('btn-lock-vault').onclick = async () => {
    try {
      await api('/api/admin/quorum/lock', {});
      toast(lang === 'en' ? 'Coordinates zeroized from RAM' : 'Ключі стерто з RAM — координати заблоковано');
      refresh();
    } catch (e) { toast(e.message); }
  };

  $('btn-save-loc').onclick = async () => {
    try {
      const node_id = $('loc-node').value.trim();
      const sector_id = $('loc-sector').value.trim() || 'sector-default';
      const lat = parseFloat($('loc-lat').value);
      const lon = parseFloat($('loc-lon').value);
      const label = $('loc-label').value.trim();
      if (!node_id || Number.isNaN(lat) || Number.isNaN(lon)) {
        toast(lang === 'en' ? 'Enter node ID, latitude, and longitude' : 'Вкажіть ID ноди, широту та довготу');
        return;
      }
      await api('/api/admin/node/location', { node_id, sector_id, lat, lon, label });
      $('loc-node').value = '';
      $('loc-label').value = '';
      toast(`Локацію ${node_id} зашифровано у секторі ${sector_id}`);
      refresh();
    } catch (e) { toast(e.message); }
  };

  $('btn-hw-connect').onclick = async () => {
    try {
      const port = $('hw-port').value.trim();
      const res = await api('/api/hardware/connect', { serial_port: port });
      toast(res.connected
        ? `USB-шлюз підключено (${res.serial_port || res.gateway_node_id})`
        : 'Порт збережено, але фізичну плату ESP32-C3 на USB наразі не виявлено');
      refresh();
    } catch (e) { toast(e.message); }
  };

  $('btn-hw-secret').onclick = async () => {
    try {
      const sec = $('hw-secret').value.trim();
      if (sec.length < 8) {
        toast('Ключ / код групи має містити щонайменше 8 символів');
        return;
      }
      const res = await api('/api/hardware/secret', { secret: sec });
      $('hw-secret').value = '';
      toast(res.provisioned ? 'Ключ записано в RAM шлюзу!' : 'Ключ збережено в очікуванні підключення USB-шлюзу');
      refresh();
    } catch (e) { toast(e.message); }
  };

  $('btn-clear-stale').onclick = async () => {
    try {
      await api('/api/admin/clear', {});
      toast(lang === 'en' ? 'Transient list cleared' : 'Тимчасові записи очищено');
      refresh();
    } catch (e) { toast(e.message); }
  };

  $('btn-auth').onclick = () => {
    $('inp-admin-token').value = adminToken;
    $('auth-modal').style.display = 'flex';
  };
  $('btn-auth-cancel').onclick = () => { $('auth-modal').style.display = 'none'; };
  $('btn-auth-save').onclick = () => {
    adminToken = $('inp-admin-token').value.trim();
    try { sessionStorage.setItem('sm_admin_token', adminToken); } catch (_) {}
    $('auth-modal').style.display = 'none';
    refresh();
  };

  $('lang-btn').onclick = () => {
    lang = lang === 'uk' ? 'en' : 'uk';
    $('lang-btn').textContent = lang === 'uk' ? 'EN' : 'UA';
    document.querySelectorAll('[data-en]').forEach(el => {
      if (!el.dataset.uk) el.dataset.uk = el.textContent;
      el.textContent = lang === 'en' ? el.dataset.en : el.dataset.uk;
    });
    renderHeaderAndKpi();
    drawLiveMap();
    renderTable();
  };

  refresh();
  setInterval(refresh, 2500);
})();
</script>
</body>
</html>
"""
