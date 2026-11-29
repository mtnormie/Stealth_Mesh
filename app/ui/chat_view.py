"""Unified Telegram/Signal-style Messenger UI for both Desktop Localhost and Android USB-C OTG APK."""

from __future__ import annotations

CHAT_VIEW_HTML: str = r"""<!DOCTYPE html>
<html lang="uk">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no,viewport-fit=cover">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="StealthMesh">
<meta name="theme-color" content="#080a0f">
<link rel="manifest" href="/manifest.json">
<link rel="icon" href="/icon.svg" type="image/svg+xml">
<title>Stealth Mesh</title>
<style>
:root {
  --bg-deep: #080a0f;
  --bg-panel: #0e1118;
  --bg-elevated: #151a26;
  --bg-hover: #1c2233;
  --bg-active: #212940;
  --border: rgba(125, 211, 252, 0.12);
  --ice: #7dd3fc;
  --ice-bright: #38bdf8;
  --violet: #7c3aed;
  --ok: #34d399;
  --warn: #f59e0b;
  --danger: #ef4444;
  --text: #f1f5f9;
  --muted: #8b95a8;
  --bubble-in: #181d2b;
  --bubble-out: linear-gradient(135deg, #6d28d9 0%, #4f46e5 55%, #0284c7 100%);
}
* { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
::-webkit-scrollbar { width: 6px; height: 6px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: rgba(125, 211, 252, 0.16); border-radius: 999px; }
html, body {
  height: 100%; margin: 0; padding: 0; background: var(--bg-deep); color: var(--text);
  font: 15px/1.42 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, system-ui, sans-serif;
  overflow: hidden;
}
.toast-banner {
  position: fixed; top: 12px; left: 50%; transform: translateX(-50%) translateY(-140%);
  z-index: 150; max-width: 92vw; width: 420px; padding: 11px 15px; border-radius: 12px;
  background: #171d2d; border: 1px solid var(--ice-bright); color: var(--text);
  font-size: 13px; font-weight: 600; line-height: 1.35; box-shadow: 0 12px 30px rgba(0,0,0,0.65);
  transition: transform 0.22s ease; cursor: pointer;
}
.toast-banner.show { transform: translateX(-50%) translateY(0); }
.toast-banner.ok { border-color: var(--ok); }
.toast-banner.warn { border-color: var(--warn); }

.app {
  display: grid; grid-template-columns: 350px 1fr; height: 100vh; height: 100dvh;
  max-width: 1440px; margin: 0 auto; background: var(--bg-panel);
  padding-top: env(safe-area-inset-top); padding-bottom: env(safe-area-inset-bottom);
}
@media (max-width: 780px) {
  .app { grid-template-columns: 1fr; }
  .app.chat-open .sidebar { display: none; }
  .app:not(.chat-open) .chat-pane { display: none; }
}

/* Sidebar */
.sidebar {
  display: flex; flex-direction: column; border-right: 1px solid var(--border);
  background: var(--bg-panel); height: 100%; min-height: 0;
}
.side-header {
  display: flex; align-items: center; justify-content: space-between;
  padding: 0 14px; height: 60px; border-bottom: 1px solid var(--border); gap: 8px; flex-shrink: 0;
}
.user-pill {
  display: flex; align-items: center; gap: 10px; cursor: pointer;
  padding: 4px 6px; border-radius: 12px; transition: background 0.15s; min-width: 0; flex: 1;
}
.user-pill:hover { background: var(--bg-hover); }
.avatar {
  width: 40px; height: 40px; border-radius: 50%;
  background: linear-gradient(135deg, var(--violet), var(--ice-bright));
  display: flex; align-items: center; justify-content: center;
  font-weight: 700; color: #fff; font-size: 0.96rem; flex-shrink: 0; user-select: none;
  box-shadow: 0 2px 10px rgba(124, 58, 237, 0.28);
}
.avatar.sm { width: 35px; height: 35px; font-size: 0.85rem; }
.side-actions { display: flex; gap: 5px; align-items: center; flex-shrink: 0; }
.icon-btn {
  background: var(--bg-elevated); border: 1px solid var(--border); color: var(--text);
  height: 34px; padding: 0 10px; border-radius: 10px; cursor: pointer;
  font: 600 0.78rem inherit; display: inline-flex; align-items: center; justify-content: center;
  gap: 4px; white-space: nowrap; transition: all 0.15s;
}
.icon-btn:hover { background: var(--bg-hover); border-color: rgba(125, 211, 252, 0.3); }
.icon-btn:active { transform: scale(0.96); }
.icon-btn.primary {
  background: var(--bubble-out); border-color: transparent; color: #fff;
}
.icon-btn.danger {
  border-color: rgba(239, 68, 68, 0.45); color: #fca5a5;
}

.usb-bar {
  padding: 9px 14px; border-bottom: 1px solid var(--border); background: rgba(8, 10, 15, 0.45);
  display: flex; flex-direction: column; gap: 6px; flex-shrink: 0;
}
.usb-btn {
  width: 100%; padding: 9px 12px; border-radius: 11px; font: 700 0.78rem inherit;
  border: none; background: var(--bubble-out); color: #fff; cursor: pointer;
  display: flex; align-items: center; justify-content: center; gap: 6px;
  box-shadow: 0 2px 10px rgba(124, 58, 237, 0.25);
}
.usb-btn:active { transform: scale(0.98); }
.usb-btn.connected {
  background: rgba(52, 211, 153, 0.12); border: 1px solid var(--ok); color: var(--ok);
  box-shadow: none; font-weight: 600;
}
.stealth-meta {
  display: flex; justify-content: space-between; align-items: center;
  font-size: 0.71rem; color: var(--muted);
}

.group-toolbar {
  display: grid; grid-template-columns: 1fr 1fr; gap: 8px; padding: 10px 14px 6px; flex-shrink: 0;
}
.group-toolbar button {
  height: 38px; border-radius: 11px; font-size: 0.82rem; width: 100%;
}

.search-box {
  padding: 6px 14px 10px; border-bottom: 1px solid var(--border); flex-shrink: 0;
}
.search-box input {
  width: 100%; height: 36px; background: var(--bg-elevated); border: 1px solid var(--border);
  color: var(--text); padding: 0 14px; border-radius: 18px; font: inherit; font-size: 0.86rem; outline: none;
}
.search-box input:focus { border-color: var(--ice-bright); }

.chat-list { flex: 1; overflow-y: auto; }
.chat-item {
  display: flex; align-items: center; gap: 12px; padding: 12px 14px; cursor: pointer;
  border-bottom: 1px solid rgba(255, 255, 255, 0.03); transition: background 0.12s;
}
.chat-item:hover { background: var(--bg-hover); }
.chat-item.active { background: var(--bg-active); box-shadow: inset 3px 0 0 var(--ice-bright); }
.chat-item-meta { flex: 1; min-width: 0; }
.chat-item-top { display: flex; justify-content: space-between; align-items: center; gap: 6px; }
.chat-item-title { font-weight: 600; font-size: 0.94rem; color: var(--text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.chat-badge {
  font-size: 0.68rem; padding: 2px 7px; border-radius: 999px;
  background: rgba(125, 211, 252, 0.12); color: var(--ice); font-family: monospace; flex-shrink: 0;
}
.chat-item-sub { font-size: 0.79rem; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; margin-top: 3px; }

/* Main Chat Pane */
.chat-pane {
  display: flex; flex-direction: column; height: 100%; min-height: 0;
  background: var(--bg-deep); position: relative;
}
.chat-header {
  display: flex; align-items: center; justify-content: space-between;
  padding: 0 16px; height: 60px; background: var(--bg-panel);
  border-bottom: 1px solid var(--border); gap: 10px; flex-shrink: 0;
}
.chat-header-left { display: flex; align-items: center; gap: 10px; min-width: 0; flex: 1; }
.back-btn {
  display: none; background: var(--bg-elevated); border: 1px solid var(--border);
  color: var(--ice); width: 34px; height: 34px; border-radius: 10px;
  font-size: 1.1rem; cursor: pointer; align-items: center; justify-content: center; flex-shrink: 0;
}
@media (max-width: 780px) { .back-btn { display: inline-flex; } }
.chat-title { font-weight: 600; font-size: 0.97rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.chat-sub { font-size: 0.73rem; color: var(--ice); display: flex; align-items: center; gap: 4px; opacity: 0.92; }

.messages-wrap {
  flex: 1; overflow-y: auto; padding: 16px 18px; display: flex; flex-direction: column; gap: 8px;
  background: radial-gradient(circle at 18% 15%, rgba(124, 58, 237, 0.09) 0%, transparent 48%),
              radial-gradient(circle at 85% 85%, rgba(56, 189, 248, 0.07) 0%, transparent 48%),
              var(--bg-deep);
}
.e2e-notice {
  align-self: center; background: rgba(20, 24, 36, 0.88); color: var(--ice);
  border: 1px solid var(--border); border-radius: 14px; padding: 8px 14px;
  font-size: 0.76rem; text-align: center; max-width: 440px; margin: 2px 0 10px; line-height: 1.4;
}
.msg-row { display: flex; gap: 8px; max-width: 78%; align-items: flex-end; }
.msg-row.mine { align-self: flex-end; flex-direction: row-reverse; }
.msg-row.theirs { align-self: flex-start; }
.bubble {
  padding: 9px 13px; border-radius: 18px; position: relative;
  word-wrap: break-word; overflow-wrap: anywhere; box-shadow: 0 2px 10px rgba(0,0,0,0.26);
}
.msg-row.mine .bubble { background: var(--bubble-out); color: #fff; border-bottom-right-radius: 4px; }
.msg-row.theirs .bubble { background: var(--bubble-in); color: var(--text); border: 1px solid rgba(255,255,255,0.06); border-bottom-left-radius: 4px; }
.bubble.quarantined { border: 1px solid var(--warn) !important; background: rgba(245, 158, 11, 0.14) !important; }
.bubble.draft { border: 1px dashed rgba(245, 158, 11, 0.75); }
.sender-label { font-size: 0.74rem; font-weight: 700; color: var(--ice); margin-bottom: 2px; }
.msg-text { font-size: 0.94rem; line-height: 1.4; white-space: pre-wrap; }
.msg-time {
  font-size: 0.67rem; color: rgba(241, 245, 249, 0.68); text-align: right;
  margin-top: 3px; display: flex; align-items: center; justify-content: flex-end; gap: 4px;
}

.empty-state {
  flex: 1; display: flex; flex-direction: column; align-items: center;
  justify-content: center; color: var(--muted); text-align: center; padding: 24px;
}
.empty-state h2 { color: var(--text); margin: 14px 0 6px; font-size: 1.22rem; }

/* Composer */
.composer {
  display: flex; align-items: center; gap: 10px; padding: 10px 14px;
  background: var(--bg-panel); border-top: 1px solid var(--border); flex-shrink: 0;
}
.composer input {
  flex: 1; height: 42px; background: var(--bg-elevated); border: 1px solid var(--border);
  color: var(--text); padding: 0 16px; border-radius: 21px; font: inherit; outline: none;
}
.composer input:focus { border-color: var(--ice-bright); }
.send-btn {
  width: 42px; height: 42px; border-radius: 50%; background: var(--bubble-out);
  border: 0; color: #fff; font-size: 1.05rem; cursor: pointer;
  display: flex; align-items: center; justify-content: center; flex-shrink: 0;
  box-shadow: 0 2px 12px rgba(124, 58, 237, 0.35);
}
.send-btn:active { transform: scale(0.93); }

/* Modals */
.modal-backdrop {
  position: fixed; inset: 0; background: rgba(4, 6, 12, 0.8); backdrop-filter: blur(5px);
  display: none; align-items: center; justify-content: center; padding: 16px; z-index: 100;
}
.modal-backdrop.open { display: flex; }
.modal {
  background: var(--bg-panel); border: 1px solid var(--border); border-radius: 18px;
  padding: 20px; width: 100%; max-width: 400px; box-shadow: 0 22px 50px rgba(0,0,0,0.7);
}
.modal h3 { margin: 0 0 8px; color: var(--text); font-size: 1.08rem; }
.modal-hint { font-size: 0.8rem; color: var(--muted); line-height: 1.45; margin: 0 0 12px; }
.field-label { display: block; font-size: 0.76rem; font-weight: 600; color: var(--ice); margin: 8px 0 4px; }
.modal input {
  width: 100%; background: var(--bg-elevated); border: 1px solid var(--border);
  color: var(--text); padding: 10px 13px; border-radius: 11px; font: inherit; outline: none;
}
.modal input:focus { border-color: var(--ice-bright); }
.code-row { display: flex; gap: 6px; align-items: center; }
.code-row input { font-family: monospace; font-weight: 700; letter-spacing: 0.04em; }
.modal-actions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 16px; }
.code-display {
  background: var(--bg-deep); border: 1px solid var(--ice-bright); padding: 12px;
  border-radius: 12px; font-family: monospace; font-size: 1.05rem; font-weight: 700;
  text-align: center; letter-spacing: 0.06em; color: var(--ice); margin: 10px 0;
  word-break: break-all; user-select: all;
}
.modal select {
  width: 100%; background: var(--bg-elevated); border: 1px solid var(--border);
  color: var(--text); padding: 10px 13px; border-radius: 11px; font: inherit; outline: none;
}
.modal select:focus { border-color: var(--ice-bright); }
.stealth-check {
  display: flex; align-items: flex-start; gap: 9px; margin-top: 11px;
  font-size: 0.8rem; color: var(--text); cursor: pointer; line-height: 1.38;
}
.stealth-check input[type="checkbox"] {
  width: 17px; height: 17px; margin-top: 2px; flex-shrink: 0; accent-color: var(--ice-bright);
}
.preset-btn {
  width: 100%; padding: 9px 12px; border-radius: 10px; border: 1px solid var(--green);
  background: rgba(52, 211, 153, 0.14); color: #d1fae5; font-weight: 700; font-size: 0.8rem;
  cursor: pointer; text-align: center; margin-bottom: 6px;
}
.preset-btn:hover { background: rgba(52, 211, 153, 0.24); }
#qr-svg-wrap {
  width: 210px; height: 210px; background: #fff; padding: 10px;
  border-radius: 14px; display: flex; align-items: center; justify-content: center;
  margin: 10px auto; box-shadow: 0 4px 18px rgba(0,0,0,0.45);
}
#qr-svg-wrap svg { width: 100%; height: 100%; display: block; }
.chat-hdr-actions { display: flex; gap: 6px; align-items: center; flex-shrink: 0; }
.sys-pill {
  align-self: center; background: rgba(56, 189, 248, 0.11); border: 1px solid rgba(56, 189, 248, 0.25);
  color: var(--ice); font-size: 0.74rem; padding: 5px 12px; border-radius: 999px; margin: 4px 0;
  text-align: center; max-width: 90%;
}
.member-list { max-height: 280px; overflow-y: auto; display: flex; flex-direction: column; gap: 8px; margin: 10px 0; }
.member-item {
  display: flex; align-items: center; gap: 10px; padding: 9px 11px;
  background: var(--bg-elevated); border: 1px solid var(--border); border-radius: 12px;
}
.member-meta { flex: 1; min-width: 0; }
.member-name { font-weight: 600; font-size: 0.9rem; color: var(--text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.member-sub { font-size: 0.74rem; color: var(--muted); }
.member-badge {
  font-size: 0.7rem; font-weight: 700; padding: 3px 8px; border-radius: 999px;
  background: rgba(52, 211, 153, 0.14); color: var(--green); border: 1px solid rgba(52, 211, 153, 0.3);
}
.member-badge.me { background: rgba(56, 189, 248, 0.15); color: var(--ice); border-color: rgba(56, 189, 248, 0.35); }
.qr-video-wrap {
  position: relative; width: 100%; aspect-ratio: 1 / 1; max-height: 300px;
  background: #020408; border: 1px solid var(--ice-bright); border-radius: 14px;
  overflow: hidden; margin: 10px 0; display: flex; align-items: center; justify-content: center;
}
.qr-video-wrap video { width: 100%; height: 100%; object-fit: cover; }
.qr-reticle {
  position: absolute; width: 66%; height: 66%; border: 2px solid rgba(56, 189, 248, 0.85);
  border-radius: 14px; box-shadow: 0 0 0 999px rgba(0, 0, 0, 0.42); pointer-events: none;
}
.qr-scan-status { font-size: 0.8rem; color: var(--ice); text-align: center; min-height: 20px; margin: 6px 0; }
</style>
</head>
<body>
<div id="toastBanner" class="toast-banner"></div>

<div class="app" id="app-root">
  <!-- Left Sidebar: Identical on Desktop & Mobile -->
  <aside class="sidebar">
    <div class="side-header">
      <div class="user-pill" id="btn-profile">
        <div class="avatar sm" id="my-avatar">Б</div>
        <div style="min-width:0">
          <div style="font-weight:600;font-size:.92rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis" id="my-name-label">Боєць-1</div>
          <div style="font-size:.71rem;color:var(--ice)" id="profile-sub-label">Натисніть, щоб змінити позивний</div>
        </div>
      </div>
      <div class="side-actions">
        <button class="icon-btn" id="btn-stealth-top" type="button" title="Захист бійця (Анти-РЕР)">🛡️</button>
        <button class="icon-btn danger" id="btn-wipe-top" type="button" title="Екстрене стирання">🗑</button>
        <button class="icon-btn" id="btn-lang" type="button">EN</button>
      </div>
    </div>

    <div class="usb-bar">
      <button class="usb-btn" id="usbConnectBtn" type="button">
        🔌 ПІДКЛЮЧИТИ НОДУ ПО КАБЕЛЮ USB-C
      </button>
      <div class="stealth-meta">
        <span id="stealth-badge-label">0 мВт Wi-Fi/BT · 🥷 Привид · +17dBm · SF9</span>
        <span id="nbr-count-label">Сусідів: 0</span>
      </div>
    </div>

    <div class="group-toolbar">
      <button class="icon-btn primary" id="btn-new-group" type="button">+ Створити</button>
      <button class="icon-btn" id="btn-scan-qr-top" type="button">📷 QR-сканер</button>
      <button class="icon-btn" id="btn-join-group" type="button">🔑 Код</button>
    </div>

    <div class="search-box">
      <input id="chat-filter" type="search" placeholder="Пошук груп...">
    </div>

    <div class="chat-list" id="chat-list"></div>
  </aside>

  <!-- Right / Active Chat Window -->
  <section class="chat-pane">
    <div id="no-chat-selected" class="empty-state">
      <div class="avatar" style="width:66px;height:66px;font-size:1.6rem">🔐</div>
      <h2 id="welcome-title">Stealth Mesh Месенджер</h2>
      <p style="max-width:360px;line-height:1.5" id="welcome-sub">
        Оберіть групу ліворуч, створіть нову або введіть спільний код-ключ групи, щоб спілкуватися напряму через LoRa 868 МГц без інтернету.
      </p>
      <div style="display:flex;gap:10px;margin-top:10px;flex-wrap:wrap;justify-content:center">
        <button class="icon-btn primary" id="btn-empty-new" type="button" style="height:40px;padding:0 16px">+ Створити групу</button>
        <button class="icon-btn" id="btn-empty-scan" type="button" style="height:40px;padding:0 16px">📷 Сканувати QR</button>
        <button class="icon-btn" id="btn-empty-join" type="button" style="height:40px;padding:0 16px">🔑 Ввести код групи</button>
      </div>
    </div>

    <div id="active-chat-view" style="display:none;flex-direction:column;height:100%;min-height:0">
      <header class="chat-header">
        <div class="chat-header-left">
          <button class="back-btn" id="btn-back" type="button" aria-label="Back">←</button>
          <div class="avatar sm" id="active-chat-avatar">#</div>
          <div style="min-width:0">
            <div class="chat-title" id="active-chat-title">Група</div>
            <div class="chat-sub" id="active-chat-sub">🔒 AES-256-GCM · 16-ch FHSS</div>
          </div>
        </div>
        <div class="chat-hdr-actions">
          <button class="icon-btn" id="btn-members" type="button">👥 1</button>
          <button class="icon-btn" id="btn-group-code" type="button">🔑 QR / Код</button>
        </div>
      </header>

      <div class="messages-wrap" id="messages"></div>

      <form class="composer" id="send-form">
        <input name="body" id="msg-input" autocomplete="off" maxlength="400" placeholder="Написати повідомлення...">
        <button class="send-btn" type="submit" aria-label="Send">➤</button>
      </form>
    </div>
  </section>
</div>

<!-- Modal 1: Create Group (with Offline Mesh Code) -->
<div class="modal-backdrop" id="modal-create">
  <form class="modal" id="form-create">
    <h3 id="m-create-title">Створити групу</h3>
    <p class="modal-hint" id="m-create-hint">
      Цей код одночасно є ключем шифрування для плат ESP32-C3 і кодом входу в групу на телефоні та ноутбуці (без інтернету й без сервера).
    </p>
    <label class="field-label" id="lbl-create-name">Назва групи</label>
    <input id="input-group-name" maxlength="60" placeholder="Напр.: Група Альфа" required>

    <label class="field-label" id="lbl-create-code">Спільний код-ключ групи (мін. 8 символів)</label>
    <div class="code-row">
      <input id="input-create-code" minlength="8" maxlength="64" required>
      <button class="icon-btn" id="btn-gen-code" type="button" title="Згенерувати новий код">🎲</button>
    </div>

    <div class="modal-actions">
      <button class="icon-btn" type="button" data-close="modal-create" id="btn-cancel-create">Скасувати</button>
      <button class="icon-btn primary" type="submit" id="btn-submit-create">Створити</button>
    </div>
  </form>
</div>

<!-- Modal 2: Join Group by Code or QR -->
<div class="modal-backdrop" id="modal-join">
  <form class="modal" id="form-join">
    <h3 id="m-join-title">Приєднатися до групи</h3>
    <p class="modal-hint" id="m-join-hint">
      Відскануйте QR-код із телефона побратима або введіть код-ключ групи (регістр не важливий). Обидва пристрої гарантовано опиняться в одній зашифрованій кімнаті.
    </p>
    <button class="preset-btn" type="button" id="btn-join-open-qr" style="margin-bottom:10px">
      📷 Сканувати QR-запрошення камерою (100% точно)
    </button>
    <label class="field-label" id="lbl-join-code">Код-ключ групи або рядок SMG1|... (мін. 8 символів)</label>
    <input id="input-join-token" minlength="8" maxlength="180" placeholder="Напр. MESH-Q4BR-VUFP" required style="font-family:monospace;font-weight:700">

    <label class="field-label" id="lbl-join-name">Назва у списку (необов’язково)</label>
    <input id="input-join-name" maxlength="60" placeholder="Напр.: Група Альфа">

    <div class="modal-actions">
      <button class="icon-btn" type="button" data-close="modal-join" id="btn-cancel-join">Скасувати</button>
      <button class="icon-btn primary" type="submit" id="btn-submit-join">Приєднатися</button>
    </div>
  </form>
</div>

<!-- Modal 3: Show / Sync Active Group Code & Offline QR -->
<div class="modal-backdrop" id="modal-invite">
  <div class="modal">
    <h3 id="m-info-title">🔑 QR-запрошення та код групи</h3>
    <p class="modal-hint" id="m-info-hint">
      На іншому телефоні натисніть <b>«📷 QR-сканер»</b> і наведіть камеру на цей код (працює 100% офлайн без інтернету):
    </p>
    <div id="qr-svg-wrap"></div>
    <div class="code-display" id="invite-code-box">STEALTH-868M</div>

    <label class="field-label" id="lbl-update-code">Змінити / перезаписати ключ цієї групи в RAM плати:</label>
    <div class="code-row">
      <input id="input-active-code" minlength="8" maxlength="64" placeholder="Мін. 8 символів">
      <button class="icon-btn primary" id="btn-sync-code" type="button">Застосувати</button>
    </div>

    <div class="modal-actions" style="justify-content:space-between">
      <button class="icon-btn" id="btn-copy-code" type="button">📋 Скопіювати код</button>
      <button class="icon-btn primary" type="button" data-close="modal-invite" id="btn-done-info">Готово</button>
    </div>
  </div>
</div>

<!-- Modal 6: Group Members / Participants Roster -->
<div class="modal-backdrop" id="modal-members">
  <div class="modal">
    <h3 id="m-members-title">👥 Учасники групи</h3>
    <p class="modal-hint" id="m-members-hint">
      Позивні бійців, доданих через QR-запрошення або виявлених у зашифрованому радіоефірі цієї групи.
    </p>
    <div class="member-list" id="members-list-box"></div>
    <div class="modal-actions" style="justify-content:space-between">
      <button class="icon-btn primary" id="btn-ping-members" type="button">📡 Перевірити хто в ефірі</button>
      <button class="icon-btn" type="button" data-close="modal-members">Закрити</button>
    </div>
  </div>
</div>

<!-- Modal 7: Built-in Offline QR Scanner -->
<div class="modal-backdrop" id="modal-qr-scan">
  <div class="modal">
    <h3 id="m-qr-title">📷 Сканер QR-запрошення</h3>
    <p class="modal-hint" id="m-qr-hint">
      Наведіть камеру на QR-код групи на екрані побратима — підключення та завантаження ключа в плату відбудуться автоматично.
    </p>
    <div class="qr-video-wrap">
      <video id="qr-video" autoplay playsinline muted></video>
      <div class="qr-reticle"></div>
    </div>
    <canvas id="qr-scan-canvas" style="display:none"></canvas>
    <div class="qr-scan-status" id="qr-scan-status">Ініціалізація камери...</div>
    <input type="file" id="qr-file-input" accept="image/*" capture="environment" style="display:none">
    <div class="modal-actions" style="justify-content:space-between">
      <button class="icon-btn" id="btn-qr-photo" type="button">🖼️ Сфотографувати / з фото</button>
      <button class="icon-btn" id="btn-qr-close" type="button">Скасувати</button>
    </div>
  </div>
</div>

<!-- Modal 4: Profile Callsign -->
<div class="modal-backdrop" id="modal-profile">
  <form class="modal" id="form-profile">
    <h3 id="m-prof-title">Ваш позивний у мережі</h3>
    <input id="input-sender-name" maxlength="40" required>
    <div class="modal-actions">
      <button class="icon-btn" type="button" data-close="modal-profile">Скасувати</button>
      <button class="icon-btn primary" type="submit">Зберегти</button>
    </div>
  </form>
</div>

<!-- Modal 5: Fighter Anti-SIGINT / Anti-DF Stealth Controls -->
<div class="modal-backdrop" id="modal-stealth">
  <form class="modal" id="form-stealth">
    <h3>🛡️ Захист бійця (Анти-РЕР)</h3>
    <p class="modal-hint">
      Керування радіомаскуванням без зміни заліза. <b>Увага:</b> радіопрофіль (SF7/SF9) і годинник TOD мають збігатися у всіх учасників групи.
    </p>
    <button class="preset-btn" type="button" id="btn-preset-max-stealth">
      🥷 1-клік: Макс. Стелс Бійця (+2 dBm · ~55 мс · Привид · RAM-Only)
    </button>

    <label class="field-label">Роль цієї плати в ефірі</label>
    <select id="select-stealth-role">
      <option value="GHOST">🥷 Боєць-Привид (0 автовідповідей / 0 ретрансляцій)</option>
      <option value="RELAY">📡 Ретранслятор групи (виносна точка / обхід РЕБ)</option>
    </select>

    <label class="field-label">Потужність передавача (анти-пеленгація)</label>
    <select id="select-stealth-power">
      <option value="2">🤫 +2 dBm (1.6 мВт — Шепіт у бліндажі / до виносної антени)</option>
      <option value="8">⚖️ +8 dBm (6.3 мВт — Ближній радіус 300–800 м)</option>
      <option value="17" selected>⚡ +17 dBm (50 мВт — Макс. дальність / пробиття РЕБ)</option>
    </select>

    <label class="field-label">Тривалість радіоімпульсу (профіль LoRa FHSS)</label>
    <select id="select-stealth-profile">
      <option value="REB" selected>🛡️ Пробиття РЕБ ~550 мс (SF9 / 125 кГц — за замовчуванням)</option>
      <option value="STEALTH">⚡ Стелс-імпульс ~55 мс (SF7 / 250 кГц — у 9× коротший в ефірі)</option>
    </select>

    <label class="stealth-check">
      <input type="checkbox" id="check-stealth-tod">
      <span>🔄 <b>TOD-FHSS (30 с):</b> змінювати стартову частоту й SyncWord кожні 30 секунд за годинником</span>
    </label>

    <label class="stealth-check">
      <input type="checkbox" id="check-ram-only">
      <span>🔥 <b>Тільки RAM на телефоні:</b> стерти флеш-пам’ять додатка й тримати чати/ключі лише до закриття вікна</span>
    </label>

    <div class="modal-actions">
      <button class="icon-btn" type="button" data-close="modal-stealth">Скасувати</button>
      <button class="icon-btn primary" type="submit">Застосувати</button>
    </div>
  </form>
</div>

<script>
(function() {
  // 1. Safe cross-environment storage (never throws SecurityError on Android file:// WebView)
  const memStore = {};
  let ramOnlyMode = false;
  function safeGet(k) {
    if (!ramOnlyMode) {
      try {
        const v = window.localStorage.getItem(k);
        if (v !== null) return v;
      } catch (e) {}
    }
    return Object.prototype.hasOwnProperty.call(memStore, k) ? memStore[k] : null;
  }
  function safeSet(k, v) {
    memStore[k] = String(v);
    if (!ramOnlyMode) {
      try { window.localStorage.setItem(k, String(v)); } catch (e) {}
    }
    persistAndroidVault();
  }
  function safeClear() {
    for (const k of Object.keys(memStore)) delete memStore[k];
    try { window.localStorage.clear(); } catch (e) {}
  }

  // Toast helper (replaces silent alert() in Android WebView)
  let toastTimer = null;
  function showToast(msg, kind) {
    const el = document.getElementById("toastBanner");
    if (!el) return;
    el.textContent = msg;
    el.className = "toast-banner show" + (kind ? " " + kind : "");
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { el.className = "toast-banner"; }, 4200);
  }
  document.getElementById("toastBanner").addEventListener("click", () => {
    document.getElementById("toastBanner").className = "toast-banner";
  });

  // Canonical group code normalizer (matches Python normalize_group_code & parse_group_invite byte-for-byte!)
  const CYR_MAP = {
    "А":"A","а":"A","В":"B","в":"B","С":"C","с":"C","Е":"E","е":"E",
    "Н":"H","н":"H","І":"I","і":"I","К":"K","к":"K","М":"M","м":"M",
    "О":"O","о":"O","Р":"P","р":"P","Т":"T","т":"T","Х":"X","х":"X"
  };
  function normalizeGroupCode(raw) {
    let s = String(raw || "").trim().replace(/[АаВвСсЕеНнІіКкМмОоРрТтХх]/g, ch => CYR_MAP[ch] || ch).toUpperCase();
    s = s.replace(/[\u200b-\u200f\ufeff]/g, "");
    s = s.replace(/[\s_–—−]+/g, "-").replace(/-{2,}/g, "-").replace(/^-+|-+$/g, "");
    return s;
  }

  function parseGroupInvite(raw) {
    const txt = String(raw || "").trim();
    let codePart = txt, name = "", inviter = "";
    if (txt.startsWith("SMG1|")) {
      const p = txt.split("|");
      codePart = p[1] || "";
      name = (p[2] || "").trim().slice(0, 60);
      inviter = (p[3] || "").trim().slice(0, 40);
    } else if (txt.includes("#code=")) {
      try { codePart = decodeURIComponent(txt.split("#code=")[1].split("&")[0]); } catch (e) { codePart = txt.split("#code=")[1].split("&")[0]; }
    }
    return { code: normalizeGroupCode(codePart), name, inviter };
  }

  // Deterministic 16-char Group ID matching Python derive_mesh_group_id(code) byte-for-byte!
  function deriveGroupId(code) {
    const bytes = new TextEncoder().encode(normalizeGroupCode(code));
    let h1 = 0x811c9dc5 >>> 0;
    let h2 = (0x811c9dc5 ^ 0x9e3779b9) >>> 0;
    for (let i = 0; i < bytes.length; i++) {
      const b = bytes[i];
      h1 = Math.imul(h1 ^ b, 0x01000193) >>> 0;
      h2 = Math.imul(h2 ^ ((b + 0x3d) & 0xff), 0x01000193) >>> 0;
    }
    return "grp-" + h1.toString(16).padStart(8, "0") + (h2 & 0xffff).toString(16).padStart(4, "0");
  }

  function randomGroupCode() {
    const chars = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
    const seg = (n) => Array.from({ length: n }, () => chars[Math.floor(Math.random() * chars.length)]).join("");
    return "MESH-" + seg(4) + "-" + seg(4);
  }

  // -------------------------------------------------------------------------
  // 100% Offline ISO/IEC 18004 QR Code Generator (Versions 1..6, ECC Level L)
  // -------------------------------------------------------------------------
  const QR_SPECS = [
    [1, 21, 19, 7, 1, []],
    [2, 25, 34, 10, 1, [6, 18]],
    [3, 29, 55, 15, 1, [6, 22]],
    [4, 33, 80, 20, 1, [6, 26]],
    [5, 37, 108, 26, 1, [6, 30]],
    [6, 41, 136, 18, 2, [6, 34]]
  ];
  const GF_EXP = new Uint8Array(512);
  const GF_LOG = new Uint8Array(256);
  (() => {
    let x = 1;
    for (let i = 0; i < 255; i++) {
      GF_EXP[i] = x;
      GF_LOG[x] = i;
      x <<= 1;
      if (x & 0x100) x ^= 0x11d;
    }
    for (let i = 255; i < 512; i++) GF_EXP[i] = GF_EXP[i - 255];
  })();
  function gfMul(a, b) { return (a === 0 || b === 0) ? 0 : GF_EXP[GF_LOG[a] + GF_LOG[b]]; }
  function rsEncode(data, ecLen) {
    let poly = [1];
    for (let i = 0; i < ecLen; i++) {
      const next = new Array(poly.length + 1).fill(0);
      const root = GF_EXP[i];
      for (let j = 0; j < poly.length; j++) {
        next[j] ^= poly[j];
        next[j + 1] ^= gfMul(poly[j], root);
      }
      poly = next;
    }
    const reg = new Array(ecLen).fill(0);
    for (let i = 0; i < data.length; i++) {
      const factor = data[i] ^ reg[0];
      for (let j = 0; j < ecLen - 1; j++) reg[j] = reg[j + 1];
      reg[ecLen - 1] = 0;
      if (factor !== 0) {
        for (let j = 0; j < ecLen; j++) reg[j] ^= gfMul(poly[j + 1], factor);
      }
    }
    return reg;
  }

  function encodeQrMatrix(text) {
    const payload = new TextEncoder().encode(String(text || ""));
    let spec = null;
    for (const c of QR_SPECS) {
      if (payload.length + 2 <= c[2]) { spec = c; break; }
    }
    if (!spec) return null;
    const [ver, size, dataCw, ecCw, blocks, align] = spec;
    const bits = [0, 1, 0, 0];
    for (let i = 7; i >= 0; i--) bits.push((payload.length >> i) & 1);
    for (let b of payload) for (let i = 7; i >= 0; i--) bits.push((b >> i) & 1);
    const maxBits = dataCw * 8;
    for (let i = 0; i < Math.min(4, maxBits - bits.length); i++) bits.push(0);
    while (bits.length % 8 !== 0) bits.push(0);
    const cw = [];
    for (let i = 0; i < bits.length; i += 8) {
      let v = 0;
      for (let j = 0; j < 8; j++) v = (v << 1) | bits[i + j];
      cw.push(v);
    }
    const pad = [0xec, 0x11];
    let pi = 0;
    while (cw.length < dataCw) cw.push(pad[(pi++) % 2]);
    let finalCw = [];
    if (blocks === 1) {
      finalCw = cw.concat(rsEncode(cw, ecCw));
    } else {
      const bs = dataCw / blocks;
      const dBlks = [], eBlks = [];
      for (let b = 0; b < blocks; b++) {
        const slice = cw.slice(b * bs, (b + 1) * bs);
        dBlks.push(slice);
        eBlks.push(rsEncode(slice, ecCw));
      }
      for (let c = 0; c < bs; c++) for (let b = 0; b < blocks; b++) finalCw.push(dBlks[b][c]);
      for (let c = 0; c < ecCw; c++) for (let b = 0; b < blocks; b++) finalCw.push(eBlks[b][c]);
    }
    const m = Array.from({ length: size }, () => new Uint8Array(size));
    const res = Array.from({ length: size }, () => new Uint8Array(size));
    function placeFinder(row, col) {
      for (let r = -1; r <= 7; r++) for (let c = -1; c <= 7; c++) {
        const rr = row + r, cc = col + c;
        if (rr >= 0 && rr < size && cc >= 0 && cc < size) {
          const inOut = r >= 0 && r <= 6 && c >= 0 && c <= 6 && (r === 0 || r === 6 || c === 0 || c === 6);
          const inIn = r >= 2 && r <= 4 && c >= 2 && c <= 4;
          m[rr][cc] = (inOut || inIn) ? 1 : 0;
          res[rr][cc] = 1;
        }
      }
    }
    placeFinder(0, 0);
    placeFinder(0, size - 7);
    placeFinder(size - 7, 0);
    for (let i = 8; i < size - 8; i++) {
      m[6][i] = (i + 1) % 2; res[6][i] = 1;
      m[i][6] = (i + 1) % 2; res[i][6] = 1;
    }
    for (const ar of align) for (const ac of align) {
      if (res[ar][ac]) continue;
      for (let r = -2; r <= 2; r++) for (let c = -2; c <= 2; c++) {
        m[ar + r][ac + c] = (Math.abs(r) === 2 || Math.abs(c) === 2 || (r === 0 && c === 0)) ? 1 : 0;
        res[ar + r][ac + c] = 1;
      }
    }
    for (let i = 0; i < 9; i++) { res[8][i] = 1; res[i][8] = 1; }
    for (let i = 0; i < 8; i++) { res[8][size - 1 - i] = 1; res[size - 1 - i][8] = 1; }
    m[size - 8][8] = 1; res[size - 8][8] = 1;

    const sBits = [];
    for (const byte of finalCw) for (let i = 7; i >= 0; i--) sBits.push((byte >> i) & 1);
    if (ver >= 2) for (let i = 0; i < 7; i++) sBits.push(0);

    let bi = 0, col = size - 1, up = true;
    while (col > 0) {
      if (col === 6) col--;
      for (let k = 0; k < size; k++) {
        const row = up ? (size - 1 - k) : k;
        for (let off = 0; off < 2; off++) {
          const cc = col - off;
          if (!res[row][cc]) {
            let bit = bi < sBits.length ? sBits[bi] : 0;
            bi++;
            if ((row + cc) % 2 === 0) bit ^= 1;
            m[row][cc] = bit;
          }
        }
      }
      up = !up;
      col -= 2;
    }
    const fmt = 0x77c4;
    const fCoords = [[8,0],[8,1],[8,2],[8,3],[8,4],[8,5],[8,7],[8,8],[7,8],[5,8],[4,8],[3,8],[2,8],[1,8],[0,8]];
    for (let i = 0; i < 15; i++) {
      const bit = (fmt >> (14 - i)) & 1;
      m[fCoords[i][0]][fCoords[i][1]] = bit;
      if (i < 7) m[size - 1 - i][8] = bit;
      else m[8][size - 15 + i] = bit;
    }
    return m;
  }

  function renderOfflineQrSvg(text) {
    const m = encodeQrMatrix(text);
    if (!m) return "";
    const n = m.length, border = 4, dim = n + border * 2;
    let d = "";
    for (let r = 0; r < n; r++) {
      for (let c = 0; c < n; c++) {
        if (m[r][c]) d += `M${c + border},${r + border}h1v1h-1z`;
      }
    }
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${dim} ${dim}" shape-rendering="crispEdges"><rect width="${dim}" height="${dim}" fill="#ffffff"/><path fill="#000000" d="${d}"/></svg>`;
  }

  // Pure-JS ISO/IEC 18004 QR Decoder fallback (Versions 1..6, Byte mode) when BarcodeDetector is absent
  function decodeQrMatrixToText(m) {
    const size = m.length;
    const spec = QR_SPECS.find(s => s[1] === size);
    if (!spec) return null;
    const [ver, , dataCw, , blocks, align] = spec;
    const fCoords = [[8,0],[8,1],[8,2],[8,3],[8,4],[8,5],[8,7],[8,8],[7,8],[5,8],[4,8],[3,8],[2,8],[1,8],[0,8]];
    let fmtA = 0, fmtB = 0;
    for (let i = 0; i < 15; i++) {
      fmtA = (fmtA << 1) | (m[fCoords[i][0]][fCoords[i][1]] ? 1 : 0);
      const bBit = i < 7 ? m[size - 1 - i][8] : m[8][size - 15 + i];
      fmtB = (fmtB << 1) | (bBit ? 1 : 0);
    }
    // Nearest valid 15-bit format code (check masks 0..7 across ECC levels)
    const VALID_FMTS = [
      [0,0x77c4],[1,0x72f3],[2,0x7daa],[3,0x789d],[4,0x662f],[5,0x6318],[6,0x6c41],[7,0x6976],
      [0,0x5412],[1,0x5125],[2,0x5e7c],[3,0x5b4b],[4,0x45f9],[5,0x40ce],[6,0x4f97],[7,0x4aa0]
    ];
    let bestMask = 0, bestDist = 99;
    for (const [maskId, code15] of VALID_FMTS) {
      for (const sample of [fmtA, fmtB]) {
        let diff = sample ^ code15, pop = 0;
        while (diff) { pop += diff & 1; diff >>= 1; }
        if (pop < bestDist) { bestDist = pop; bestMask = maskId; }
      }
    }
    if (bestDist > 3) return null;

    const res = Array.from({ length: size }, () => new Uint8Array(size));
    const markBox = (r0, c0, h, w) => {
      for (let r = r0; r < r0 + h; r++) for (let c = c0; c < c0 + w; c++) {
        if (r >= 0 && r < size && c >= 0 && c < size) res[r][c] = 1;
      }
    };
    markBox(0, 0, 9, 9);
    markBox(0, size - 8, 9, 8);
    markBox(size - 8, 0, 8, 9);
    for (let i = 0; i < size; i++) { res[6][i] = 1; res[i][6] = 1; }
    for (const ar of align) for (const ac of align) {
      if (res[ar][ac]) continue;
      markBox(ar - 2, ac - 2, 5, 5);
    }

    const maskBit = (maskId, r, c) => {
      switch (maskId) {
        case 0: return (r + c) % 2 === 0;
        case 1: return r % 2 === 0;
        case 2: return c % 3 === 0;
        case 3: return (r + c) % 3 === 0;
        case 4: return (Math.floor(r / 2) + Math.floor(c / 3)) % 2 === 0;
        case 5: return ((r * c) % 2 + (r * c) % 3) === 0;
        case 6: return (((r * c) % 2 + (r * c) % 3) % 2) === 0;
        case 7: return (((r + c) % 2 + (r * c) % 3) % 2) === 0;
        default: return false;
      }
    };

    const bits = [];
    let col = size - 1, up = true;
    while (col > 0) {
      if (col === 6) col--;
      for (let k = 0; k < size; k++) {
        const row = up ? (size - 1 - k) : k;
        for (let off = 0; off < 2; off++) {
          const cc = col - off;
          if (!res[row][cc]) {
            let bit = m[row][cc] ? 1 : 0;
            if (maskBit(bestMask, row, cc)) bit ^= 1;
            bits.push(bit);
          }
        }
      }
      up = !up;
      col -= 2;
    }

    const rawCw = [];
    for (let i = 0; i + 8 <= bits.length; i += 8) {
      let v = 0;
      for (let j = 0; j < 8; j++) v = (v << 1) | bits[i + j];
      rawCw.push(v);
    }
    if (rawCw.length < dataCw) return null;
    let dataBytes;
    if (blocks === 1) {
      dataBytes = rawCw.slice(0, dataCw);
    } else {
      const bs = dataCw / blocks;
      dataBytes = [];
      for (let b = 0; b < blocks; b++) {
        for (let c = 0; c < bs; c++) dataBytes.push(rawCw[c * blocks + b]);
      }
    }

    const dBits = [];
    for (const byte of dataBytes) for (let i = 7; i >= 0; i--) dBits.push((byte >> i) & 1);
    const mode = (dBits[0] << 3) | (dBits[1] << 2) | (dBits[2] << 1) | dBits[3];
    if (mode !== 4) return null; // Byte mode (0100)
    let len = 0;
    for (let i = 0; i < 8; i++) len = (len << 1) | dBits[4 + i];
    if (len < 8 || len > dataCw - 2) return null;
    const out = new Uint8Array(len);
    for (let i = 0; i < len; i++) {
      let v = 0;
      for (let j = 0; j < 8; j++) v = (v << 1) | dBits[12 + i * 8 + j];
      out[i] = v;
    }
    try {
      const decoded = new TextDecoder("utf-8", { fatal: true }).decode(out);
      return (decoded.startsWith("SMG1|") || decoded.includes("#code=") || decoded.length >= 8) ? decoded : null;
    } catch (e) { return null; }
  }

  function decodeQrFromImageData(imgData) {
    const W = imgData.width, H = imgData.height, d = imgData.data;
    if (W < 40 || H < 40) return null;
    const gray = new Uint8Array(W * H);
    let minG = 255, maxG = 0;
    for (let i = 0, p = 0; i < gray.length; i++, p += 4) {
      const g = (d[p] * 77 + d[p + 1] * 150 + d[p + 2] * 29) >> 8;
      gray[i] = g;
      if (g < minG) minG = g;
      if (g > maxG) maxG = g;
    }
    if (maxG - minG < 30) return null;
    const thr = (minG + maxG) >> 1;
    const isDark = (x, y) => {
      const ix = Math.round(x), iy = Math.round(y);
      if (ix < 0 || ix >= W || iy < 0 || iy >= H) return false;
      return gray[iy * W + ix] < thr;
    };

    const checkRatio = (c) => {
      const tot = c[0] + c[1] + c[2] + c[3] + c[4];
      if (tot < 7) return false;
      const u = tot / 7, tol = u * 0.55;
      return Math.abs(c[0] - u) < tol && Math.abs(c[1] - u) < tol &&
             Math.abs(c[2] - 3 * u) < 3 * tol && Math.abs(c[3] - u) < tol && Math.abs(c[4] - u) < tol;
    };

    const centers = [];
    const stepY = Math.max(1, Math.floor(H / 160));
    for (let y = 0; y < H; y += stepY) {
      const runs = [0, 0, 0, 0, 0];
      let st = 0;
      for (let x = 0; x < W; x++) {
        const dark = gray[y * W + x] < thr;
        if (dark) {
          if (st % 2 === 1) st++;
          runs[st]++;
        } else {
          if (st % 2 === 0) {
            if (st === 4) {
              if (checkRatio(runs)) {
                const tot = runs[0] + runs[1] + runs[2] + runs[3] + runs[4];
                const cx = x - runs[4] - runs[3] - runs[2] / 2;
                const mod = tot / 7;
                // Verify vertical 1:1:3:1:1 at cx
                let uy = y, dy = y;
                while (uy >= 0 && isDark(cx, uy)) uy--;
                while (dy < H && isDark(cx, dy)) dy++;
                const c3 = dy - uy - 1;
                if (c3 >= mod * 1.5 && c3 <= mod * 4.5) {
                  const cy = (uy + dy) / 2;
                  let merged = false;
                  for (const pt of centers) {
                    if (Math.hypot(pt.x - cx, pt.y - cy) < mod * 2.5) {
                      pt.x = (pt.x * pt.n + cx) / (pt.n + 1);
                      pt.y = (pt.y * pt.n + cy) / (pt.n + 1);
                      pt.mod = (pt.mod * pt.n + mod) / (pt.n + 1);
                      pt.n++;
                      merged = true;
                      break;
                    }
                  }
                  if (!merged) centers.push({ x: cx, y: cy, mod, n: 1 });
                }
              }
              runs[0] = runs[2]; runs[1] = runs[3]; runs[2] = runs[4]; runs[3] = 1; runs[4] = 0; st = 3;
            } else {
              st++; runs[st] = 1;
            }
          } else {
            runs[st]++;
          }
        }
      }
    }
    centers.sort((a, b) => b.n - a.n);
    if (centers.length < 3) return null;
    const pts = centers.slice(0, 3);
    const d01 = Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y);
    const d12 = Math.hypot(pts[1].x - pts[2].x, pts[1].y - pts[2].y);
    const d20 = Math.hypot(pts[2].x - pts[0].x, pts[2].y - pts[0].y);
    let tl, pA, pB;
    if (d12 >= d01 && d12 >= d20) { tl = pts[0]; pA = pts[1]; pB = pts[2]; }
    else if (d20 >= d01 && d20 >= d12) { tl = pts[1]; pA = pts[0]; pB = pts[2]; }
    else { tl = pts[2]; pA = pts[0]; pB = pts[1]; }
    // Ensure (tl -> tr) x (tl -> bl) > 0 in screen coords (Y down)
    const cross = (pA.x - tl.x) * (pB.y - tl.y) - (pA.y - tl.y) * (pB.x - tl.x);
    const tr = cross > 0 ? pA : pB;
    const bl = cross > 0 ? pB : pA;

    const avgMod = (tl.mod + tr.mod + bl.mod) / 3;
    const span = (Math.hypot(tr.x - tl.x, tr.y - tl.y) + Math.hypot(bl.x - tl.x, bl.y - tl.y)) / 2;
    const estSize = Math.round(span / avgMod) + 7;
    const candidates = QR_SPECS.map(s => s[1]).sort((a, b) => Math.abs(a - estSize) - Math.abs(b - estSize)).slice(0, 2);

    for (const N of candidates) {
      const div = N - 7;
      const ux = (tr.x - tl.x) / div, uy = (tr.y - tl.y) / div;
      const vx = (bl.x - tl.x) / div, vy = (bl.y - tl.y) / div;
      const ox = tl.x - 3 * ux - 3 * vx;
      const oy = tl.y - 3 * uy - 3 * vy;
      const m = Array.from({ length: N }, (_, r) => {
        const row = new Uint8Array(N);
        for (let c = 0; c < N; c++) {
          row[c] = isDark(ox + c * ux + r * vx, oy + c * uy + r * vy) ? 1 : 0;
        }
        return row;
      });
      const decoded = decodeQrMatrixToText(m);
      if (decoded) return decoded;
    }
    return null;
  }

  const I18N = {
    uk: {
      usbConnect: "🔌 ПІДКЛЮЧИТИ НОДУ ПО КАБЕЛЮ USB-C",
      usbConnectedNative: "✅ НОДУ ПІДКЛЮЧЕНО ПО USB-C · 868 МГц FHSS",
      usbConnectedBridge: "✅ USB-C МІСТ ПІДКЛЮЧЕНО · 868 МГц FHSS",
      newGroupBtn: "+ Створити",
      scanQrBtn: "📷 QR-сканер",
      joinGroupBtn: "🔑 Код",
      searchPh: "Пошук груп...",
      profHint: "Натисніть, щоб змінити позивний",
      nbrPrefix: "Сусідів: ",
      welcomeTitle: "Stealth Mesh Месенджер",
      welcomeSub: "Оберіть групу ліворуч, створіть нову або відскануйте QR-запрошення, щоб спілкуватися напряму через LoRa 868 МГц без інтернету.",
      groupCodeBtn: "🔑 QR / Код",
      msgPh: "Написати повідомлення...",
      defaultChannelName: "Тактичний ефір Mesh (868 МГц)",
      e2eBanner: "🔒 AES-256-GCM + 16-канальний FHSS. Спільний код цієї кімнати: ",
      toastNoUsb: "Плату ESP32-C3 по USB-C не знайдено. Перевірте OTG-кабель.",
      toastPerm: "Підтвердіть доступ до USB у системному вікні Android...",
      toastUsbOk: "Ноду ESP32-C3 підключено по USB-C!",
      toastKeySynced: "Ключ групи завантажено в RAM радіоплати!",
      toastKeySavedOffline: "Групу збережено! Підключіть ноду по USB-C для виходу в радіоефір.",
      toastCodeShort: "Код-ключ групи має містити мінімум 8 символів.",
      toastCopied: "Код групи скопійовано!",
      toastDraft: "Ноду ще не підключено по USB-C — повідомлення збережено локально.",
      toastWiped: "Усі ключі, групи та історію чатів стерто з пам'яті.",
      defaultUser: "Боєць-"
    },
    en: {
      usbConnect: "🔌 CONNECT NODE VIA USB-C CABLE",
      usbConnectedNative: "✅ NODE CONNECTED VIA USB-C · 868 MHz FHSS",
      usbConnectedBridge: "✅ USB-C BRIDGE ACTIVE · 868 MHz FHSS",
      newGroupBtn: "+ Create",
      scanQrBtn: "📷 Scan QR",
      joinGroupBtn: "🔑 Code",
      searchPh: "Search groups...",
      profHint: "Tap to change callsign",
      nbrPrefix: "Neighbors: ",
      welcomeTitle: "Stealth Mesh Messenger",
      welcomeSub: "Select a group on the left, create a new one, or scan a QR invite to chat directly over 868 MHz LoRa with zero internet.",
      groupCodeBtn: "🔑 QR / Code",
      msgPh: "Write a message...",
      defaultChannelName: "Tactical Mesh Airwaves (868 MHz)",
      e2eBanner: "🔒 AES-256-GCM + 16-ch FHSS. Shared room code: ",
      toastNoUsb: "ESP32-C3 USB-C board not detected. Check your USB-C OTG cable.",
      toastPerm: "Approve USB access in the Android system dialog...",
      toastUsbOk: "ESP32-C3 node connected via USB-C!",
      toastKeySynced: "Group encryption key loaded into node RAM!",
      toastKeySavedOffline: "Group ready! Plug in your USB-C node to transmit over LoRa.",
      toastCodeShort: "Group code must be at least 8 characters.",
      toastCopied: "Group code copied!",
      toastDraft: "USB-C node not connected — message saved locally only.",
      toastWiped: "All keys, groups, and messages wiped from memory.",
      defaultUser: "Fighter-"
    }
  };

  const isHttpServer = (window.location.protocol === "http:" || window.location.protocol === "https:") &&
                       window.location.hostname !== "stealthmesh.local" &&
                       !window.AndroidUsbBridge;
  let lang = safeGet("smsh_lang") === "en" ? "en" : "uk";
  let senderName = safeGet("smsh_sender") || "";
  let transportMode = "none"; // "android_native" | "webserial" | "server"
  let isUsbConnected = false;
  let serialPort = null;
  let serialBuffer = "";
  let nativePollTimer = null;
  let activeGroupId = null;
  let lastSyncedKeyCode = "";
  let hardwareKeyVerified = false;
  let hardwareFhssSeed = -1;
  let usbWriteChain = Promise.resolve();

  // Local group state (works 100% offline in APK AND merges seamlessly with localhost server)
  // Map: group_id -> { group_id, name, code, member_token }
  let groupsMap = {};
  // Map: group_id -> Array<{ id, sender, body, created_at, rssi, hops, source_node, draft, quarantined, mine, system }>
  let localMessages = {};
  // Map: group_id -> { [callsign]: { callsign, source_node, rssi, hops, role, last_seen } }
  let groupMembers = {};
  let seenMsgIds = new Set();
  let stealthCfg = {
    ghost_mode: true,
    tx_dbm: 17,
    rf_profile: "REB",
    tod_enabled: false
  };

  function updateStealthBadge() {
    const el = document.getElementById("stealth-badge-label");
    if (!el) return;
    const roleIcon = stealthCfg.ghost_mode ? "🥷 Привид" : "📡 Ретр.";
    const profTxt = (stealthCfg.rf_profile === "STEALTH" || stealthCfg.rf_profile === 1) ? "SF7·55мс" : "SF9";
    const todTxt = stealthCfg.tod_enabled ? " · TOD" : "";
    const ramTxt = ramOnlyMode ? " · RAM" : "";
    el.textContent = "0 мВт Wi-Fi/BT · " + roleIcon + " · +" + stealthCfg.tx_dbm + "dBm · " + profTxt + todTxt + ramTxt;
  }

  function t(k) {
    return (I18N[lang] && I18N[lang][k]) || I18N.uk[k] || k;
  }

  function loadPersistedState() {
    let raw = safeGet("smsh_state_v2");
    if (!raw && !ramOnlyMode && window.AndroidUsbBridge && typeof window.AndroidUsbBridge.loadSecret === "function") {
      try { raw = window.AndroidUsbBridge.loadSecret() || ""; } catch (e) {}
    }
    if (raw && raw.startsWith("{")) {
      try {
        const parsed = JSON.parse(raw);
        if (parsed.sender) senderName = parsed.sender;
        if (parsed.groups && typeof parsed.groups === "object") groupsMap = parsed.groups;
        if (parsed.messages && typeof parsed.messages === "object") localMessages = parsed.messages;
        if (parsed.members && typeof parsed.members === "object") groupMembers = parsed.members;
      } catch (e) {}
    }
    if (!senderName) {
      senderName = t("defaultUser") + String(10 + Math.floor(Math.random() * 89));
      safeSet("smsh_sender", senderName);
    }
    if (!groupsMap["mesh-default"]) {
      groupsMap["mesh-default"] = {
        group_id: "mesh-default",
        name: t("defaultChannelName"),
        code: "STEALTH-868M",
        member_token: ""
      };
    }
    Object.keys(groupsMap).forEach(gid => recordGroupMember(gid, senderName, { role: "me" }));
    updateStealthBadge();
  }

  function persistAndroidVault() {
    if (ramOnlyMode) {
      try {
        window.localStorage.removeItem("smsh_state_v2");
        window.localStorage.removeItem("smsh_sender");
      } catch (e) {}
      if (window.AndroidUsbBridge && typeof window.AndroidUsbBridge.storeSecret === "function") {
        try { window.AndroidUsbBridge.storeSecret(""); } catch (e) {}
      }
      return;
    }
    const snapshot = JSON.stringify({
      sender: senderName,
      groups: groupsMap,
      messages: localMessages,
      members: groupMembers
    });
    try { window.localStorage.setItem("smsh_state_v2", snapshot); } catch (e) {}
    if (window.AndroidUsbBridge && typeof window.AndroidUsbBridge.storeSecret === "function") {
      try { window.AndroidUsbBridge.storeSecret(snapshot); } catch (e) {}
    }
  }

  function recordGroupMember(gid, callsign, meta) {
    const clean = String(callsign || "").trim().slice(0, 48);
    if (!gid || !clean) return;
    if (!groupMembers[gid]) groupMembers[gid] = {};
    const prev = groupMembers[gid][clean] || {};
    const info = meta || {};
    groupMembers[gid][clean] = {
      callsign: clean,
      source_node: info.source_node || prev.source_node || "",
      rssi: (typeof info.rssi === "number") ? info.rssi : prev.rssi,
      hops: (typeof info.hops === "number") ? info.hops : prev.hops,
      role: info.role || prev.role || "member",
      last_seen: info.last_seen || new Date().toISOString()
    };
  }

  function updateActiveChatHeader() {
    if (!activeGroupId || !groupsMap[activeGroupId]) return;
    const g = groupsMap[activeGroupId];
    recordGroupMember(activeGroupId, senderName, { role: "me" });
    const count = Object.keys(groupMembers[activeGroupId] || {}).length;
    const mBtn = document.getElementById("btn-members");
    if (mBtn) mBtn.textContent = "👥 " + count;
    const ramTag = hardwareKeyVerified
      ? ("🔑 RAM OK" + (hardwareFhssSeed >= 0 ? (" #" + hardwareFhssSeed) : ""))
      : (isUsbConnected ? "⏳ Синхр. ключа..." : "⚠️ Без USB");
    document.getElementById("active-chat-sub").textContent =
      ramTag + " · 👥 " + count + " · " + (g.code || "STEALTH-868M");
  }

  function renderMembersModal() {
    if (!activeGroupId) return;
    recordGroupMember(activeGroupId, senderName, { role: "me" });
    const box = document.getElementById("members-list-box");
    const list = Object.values(groupMembers[activeGroupId] || {}).sort((a, b) => {
      if (a.callsign === senderName) return -1;
      if (b.callsign === senderName) return 1;
      return String(b.last_seen || "").localeCompare(String(a.last_seen || ""));
    });
    box.replaceChildren();
    for (const m of list) {
      const row = document.createElement("div");
      row.className = "member-item";
      const av = document.createElement("div");
      av.className = "avatar sm";
      av.textContent = initials(m.callsign);
      const meta = document.createElement("div");
      meta.className = "member-meta";
      const nm = document.createElement("div");
      nm.className = "member-name";
      nm.textContent = m.callsign;
      const sub = document.createElement("div");
      sub.className = "member-sub";
      const parts = [];
      if (m.source_node) parts.push(m.source_node);
      if (typeof m.rssi === "number") parts.push(m.rssi + " dBm");
      if (typeof m.hops === "number" && m.hops > 0) parts.push(m.hops + " hop");
      if (m.last_seen) parts.push(String(m.last_seen).slice(11, 16));
      sub.textContent = parts.join(" · ") || (m.callsign === senderName ? "Цей пристрій" : "Додано до групи");
      meta.append(nm, sub);

      const badge = document.createElement("span");
      const isMe = m.callsign === senderName;
      badge.className = "member-badge" + (isMe ? " me" : "");
      badge.textContent = isMe
        ? (lang === "en" ? "You" : "Ви")
        : (m.role === "qr_inviter" ? "QR" : (typeof m.rssi === "number" ? "RF OK" : (lang === "en" ? "Member" : "Учасник")));
      row.append(av, meta, badge);
      box.appendChild(row);
    }
  }

  function initials(name) {
    const p = String(name || "?").trim().split(/\s+/);
    return ((p[0] ? p[0][0] : "?") + (p[1] ? p[1][0] : "")).toUpperCase();
  }

  function openModal(id) { document.getElementById(id).classList.add("open"); }
  function closeModal(id) { document.getElementById(id).classList.remove("open"); }
  document.querySelectorAll("[data-close]").forEach(btn => {
    btn.addEventListener("click", () => closeModal(btn.getAttribute("data-close")));
  });

  function applyI18n() {
    document.documentElement.lang = lang;
    document.getElementById("btn-lang").textContent = lang === "uk" ? "EN" : "UA";
    document.getElementById("btn-new-group").textContent = t("newGroupBtn");
    document.getElementById("btn-scan-qr-top").textContent = t("scanQrBtn");
    document.getElementById("btn-join-group").textContent = t("joinGroupBtn");
    document.getElementById("btn-empty-new").textContent = t("newGroupBtn");
    document.getElementById("btn-empty-scan").textContent = t("scanQrBtn");
    document.getElementById("btn-empty-join").textContent = t("joinGroupBtn");
    document.getElementById("chat-filter").placeholder = t("searchPh");
    document.getElementById("profile-sub-label").textContent = t("profHint");
    document.getElementById("welcome-title").textContent = t("welcomeTitle");
    document.getElementById("welcome-sub").textContent = t("welcomeSub");
    document.getElementById("btn-group-code").textContent = t("groupCodeBtn");
    document.getElementById("msg-input").placeholder = t("msgPh");
    document.getElementById("my-name-label").textContent = senderName;
    document.getElementById("my-avatar").textContent = initials(senderName);
    setUsbUi(isUsbConnected);
    renderGroupList();
    if (activeGroupId) {
      updateActiveChatHeader();
      renderMessages();
    }
  }

  function setUsbUi(connected, customText) {
    isUsbConnected = connected;
    if (!connected) {
      hardwareKeyVerified = false;
      lastSyncedKeyCode = "";
    }
    const btn = document.getElementById("usbConnectBtn");
    if (connected) {
      btn.classList.add("connected");
      btn.textContent = customText || (transportMode === "server" ? t("usbConnectedBridge") : t("usbConnectedNative"));
    } else {
      btn.classList.remove("connected");
      btn.textContent = t("usbConnect");
    }
    if (activeGroupId) updateActiveChatHeader();
  }

  const sleepMs = (ms) => new Promise(res => setTimeout(res, ms));

  // Serialized USB Serial command sender (prevents ESP32-C3 USB RX overrun during PBKDF2!)
  function sendRawUsbCommand(cmdLine, settleMs) {
    const payload = cmdLine.trim() + "\n";
    const pause = typeof settleMs === "number" ? settleMs : (cmdLine.startsWith("SECRET|") ? 260 : 45);
    const task = usbWriteChain.then(async () => {
      let ok = false;
      if (transportMode === "android_native" && window.AndroidUsbBridge && typeof window.AndroidUsbBridge.sendLine === "function") {
        try { ok = Boolean(window.AndroidUsbBridge.sendLine(payload)); } catch (e) { ok = false; }
      } else if (transportMode === "webserial" && serialPort && serialPort.writable) {
        const writer = serialPort.writable.getWriter();
        try {
          await writer.write(new TextEncoder().encode(payload));
          ok = true;
        } catch (e) {
          ok = false;
        } finally {
          writer.releaseLock();
        }
      }
      if (ok && pause > 0) await sleepMs(pause);
      return ok;
    });
    usbWriteChain = task.catch(() => {});
    return task;
  }

  // Sync active group's canonical encryption key into the attached ESP32-C3 RAM
  async function syncActiveGroupKeyToHardware(code, force) {
    const canon = normalizeGroupCode(code);
    if (!canon || canon.length < 8) return false;
    if (!force && hardwareKeyVerified && lastSyncedKeyCode === canon && (transportMode === "android_native" || transportMode === "webserial")) {
      return true;
    }
    if (transportMode === "android_native" || transportMode === "webserial") {
      hardwareKeyVerified = false;
      updateActiveChatHeader();
      if (await sendRawUsbCommand("SECRET|" + canon, 280)) {
        lastSyncedKeyCode = canon;
        return true;
      }
    }
    if (isHttpServer) {
      try {
        const r = await fetch("/api/hardware/secret", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ secret: canon })
        });
        if (r.ok) {
          const d = await r.json();
          if (d && d.provisioned) {
            lastSyncedKeyCode = canon;
            hardwareKeyVerified = true;
            updateActiveChatHeader();
            return true;
          }
        }
      } catch (e) {}
    }
    return false;
  }

  async function sendGroupPresence(gid, kind) {
    if (!gid || !groupsMap[gid]) return false;
    const cleanSender = senderName.trim().replace(/[|/]/g, "-") || "User";
    const g = groupsMap[gid];
    const body = "__SM_PRES__/" + kind + "/" + cleanSender;
    if (transportMode === "android_native" || transportMode === "webserial") {
      if (g.code && g.code.length >= 8) {
        await syncActiveGroupKeyToHardware(g.code, false);
        const wireCmd = gid === "mesh-default"
          ? ("SEND|mesh-default|" + cleanSender + "|BROADCAST|" + body)
          : ("SEND|" + gid + "|" + cleanSender + "|BROADCAST|" + body);
        return await sendRawUsbCommand(wireCmd, 60);
      }
    } else if (isHttpServer) {
      try {
        const headers = { "Content-Type": "application/json" };
        if (g.member_token) headers["X-Group-Token"] = g.member_token;
        const r = await fetch("/api/messages", {
          method: "POST",
          headers,
          body: JSON.stringify({ group_id: gid, sender: cleanSender, body })
        });
        return r.ok;
      } catch (e) {}
    }
    return false;
  }

  async function applyStealthConfigToHardware() {
    const unixNow = Math.floor(Date.now() / 1000);
    let sentUsb = false;
    if (transportMode === "android_native" || transportMode === "webserial") {
      const r1 = await sendRawUsbCommand(stealthCfg.ghost_mode ? "ROLE|GHOST" : "ROLE|RELAY");
      const r2 = await sendRawUsbCommand("POWER|" + stealthCfg.tx_dbm);
      const r3 = await sendRawUsbCommand("PROFILE|" + stealthCfg.rf_profile);
      const r4 = await sendRawUsbCommand(stealthCfg.tod_enabled ? ("TOD|1|" + unixNow) : "TOD|0");
      sentUsb = Boolean(r1 || r2 || r3 || r4);
    } else if (isHttpServer) {
      try {
        const r = await fetch("/api/hardware/stealth", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            ghost_mode: stealthCfg.ghost_mode,
            tx_dbm: stealthCfg.tx_dbm,
            rf_profile: stealthCfg.rf_profile,
            tod_enabled: stealthCfg.tod_enabled,
            unix_time: unixNow
          })
        });
        if (r.ok) {
          const st = await r.json();
          sentUsb = Boolean(st && st.connected);
        }
      } catch (e) {}
    }
    updateStealthBadge();
    return sentUsb;
  }

  function startNativeUsbPolling() {
    if (nativePollTimer) return;
    nativePollTimer = setInterval(() => {
      if (transportMode !== "android_native" || !window.AndroidUsbBridge) return;
      try {
        if (typeof window.AndroidUsbBridge.isConnected === "function" && !window.AndroidUsbBridge.isConnected()) {
          transportMode = "none";
          setUsbUi(false);
          return;
        }
        if (typeof window.AndroidUsbBridge.pollRead === "function") {
          const chunk = window.AndroidUsbBridge.pollRead();
          if (chunk && chunk.length > 0) feedSerialChunk(chunk);
        }
      } catch (e) {}
    }, 65);
  }

  function feedSerialChunk(chunk) {
    serialBuffer += chunk;
    let nl;
    while ((nl = serialBuffer.indexOf("\n")) !== -1) {
      const line = serialBuffer.slice(0, nl).trim();
      serialBuffer = serialBuffer.slice(nl + 1);
      if (line) handleSerialJson(line);
    }
  }
  window.onNativeUsbLine = function(line) {
    if (line) handleSerialJson(String(line).trim());
  };

  function handleSerialJson(line) {
    if (!line.startsWith("{")) return;
    try {
      const evt = JSON.parse(line);
      if (evt.event === "status") {
        const nbrs = Array.isArray(evt.neighbors) ? evt.neighbors.length : (evt.neighbors_online || 0);
        const rfFlag = evt.radio_ok === false ? "⚠️ SX1276 ERR · " : "";
        document.getElementById("nbr-count-label").textContent =
          rfFlag + "TX:" + (evt.tx_count || 0) + " RX:" + (evt.rx_count || 0) + " · " + t("nbrPrefix") + nbrs;
        if (typeof evt.ghost_mode === "boolean") stealthCfg.ghost_mode = evt.ghost_mode;
        if (typeof evt.tx_dbm === "number") stealthCfg.tx_dbm = evt.tx_dbm;
        if (typeof evt.rf_profile === "number") stealthCfg.rf_profile = evt.rf_profile === 1 ? "STEALTH" : "REB";
        if (typeof evt.tod_fhss === "boolean") stealthCfg.tod_enabled = evt.tod_fhss;
        if (typeof evt.key_provisioned === "boolean") hardwareKeyVerified = evt.key_provisioned;
        updateStealthBadge();
        setUsbUi(true);
        if (evt.key_provisioned === false) {
          const curCode = (activeGroupId && groupsMap[activeGroupId] && groupsMap[activeGroupId].code) || "STEALTH-868M";
          syncActiveGroupKeyToHardware(curCode, true);
        }
      } else if (evt.event === "provisioned") {
        hardwareKeyVerified = true;
        if (typeof evt.fhss_seed === "number") hardwareFhssSeed = evt.fhss_seed;
        if (activeGroupId) updateActiveChatHeader();
        showToast(t("toastKeySynced") + " (FHSS #" + evt.fhss_seed + ")", "ok");
      } else if (evt.event === "rx") {
        let gid = (evt.group || "mesh-default").trim() || "mesh-default";
        const sender = evt.sender || evt.src || "Node";
        const body = evt.msg || evt.body || "";
        if (!body || evt.dst === "BEACON" || body.startsWith("BCN|")) return;
        const msgId = evt.id || evt.msg_id || (gid + "-" + sender + "-" + Date.now());
        if (seenMsgIds.has(msgId)) return;
        seenMsgIds.add(msgId);

        // AES-256-GCM decryption already proved the sender holds our exact active group key!
        // Route into the matching known group or active room rather than spawning a stray orphan room.
        if (!groupsMap[gid]) {
          if (activeGroupId && groupsMap[activeGroupId]) {
            gid = activeGroupId;
          } else {
            groupsMap[gid] = { group_id: gid, name: "Радіогрупа " + gid.slice(-6), code: lastSyncedKeyCode || "", member_token: "" };
          }
        }

        // Handle encrypted Group Roster Presence frames (__SM_PRES__/JOIN|PING|HERE/<callsign>)
        if (body.startsWith("__SM_PRES__/")) {
          const p = body.split("/");
          const kind = (p[1] || "").toUpperCase();
          const peerCs = (p[2] || sender || "Node").trim();
          recordGroupMember(gid, peerCs, {
            source_node: evt.src || "",
            rssi: typeof evt.rssi === "number" ? evt.rssi : undefined,
            hops: evt.hops || 1,
            role: "radio_online"
          });
          if (kind === "JOIN" && peerCs !== senderName) {
            if (!localMessages[gid]) localMessages[gid] = [];
            localMessages[gid].push({
              id: msgId,
              sender: peerCs,
              body: "👋 " + peerCs + (lang === "en" ? " joined the group" : " приєднався до групи"),
              created_at: new Date().toISOString(),
              system: true
            });
          }
          if ((kind === "JOIN" || kind === "PING") && peerCs !== senderName) {
            const jitter = 320 + Math.floor(Math.random() * 580);
            setTimeout(() => { sendGroupPresence(gid, "HERE"); }, jitter);
          }
          persistAndroidVault();
          renderGroupList();
          if (activeGroupId === gid) {
            updateActiveChatHeader();
            renderMessages();
            if (document.getElementById("modal-members").classList.contains("open")) renderMembersModal();
          }
          return;
        }

        recordGroupMember(gid, sender, {
          source_node: evt.src || "",
          rssi: typeof evt.rssi === "number" ? evt.rssi : undefined,
          hops: evt.hops || 1,
          role: "radio_online"
        });
        if (!localMessages[gid]) localMessages[gid] = [];
        localMessages[gid].push({
          id: msgId,
          sender: sender,
          body: body,
          created_at: new Date().toISOString(),
          rssi: evt.rssi,
          hops: evt.hops || 1,
          source_node: evt.src,
          mine: false
        });
        persistAndroidVault();
        renderGroupList();
        if (activeGroupId === gid) {
          updateActiveChatHeader();
          renderMessages();
        }
      }
    } catch (e) {}
  }

  async function connectUsbNode() {
    if (window.AndroidUsbBridge && typeof window.AndroidUsbBridge.connectUsb === "function") {
      let rc = 0;
      try { rc = window.AndroidUsbBridge.connectUsb(); } catch (e) { rc = -1; }
      if (rc === true || rc === 1) {
        transportMode = "android_native";
        setUsbUi(true);
        startNativeUsbPolling();
        showToast(t("toastUsbOk"), "ok");
        await sendRawUsbCommand("CALLSIGN|" + senderName);
        await applyStealthConfigToHardware();
        const curCode = activeGroupId && groupsMap[activeGroupId] ? groupsMap[activeGroupId].code : "STEALTH-868M";
        if (curCode) await syncActiveGroupKeyToHardware(curCode);
        await sendRawUsbCommand("STATUS");
        return;
      }
      if (rc === 2) {
        showToast(t("toastPerm"), "warn");
        let tries = 0;
        const timer = setInterval(async () => {
          tries++;
          if (tries > 8 || isUsbConnected) { clearInterval(timer); return; }
          try {
            const r2 = window.AndroidUsbBridge.connectUsb();
            if (r2 === true || r2 === 1) {
              clearInterval(timer);
              transportMode = "android_native";
              setUsbUi(true);
              startNativeUsbPolling();
              showToast(t("toastUsbOk"), "ok");
              await sendRawUsbCommand("CALLSIGN|" + senderName);
              await applyStealthConfigToHardware();
              const curCode = activeGroupId && groupsMap[activeGroupId] ? groupsMap[activeGroupId].code : "STEALTH-868M";
              if (curCode) await syncActiveGroupKeyToHardware(curCode);
              await sendRawUsbCommand("STATUS");
            }
          } catch (e) {}
        }, 1200);
        return;
      }
      showToast(t("toastNoUsb"), "warn");
      return;
    }

    if (isHttpServer) {
      try {
        const r = await fetch("/api/hardware/connect", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ serial_port: "" })
        });
        if (r.ok) {
          const st = await r.json();
          if (st && st.connected) {
            transportMode = "server";
            setUsbUi(true);
            showToast(t("toastUsbOk"), "ok");
            await applyStealthConfigToHardware();
            const curCode = activeGroupId && groupsMap[activeGroupId] ? groupsMap[activeGroupId].code : "STEALTH-868M";
            if (curCode) await syncActiveGroupKeyToHardware(curCode);
            return;
          }
        }
      } catch (e) {}
    }

    if ("serial" in navigator && !isHttpServer) {
      try {
        serialPort = await navigator.serial.requestPort();
        await serialPort.open({ baudRate: 115200 });
        transportMode = "webserial";
        setUsbUi(true);
        (async () => {
          const dec = new TextDecoder();
          while (serialPort && serialPort.readable) {
            const reader = serialPort.readable.getReader();
            try {
              while (true) {
                const { value, done } = await reader.read();
                if (done) break;
                if (value) feedSerialChunk(dec.decode(value, { stream: true }));
              }
            } catch (e) { break; } finally { reader.releaseLock(); }
          }
          setUsbUi(false);
        })();
        showToast(t("toastUsbOk"), "ok");
        await sendRawUsbCommand("CALLSIGN|" + senderName);
        const curCode = activeGroupId && groupsMap[activeGroupId] ? groupsMap[activeGroupId].code : "STEALTH-868M";
        if (curCode) await syncActiveGroupKeyToHardware(curCode);
        await sendRawUsbCommand("STATUS");
        return;
      } catch (e) {}
    }

    showToast(t("toastNoUsb"), "warn");
  }

  function renderGroupList() {
    const box = document.getElementById("chat-list");
    const filter = (document.getElementById("chat-filter").value || "").trim().toLowerCase();
    box.replaceChildren();

    const entries = Object.values(groupsMap).filter(g => !filter || g.name.toLowerCase().includes(filter) || (g.code || "").toLowerCase().includes(filter));
    for (const g of entries) {
      const item = document.createElement("div");
      item.className = "chat-item" + (g.group_id === activeGroupId ? " active" : "");
      item.addEventListener("click", () => selectGroup(g.group_id));

      const av = document.createElement("div");
      av.className = "avatar";
      av.textContent = initials(g.name);

      const meta = document.createElement("div");
      meta.className = "chat-item-meta";

      const top = document.createElement("div");
      top.className = "chat-item-top";

      const title = document.createElement("div");
      title.className = "chat-item-title";
      title.textContent = g.name;
      top.appendChild(title);

      if (g.code) {
        const badge = document.createElement("span");
        badge.className = "chat-badge";
        badge.textContent = g.code.slice(0, 10);
        top.appendChild(badge);
      }

      const msgs = localMessages[g.group_id] || [];
      const last = msgs.length > 0 ? msgs[msgs.length - 1] : null;
      const sub = document.createElement("div");
      sub.className = "chat-item-sub";
      sub.textContent = last ? (last.sender + ": " + last.body) : "🔒 AES-256 · Натисніть, щоб відкрити";

      meta.append(top, sub);
      item.append(av, meta);
      box.appendChild(item);
    }
  }

  async function selectGroup(gid, opts) {
    const g = groupsMap[gid];
    if (!g) return;
    const skipKeySync = Boolean(opts && opts.skipKeySync);
    activeGroupId = gid;
    recordGroupMember(gid, senderName, { role: "me" });
    document.getElementById("app-root").classList.add("chat-open");
    document.getElementById("no-chat-selected").style.display = "none";
    document.getElementById("active-chat-view").style.display = "flex";
    document.getElementById("active-chat-title").textContent = g.name;
    document.getElementById("active-chat-avatar").textContent = initials(g.name);
    updateActiveChatHeader();

    renderGroupList();
    renderMessages();

    if (!skipKeySync && isHttpServer && gid !== "mesh-default" && g.code && g.code.length >= 8) {
      try {
        const res = await fetch("/api/groups/code", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ code: g.code, name: g.name || null, callsign: senderName })
        });
        if (res.ok) {
          const data = await res.json();
          if (data && data.member_token) {
            g.member_token = data.member_token;
            persistAndroidVault();
          }
        }
      } catch (e) {}
    } else if (!skipKeySync && g.code && g.code.length >= 8) {
      await syncActiveGroupKeyToHardware(g.code, false);
    }
    if (isHttpServer) {
      await fetchServerMessages(gid);
    }
  }

  function renderMessages() {
    if (!activeGroupId) return;
    const g = groupsMap[activeGroupId] || {};
    const box = document.getElementById("messages");
    box.replaceChildren();

    const notice = document.createElement("div");
    notice.className = "e2e-notice";
    notice.textContent = t("e2eBanner") + (g.code || "STEALTH-868M");
    box.appendChild(notice);

    const list = localMessages[activeGroupId] || [];
    for (const m of list) {
      if (m.system) {
        const sp = document.createElement("div");
        sp.className = "sys-pill";
        sp.textContent = m.body;
        box.appendChild(sp);
        continue;
      }
      const isMine = (typeof m.mine === "boolean")
        ? m.mine
        : (!m.source_node && String(m.sender || "").trim().toLowerCase() === senderName.trim().toLowerCase());
      const row = document.createElement("div");
      row.className = "msg-row " + (isMine ? "mine" : "theirs");

      if (!isMine) {
        const av = document.createElement("div");
        av.className = "avatar sm";
        av.textContent = initials(m.sender);
        row.appendChild(av);
      }

      const bubble = document.createElement("div");
      bubble.className = "bubble" + (m.quarantined ? " quarantined" : "") + (m.draft ? " draft" : "");

      if (!isMine) {
        const sLbl = document.createElement("div");
        sLbl.className = "sender-label";
        sLbl.textContent = (m.quarantined ? "⚠️ " : "") + (m.source_node ? (m.sender + " · " + m.source_node) : m.sender);
        bubble.appendChild(sLbl);
      }

      const txt = document.createElement("div");
      txt.className = "msg-text";
      txt.textContent = m.body;

      const time = document.createElement("div");
      time.className = "msg-time";
      const hhmm = (m.created_at || "").slice(11, 16) || new Date().toTimeString().slice(0, 5);
      const hopTxt = (m.hops && m.hops > 1) ? (" · " + m.hops + " hops") : "";
      const rssiTxt = (!isMine && m.rssi) ? (" · " + m.rssi + " dBm") : "";
      const statusTxt = m.draft ? " · ⚠️ локально" : (isMine ? " ✓✓" : "");
      time.textContent = hhmm + hopTxt + rssiTxt + statusTxt;

      bubble.append(txt, time);
      row.appendChild(bubble);
      box.appendChild(row);
    }
    box.scrollTop = box.scrollHeight;
  }

  async function joinOrCreateGroupByCode(rawInput, customName) {
    const parsed = parseGroupInvite(rawInput);
    const cleanCode = parsed.code;
    if (cleanCode.length < 8) {
      showToast(t("toastCodeShort"), "warn");
      return;
    }
    let gid = deriveGroupId(cleanCode);
    const existing = groupsMap[gid];
    const requestedName = String(customName || parsed.name || "").trim();
    let finalName = requestedName || (existing && existing.name) || ("Група " + cleanCode.slice(0, 8));
    let memberToken = "";

    if (isHttpServer) {
      try {
        const res = await fetch("/api/groups/code", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ code: cleanCode, name: requestedName || null, callsign: senderName })
        });
        if (res.ok) {
          const data = await res.json();
          gid = data.group_id || gid;
          finalName = data.name || finalName;
          memberToken = data.member_token || "";
        }
      } catch (e) {}
    }

    groupsMap[gid] = {
      group_id: gid,
      name: finalName,
      code: cleanCode,
      member_token: memberToken || (existing && existing.member_token) || ""
    };
    if (!localMessages[gid]) localMessages[gid] = [];
    recordGroupMember(gid, senderName, { role: "me" });
    if (parsed.inviter && parsed.inviter !== senderName) {
      recordGroupMember(gid, parsed.inviter, { role: "qr_inviter" });
    }
    persistAndroidVault();

    const hwSynced = await syncActiveGroupKeyToHardware(cleanCode, true);
    await selectGroup(gid, { skipKeySync: true });
    if (hwSynced) {
      sendGroupPresence(gid, "JOIN");
    }
    showToast(
      hwSynced
        ? ("✅ " + finalName + " (" + cleanCode + ") — " + t("toastKeySynced"))
        : ("✅ " + finalName + " (" + cleanCode + ") — " + t("toastKeySavedOffline")),
      hwSynced ? "ok" : "warn"
    );
  }

  async function fetchServerMessages(gid) {
    if (!isHttpServer || !gid) return;
    const g = groupsMap[gid];
    const headers = {};
    if (g && g.member_token) headers["X-Group-Token"] = g.member_token;
    try {
      const r = await fetch("/api/messages?group_id=" + encodeURIComponent(gid), { headers });
      if (r.ok) {
        const list = await r.json();
        if (Array.isArray(list)) {
          localMessages[gid] = list;
          list.forEach(m => {
            if (m.id) seenMsgIds.add(m.id);
            if (m.sender) recordGroupMember(gid, m.sender, { source_node: m.source_node, rssi: m.rssi, hops: m.hops });
          });
          if (activeGroupId === gid) renderMessages();
          renderGroupList();
        }
      }
      const mr = await fetch("/api/groups/members?group_id=" + encodeURIComponent(gid), { headers });
      if (mr.ok) {
        const mlist = await mr.json();
        if (Array.isArray(mlist)) {
          mlist.forEach(m => { if (m && m.callsign) recordGroupMember(gid, m.callsign, m); });
          if (activeGroupId === gid) {
            updateActiveChatHeader();
            if (document.getElementById("modal-members").classList.contains("open")) renderMembersModal();
          }
        }
      }
    } catch (e) {}
  }

  // Event Bindings
  document.getElementById("usbConnectBtn").addEventListener("click", connectUsbNode);

  document.getElementById("btn-lang").addEventListener("click", () => {
    lang = lang === "uk" ? "en" : "uk";
    safeSet("smsh_lang", lang);
    applyI18n();
  });

  document.getElementById("btn-back").addEventListener("click", () => {
    document.getElementById("app-root").classList.remove("chat-open");
  });

  function openCreateGroupModal() {
    document.getElementById("input-group-name").value = "";
    document.getElementById("input-create-code").value = randomGroupCode();
    openModal("modal-create");
  }
  document.getElementById("btn-new-group").addEventListener("click", openCreateGroupModal);
  document.getElementById("btn-empty-new").addEventListener("click", openCreateGroupModal);
  document.getElementById("btn-gen-code").addEventListener("click", () => {
    document.getElementById("input-create-code").value = randomGroupCode();
  });

  document.getElementById("form-create").addEventListener("submit", async (e) => {
    e.preventDefault();
    const name = document.getElementById("input-group-name").value.trim();
    const code = document.getElementById("input-create-code").value.trim();
    if (!name) return;
    closeModal("modal-create");
    await joinOrCreateGroupByCode(code, name);
  });

  function openJoinGroupModal() {
    document.getElementById("input-join-token").value = "";
    document.getElementById("input-join-name").value = "";
    openModal("modal-join");
  }
  document.getElementById("btn-join-group").addEventListener("click", openJoinGroupModal);
  document.getElementById("btn-empty-join").addEventListener("click", openJoinGroupModal);

  document.getElementById("form-join").addEventListener("submit", async (e) => {
    e.preventDefault();
    const code = document.getElementById("input-join-token").value.trim();
    const name = document.getElementById("input-join-name").value.trim();
    closeModal("modal-join");
    await joinOrCreateGroupByCode(code, name);
  });

  // -------------------------------------------------------------------------
  // Built-in Offline QR Scanner (Live Camera + BarcodeDetector + Pure-JS + Photo)
  // -------------------------------------------------------------------------
  let qrStream = null;
  let qrScanTimer = null;
  let qrPhotoPollTimer = null;
  let qrBarcodeDetector = null;
  if (typeof window.BarcodeDetector === "function") {
    try { qrBarcodeDetector = new window.BarcodeDetector({ formats: ["qr_code"] }); } catch (e) {}
  }

  function stopQrScanner() {
    if (qrScanTimer) { clearInterval(qrScanTimer); qrScanTimer = null; }
    if (qrPhotoPollTimer) { clearInterval(qrPhotoPollTimer); qrPhotoPollTimer = null; }
    if (qrStream) {
      try { qrStream.getTracks().forEach(tr => tr.stop()); } catch (e) {}
      qrStream = null;
    }
    const vid = document.getElementById("qr-video");
    if (vid) vid.srcObject = null;
    closeModal("modal-qr-scan");
  }

  async function decodeQrFromImageElement(img) {
    if (qrBarcodeDetector) {
      try {
        const codes = await qrBarcodeDetector.detect(img);
        if (codes && codes.length > 0 && codes[0].rawValue) {
          if (await handleDecodedQrText(codes[0].rawValue)) return true;
        }
      } catch (e2) {}
    }
    const cnv = document.getElementById("qr-scan-canvas");
    const nw = img.naturalWidth || img.width || 480;
    const nh = img.naturalHeight || img.height || 480;
    const sw = Math.min(640, nw);
    const sh = Math.max(40, Math.round(nh * (sw / nw)));
    cnv.width = sw; cnv.height = sh;
    const cctx = cnv.getContext("2d", { willReadFrequently: true });
    cctx.drawImage(img, 0, 0, sw, sh);
    const text = decodeQrFromImageData(cctx.getImageData(0, 0, sw, sh));
    if (text && await handleDecodedQrText(text)) return true;
    return false;
  }

  function launchNativeAndroidCameraCapture() {
    const statusEl = document.getElementById("qr-scan-status");
    if (!window.AndroidUsbBridge || typeof window.AndroidUsbBridge.captureQrPhoto !== "function") {
      return false;
    }
    let ok = false;
    try { ok = Boolean(window.AndroidUsbBridge.captureQrPhoto()); } catch (e) {}
    if (!ok) return false;
    statusEl.textContent = "Сфотографуйте QR-код зблизька і підтвердіть фото...";
    if (qrPhotoPollTimer) clearInterval(qrPhotoPollTimer);
    qrPhotoPollTimer = setInterval(async () => {
      if (!document.getElementById("modal-qr-scan").classList.contains("open")) {
        clearInterval(qrPhotoPollTimer);
        qrPhotoPollTimer = null;
        return;
      }
      let b64 = "";
      try { b64 = window.AndroidUsbBridge.pollQrPhoto() || ""; } catch (e) {}
      if (!b64) return;
      clearInterval(qrPhotoPollTimer);
      qrPhotoPollTimer = null;
      statusEl.textContent = "Розпізнавання QR-коду...";
      try {
        const img = new Image();
        await new Promise((res, rej) => { img.onload = res; img.onerror = rej; img.src = "data:image/jpeg;base64," + b64; });
        const decoded = await decodeQrFromImageElement(img);
        if (!decoded) {
          statusEl.textContent = "QR не розпізнано — наведіть ближче, щоб QR займав центр кадру, і натисніть «🖼️ Сфотографувати»";
        }
      } catch (e) {
        statusEl.textContent = "Помилка читання фото з камери.";
      }
    }, 300);
    return true;
  }

  async function handleDecodedQrText(rawText) {
    const parsed = parseGroupInvite(rawText);
    if (!parsed.code || parsed.code.length < 8) {
      document.getElementById("qr-scan-status").textContent = "QR знайдено, але це не код Stealth Mesh";
      return false;
    }
    stopQrScanner();
    try { if (navigator.vibrate) navigator.vibrate(60); } catch (e) {}
    await joinOrCreateGroupByCode(rawText, "");
    return true;
  }

  async function startLiveQrCamera() {
    const statusEl = document.getElementById("qr-scan-status");
    if (!navigator.mediaDevices || typeof navigator.mediaDevices.getUserMedia !== "function") {
      if (launchNativeAndroidCameraCapture()) return;
      statusEl.textContent = "Жива камера недоступна — натисніть «🖼️ Сфотографувати / з фото»";
      return;
    }
    try {
      qrStream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: "environment" }, width: { ideal: 720 }, height: { ideal: 720 } },
        audio: false
      });
      const vid = document.getElementById("qr-video");
      vid.srcObject = qrStream;
      await vid.play();
      statusEl.textContent = lang === "en" ? "Point camera at group QR code..." : "Наведіть камеру на QR-код групи...";
      const cnv = document.getElementById("qr-scan-canvas");
      const cctx = cnv.getContext("2d", { willReadFrequently: true });
      let busy = false;
      qrScanTimer = setInterval(async () => {
        if (busy || !vid.videoWidth || !vid.videoHeight) return;
        busy = true;
        try {
          if (qrBarcodeDetector) {
            const codes = await qrBarcodeDetector.detect(vid);
            if (codes && codes.length > 0 && codes[0].rawValue) {
              if (await handleDecodedQrText(codes[0].rawValue)) return;
            }
          }
          const sw = Math.min(480, vid.videoWidth);
          const sh = Math.round(vid.videoHeight * (sw / vid.videoWidth));
          cnv.width = sw; cnv.height = sh;
          cctx.drawImage(vid, 0, 0, sw, sh);
          const text = decodeQrFromImageData(cctx.getImageData(0, 0, sw, sh));
          if (text) await handleDecodedQrText(text);
        } catch (e) {} finally {
          busy = false;
        }
      }, 220);
    } catch (err) {
      if (launchNativeAndroidCameraCapture()) return;
      statusEl.textContent = "Немає доступу до камери — дозвольте камеру або натисніть «🖼️ Сфотографувати / з фото»";
    }
  }

  async function openQrScanner() {
    closeModal("modal-join");
    openModal("modal-qr-scan");
    const statusEl = document.getElementById("qr-scan-status");
    statusEl.textContent = lang === "en" ? "Starting camera..." : "Запуск камери...";
    if (window.AndroidUsbBridge && typeof window.AndroidUsbBridge.requestCameraPermission === "function") {
      let granted = false;
      try { granted = Boolean(window.AndroidUsbBridge.requestCameraPermission()); } catch (e) {}
      if (!granted) {
        statusEl.textContent = "Підтвердіть дозвіл на камеру у вікні Android...";
        let tries = 0;
        const waitPerm = setInterval(() => {
          tries++;
          let ok = false;
          try { ok = Boolean(window.AndroidUsbBridge.requestCameraPermission()); } catch (e) {}
          if (ok || tries > 10 || !document.getElementById("modal-qr-scan").classList.contains("open")) {
            clearInterval(waitPerm);
            if (ok && document.getElementById("modal-qr-scan").classList.contains("open")) startLiveQrCamera();
          }
        }, 900);
        return;
      }
    }
    await startLiveQrCamera();
  }

  document.getElementById("btn-scan-qr-top").addEventListener("click", openQrScanner);
  document.getElementById("btn-empty-scan").addEventListener("click", openQrScanner);
  document.getElementById("btn-join-open-qr").addEventListener("click", openQrScanner);
  document.getElementById("btn-qr-close").addEventListener("click", stopQrScanner);
  document.getElementById("btn-qr-photo").addEventListener("click", () => {
    if (launchNativeAndroidCameraCapture()) return;
    document.getElementById("qr-file-input").click();
  });
  document.getElementById("qr-file-input").addEventListener("change", async (e) => {
    const file = e.target.files && e.target.files[0];
    e.target.value = "";
    if (!file) return;
    const statusEl = document.getElementById("qr-scan-status");
    statusEl.textContent = "Розпізнавання QR з фото...";
    try {
      const img = new Image();
      const url = URL.createObjectURL(file);
      await new Promise((res, rej) => { img.onload = res; img.onerror = rej; img.src = url; });
      const ok = await decodeQrFromImageElement(img);
      URL.revokeObjectURL(url);
      if (ok) return;
      statusEl.textContent = "QR-код на фото не розпізнано — наведіть ближче або введіть код вручну.";
    } catch (err) {
      statusEl.textContent = "Не вдалося прочитати зображення.";
    }
  });

  document.getElementById("btn-members").addEventListener("click", () => {
    if (!activeGroupId) return;
    renderMembersModal();
    openModal("modal-members");
  });

  document.getElementById("btn-ping-members").addEventListener("click", async () => {
    if (!activeGroupId) return;
    const ok = await sendGroupPresence(activeGroupId, "PING");
    showToast(
      ok
        ? "📡 Запит позивних відправлено в групу — учасники з’являться за 1–2 с"
        : "⚠️ Підключіть USB-C плату для опитування учасників по радіо",
      ok ? "ok" : "warn"
    );
  });

  document.getElementById("btn-group-code").addEventListener("click", () => {
    if (!activeGroupId) return;
    const g = groupsMap[activeGroupId] || {};
    const code = normalizeGroupCode(g.code || "STEALTH-868M");
    const cleanName = String(g.name || "Group").replace(/\|/g, " ").slice(0, 24);
    const cleanMe = String(senderName || "User").replace(/\|/g, " ").slice(0, 20);
    const qrPayload = "SMG1|" + code + "|" + cleanName + "|" + cleanMe;
    document.getElementById("invite-code-box").textContent = code;
    document.getElementById("input-active-code").value = code;
    const qrWrap = document.getElementById("qr-svg-wrap");
    const svg = renderOfflineQrSvg(qrPayload) || renderOfflineQrSvg("SMG1|" + code);
    qrWrap.innerHTML = svg;
    openModal("modal-invite");
  });

  document.getElementById("btn-sync-code").addEventListener("click", async () => {
    if (!activeGroupId) return;
    const newCode = normalizeGroupCode(document.getElementById("input-active-code").value);
    if (newCode.length < 8) {
      showToast(t("toastCodeShort"), "warn");
      return;
    }
    if (activeGroupId === "mesh-default") {
      groupsMap["mesh-default"].code = newCode;
      persistAndroidVault();
      document.getElementById("invite-code-box").textContent = newCode;
      const ok = await syncActiveGroupKeyToHardware(newCode, true);
      updateActiveChatHeader();
      closeModal("modal-invite");
      showToast(ok ? t("toastKeySynced") : t("toastKeySavedOffline"), ok ? "ok" : "warn");
    } else {
      const curName = groupsMap[activeGroupId] ? groupsMap[activeGroupId].name : "";
      closeModal("modal-invite");
      await joinOrCreateGroupByCode(newCode, curName);
    }
  });

  document.getElementById("btn-copy-code").addEventListener("click", async () => {
    const txt = document.getElementById("invite-code-box").textContent || "";
    try { await navigator.clipboard.writeText(txt); } catch (e) {}
    showToast(t("toastCopied") + " (" + txt + ")", "ok");
  });

  document.getElementById("btn-profile").addEventListener("click", () => {
    document.getElementById("input-sender-name").value = senderName;
    openModal("modal-profile");
  });

  document.getElementById("btn-stealth-top").addEventListener("click", () => {
    document.getElementById("select-stealth-role").value = stealthCfg.ghost_mode ? "GHOST" : "RELAY";
    document.getElementById("select-stealth-power").value = String(stealthCfg.tx_dbm || 17);
    document.getElementById("select-stealth-profile").value = stealthCfg.rf_profile === "STEALTH" ? "STEALTH" : "REB";
    document.getElementById("check-stealth-tod").checked = Boolean(stealthCfg.tod_enabled);
    document.getElementById("check-ram-only").checked = Boolean(ramOnlyMode);
    openModal("modal-stealth");
  });

  document.getElementById("btn-preset-max-stealth").addEventListener("click", () => {
    document.getElementById("select-stealth-role").value = "GHOST";
    document.getElementById("select-stealth-power").value = "2";
    document.getElementById("select-stealth-profile").value = "STEALTH";
    document.getElementById("check-stealth-tod").checked = true;
    document.getElementById("check-ram-only").checked = true;
  });

  document.getElementById("form-stealth").addEventListener("submit", async (e) => {
    e.preventDefault();
    stealthCfg.ghost_mode = document.getElementById("select-stealth-role").value !== "RELAY";
    stealthCfg.tx_dbm = parseInt(document.getElementById("select-stealth-power").value, 10) || 17;
    stealthCfg.rf_profile = document.getElementById("select-stealth-profile").value === "STEALTH" ? "STEALTH" : "REB";
    stealthCfg.tod_enabled = Boolean(document.getElementById("check-stealth-tod").checked);
    ramOnlyMode = Boolean(document.getElementById("check-ram-only").checked);
    persistAndroidVault();
    closeModal("modal-stealth");
    const hwOk = await applyStealthConfigToHardware();
    showToast(
      hwOk
        ? "🛡️ Режим радіомаскування застосовано до плати!"
        : "🛡️ Налаштування стелсу збережено (будуть передані при підключенні USB-C).",
      hwOk ? "ok" : "warn"
    );
  });

  document.getElementById("form-profile").addEventListener("submit", async (e) => {
    e.preventDefault();
    const v = document.getElementById("input-sender-name").value.trim();
    if (!v) return;
    const oldName = senderName;
    senderName = v;
    Object.keys(groupMembers).forEach(gid => {
      if (groupMembers[gid] && groupMembers[gid][oldName] && groupMembers[gid][oldName].role === "me") {
        delete groupMembers[gid][oldName];
      }
      recordGroupMember(gid, senderName, { role: "me" });
    });
    safeSet("smsh_sender", senderName);
    await sendRawUsbCommand("CALLSIGN|" + senderName);
    closeModal("modal-profile");
    applyI18n();
  });

  document.getElementById("btn-wipe-top").addEventListener("click", async () => {
    if (window.AndroidUsbBridge && typeof window.AndroidUsbBridge.wipeSecrets === "function") {
      try { window.AndroidUsbBridge.wipeSecrets(); } catch (e) {}
    } else {
      await sendRawUsbCommand("WIPE");
    }
    safeClear();
    groupsMap = {};
    localMessages = {};
    groupMembers = {};
    seenMsgIds.clear();
    activeGroupId = null;
    lastSyncedKeyCode = "";
    hardwareKeyVerified = false;
    loadPersistedState();
    document.getElementById("app-root").classList.remove("chat-open");
    document.getElementById("active-chat-view").style.display = "none";
    document.getElementById("no-chat-selected").style.display = "flex";
    applyI18n();
    showToast(t("toastWiped"), "warn");
  });

  document.getElementById("chat-filter").addEventListener("input", renderGroupList);

  document.getElementById("send-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!activeGroupId) return;
    const inp = document.getElementById("msg-input");
    const cleanBody = (inp.value || "").trim().replace(/\|/g, "/");
    if (!cleanBody) return;
    inp.value = "";

    const cleanSender = senderName.trim().replace(/\|/g, "-") || "User";
    const g = groupsMap[activeGroupId] || {};
    if (g.code && g.code.length >= 8 && (transportMode === "android_native" || transportMode === "webserial")) {
      // Ensure hardware holds the exact active group's key before transmitting
      await syncActiveGroupKeyToHardware(g.code, false);
      // Direct USB-C OTG LoRa transmission (uses SEND|mesh-default|... or SEND|grp-...|...)
      const wireCmd = activeGroupId === "mesh-default"
        ? ("SEND|mesh-default|" + cleanSender + "|BROADCAST|" + cleanBody)
        : ("SEND|" + activeGroupId + "|" + cleanSender + "|BROADCAST|" + cleanBody);
      const sentOk = await sendRawUsbCommand(wireCmd, 50);
      if (sentOk) {
        recordGroupMember(activeGroupId, cleanSender, { role: "me" });
        if (!localMessages[activeGroupId]) localMessages[activeGroupId] = [];
        localMessages[activeGroupId].push({
          id: "tx-" + Date.now(),
          sender: cleanSender,
          body: cleanBody,
          created_at: new Date().toISOString(),
          mine: true
        });
        persistAndroidVault();
        renderMessages();
        renderGroupList();
        return;
      }
    }

    if (isHttpServer) {
      try {
        const headers = { "Content-Type": "application/json" };
        if (g.member_token) headers["X-Group-Token"] = g.member_token;
        let r = await fetch("/api/messages", {
          method: "POST",
          headers,
          body: JSON.stringify({ group_id: activeGroupId, sender: cleanSender, body: cleanBody })
        });
        if (!r.ok && activeGroupId !== "mesh-default" && g.code && g.code.length >= 8) {
          const syncRes = await fetch("/api/groups/code", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ code: g.code, name: g.name || null })
          });
          if (syncRes.ok) {
            const syncData = await syncRes.json();
            if (syncData && syncData.member_token) {
              g.member_token = syncData.member_token;
              headers["X-Group-Token"] = g.member_token;
              persistAndroidVault();
            }
            r = await fetch("/api/messages", {
              method: "POST",
              headers,
              body: JSON.stringify({ group_id: activeGroupId, sender: cleanSender, body: cleanBody })
            });
          }
        }
        if (r.ok) {
          await fetchServerMessages(activeGroupId);
          return;
        }
      } catch (e) {}
    }

    // Offline local preview when no USB node is connected
    if (!localMessages[activeGroupId]) localMessages[activeGroupId] = [];
    localMessages[activeGroupId].push({
      id: "draft-" + Date.now(),
      sender: cleanSender,
      body: cleanBody,
      created_at: new Date().toISOString(),
      draft: true
    });
    persistAndroidVault();
    renderMessages();
    renderGroupList();
    showToast(t("toastDraft"), "warn");
  });

  // Startup initialization
  loadPersistedState();
  applyI18n();

  // Handle #code=... QR deep link if opened via browser QR scan
  if (window.location.hash.startsWith("#code=")) {
    const c = decodeURIComponent(window.location.hash.slice(6)).trim();
    window.history.replaceState({}, "", window.location.pathname);
    if (c.length >= 8) joinOrCreateGroupByCode(c, "");
  }

  // Auto-connect Android USB if already granted, or poll server state on localhost
  if (window.AndroidUsbBridge && typeof window.AndroidUsbBridge.isConnected === "function") {
    try {
      if (window.AndroidUsbBridge.isConnected()) {
        transportMode = "android_native";
        setUsbUi(true);
        startNativeUsbPolling();
        (async () => {
          await sendRawUsbCommand("CALLSIGN|" + senderName);
          await applyStealthConfigToHardware();
          const curCode = activeGroupId && groupsMap[activeGroupId] ? groupsMap[activeGroupId].code : "STEALTH-868M";
          if (curCode) await syncActiveGroupKeyToHardware(curCode, true);
          await sendRawUsbCommand("STATUS");
        })();
      }
    } catch (e) {}
  } else if (isHttpServer) {
    (async () => {
      try {
        const r = await fetch("/api/groups");
        if (r.ok) {
          const srvGroups = await r.json();
          if (Array.isArray(srvGroups)) {
            srvGroups.forEach(sg => {
              if (!groupsMap[sg.group_id]) {
                groupsMap[sg.group_id] = { group_id: sg.group_id, name: sg.name, code: "", member_token: "" };
              }
            });
            renderGroupList();
          }
        }
      } catch (e) {}
    })();

    setInterval(async () => {
      if (transportMode !== "android_native" && transportMode !== "webserial") {
        try {
          const stRes = await fetch("/api/hardware/status");
          if (stRes.ok) {
            const st = await stRes.json();
            const nbrs = Array.isArray(st.neighbors) ? st.neighbors.length : 0;
            const seedTxt = (typeof st.fhss_seed === "number" && st.fhss_seed >= 0) ? ("#" + st.fhss_seed + " · ") : "";
            const rfErr = (st.connected && st.radio_ok === false) ? "⚠️ SX1276 ERR · " : "";
            document.getElementById("nbr-count-label").textContent =
              rfErr + seedTxt + "TX:" + (st.tx_count || 0) + " RX:" + (st.rx_count || 0) + " · " + t("nbrPrefix") + nbrs;
            if (st.connected) {
              if (typeof st.ghost_mode === "boolean") stealthCfg.ghost_mode = st.ghost_mode;
              if (typeof st.tx_dbm === "number") stealthCfg.tx_dbm = st.tx_dbm;
              if (typeof st.rf_profile === "number") stealthCfg.rf_profile = st.rf_profile === 1 ? "STEALTH" : "REB";
              if (typeof st.tod_fhss === "boolean") stealthCfg.tod_enabled = st.tod_fhss;
              updateStealthBadge();
              transportMode = "server";
              setUsbUi(true);
            }
          }
          const gRes = await fetch("/api/groups");
          if (gRes.ok) {
            const srvGroups = await gRes.json();
            if (Array.isArray(srvGroups)) {
              let added = false;
              srvGroups.forEach(sg => {
                if (!groupsMap[sg.group_id]) {
                  groupsMap[sg.group_id] = { group_id: sg.group_id, name: sg.name, code: "", member_token: "" };
                  added = true;
                }
              });
              if (added) renderGroupList();
            }
          }
          if (activeGroupId) await fetchServerMessages(activeGroupId);
        } catch (e) {}
      }
    }, 1600);
  }

  // Open default group automatically on desktop so screen isn't empty
  if (window.innerWidth > 780 && !activeGroupId) {
    selectGroup("mesh-default");
  }
})();
</script>
</body>
</html>
"""
