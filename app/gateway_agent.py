"""Rear-echelon USB-LoRa Gateway Forwarder Agent for Cloud-Hosted Stealth Mesh Admin.

Connects a physical ESP32-C3 + RFM95W (SX1276) gateway over wired USB-C Serial in a
rear bunker (with Starlink/Internet) to a remote ``/admin`` server over HTTPS:
- Pushes strictly real discovered LoRa nodes, link RSSI/SNR/hops, battery telemetry,
  and LPI Stealth Probe ACKs to ``POST /api/admin/gateway/report``.
- Receives pending ``PROBE|<nonce>`` commands from the server and transmits them
  into the local 868 MHz LoRa mesh sector.
- Never forwards soldier chat message contents to the admin server.
"""

from __future__ import annotations

import argparse
import json
import os
import select
import sys
import time
from urllib.error import URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from radio.hardware_bridge import _configure_posix_serial, _validate_serial_port
from security.threshold_quorum import normalize_sector_id


def parse_serial_event_for_report(line: str) -> tuple[dict[str, object] | None, dict[str, object] | None]:
    """Extract (gateway_status_patch, node_observation) from one ESP32-C3 JSON serial line."""
    raw = (line or "").strip()
    if not raw.startswith("{"):
        return None, None
    try:
        ev = json.loads(raw)
    except json.JSONDecodeError:
        return None, None
    if not isinstance(ev, dict):
        return None, None

    kind = str(ev.get("event", ""))
    if kind == "status":
        gw_patch: dict[str, object] = {
            "gateway_id": str(ev.get("node_id", "GW-USB")),
            "radio_ok": bool(ev.get("radio_ok", False)),
            "key_provisioned": bool(ev.get("key_provisioned", False)),
            "battery_mv": int(ev.get("batt_mv", 0)),
            "battery_pct": int(ev.get("batt_pct", 100)),
            "temp_c": int(ev.get("temp_c", 25)),
            "relay_count": int(ev.get("relay_count", 0)),
        }
        return gw_patch, None

    if kind in ("beacon", "rx"):
        src = str(ev.get("src", "")).strip()
        if not src:
            return None, None
        return None, {
            "node_id": src,
            "rssi_dbm": int(ev.get("rssi", -75)),
            "snr_db": float(ev.get("snr", 8.0)),
            "hops": int(ev.get("hops", 1)),
        }

    if kind == "telemetry":
        src = str(ev.get("src", "")).strip()
        parts = str(ev.get("raw", "")).strip().split("|")
        if not src or len(parts) < 6 or parts[0] != "TLM":
            return None, None
        return None, {
            "node_id": src,
            "callsign": parts[1],
            "rssi_dbm": int(ev.get("rssi", -75)),
            "snr_db": float(ev.get("snr", 8.0)),
            "hops": int(ev.get("hops", 1)),
            "battery_mv": int(parts[2]),
            "battery_pct": int(parts[3]),
            "temp_c": int(parts[4]),
            "relay_count": int(parts[5]),
        }

    if kind == "probe_ack":
        src = str(ev.get("src", "")).strip()
        parts = str(ev.get("raw", "")).strip().split("|")
        if not src or len(parts) < 7 or parts[0] != "ACK":
            return None, None
        return None, {
            "node_id": src,
            "callsign": parts[1],
            "probe_nonce": parts[2],
            "rssi_dbm": int(ev.get("rssi", -75)),
            "snr_db": float(ev.get("snr", 8.0)),
            "hops": int(ev.get("hops", 1)),
            "battery_mv": int(parts[3]),
            "battery_pct": int(parts[4]),
            "temp_c": int(parts[5]),
            "relay_count": int(parts[6]),
        }

    return None, None


def _validate_server_url(raw_url: str) -> str:
    cleaned = (raw_url or "").strip().rstrip("/")
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("https", "http") or not parsed.netloc:
        raise ValueError("server URL must start with https:// (or http:// for localhost testing)")
    return f"{parsed.scheme}://{parsed.netloc}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Stealth Mesh Rear-Echelon USB-LoRa Gateway Agent")
    parser.add_argument("--server", required=True, help="Remote Admin server base URL (e.g. https://mesh-admin.example.com)")
    parser.add_argument("--token", default=os.environ.get("STEALTH_MESH_GATEWAY_TOKEN", ""), help="Gateway ingest token")
    parser.add_argument("--sector", default="sector-default", help="Sector identifier (e.g. sector-north)")
    parser.add_argument("--serial", default="/dev/ttyACM0", help="USB serial port of ESP32-C3 gateway")
    parser.add_argument("--secret", default=os.environ.get("STEALTH_MESH_SECRET", ""), help="RAM-only LoRa mesh secret (>=8 chars)")
    args = parser.parse_args(argv)

    server_url = _validate_server_url(args.server)
    sector_id = normalize_sector_id(args.sector)
    serial_port = _validate_serial_port(args.serial)
    token = args.token.strip()
    if not token:
        print("Error: --token or STEALTH_MESH_GATEWAY_TOKEN is required", file=sys.stderr)
        return 2

    print(f"[GatewayAgent] Connecting USB gateway {serial_port} -> {server_url} (sector={sector_id})")
    fd: int | None = None
    buf = b""
    gw_state: dict[str, object] = {"gateway_id": f"GW-{sector_id.upper()[:12]}", "radio_ok": False}
    queued_obs: list[dict[str, object]] = []
    last_push = 0.0

    try:
        while True:
            if fd is None:
                try:
                    fd = os.open(serial_port, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
                    _configure_posix_serial(fd)
                    if len(args.secret.strip()) >= 8:
                        os.write(fd, f"SECRET|{args.secret.strip()}\n".encode("utf-8"))
                except OSError:
                    time.sleep(1.5)
                    continue

            try:
                rlist, _, _ = select.select([fd], [], [], 0.3)
                if rlist:
                    chunk = os.read(fd, 512)
                    if not chunk:
                        os.close(fd)
                        fd = None
                        continue
                    buf += chunk
                    while b"\n" in buf:
                        raw_line, buf = buf.split(b"\n", 1)
                        gw_patch, obs = parse_serial_event_for_report(raw_line.decode("utf-8", errors="replace"))
                        if gw_patch:
                            if not gw_patch.get("key_provisioned") and len(args.secret.strip()) >= 8:
                                os.write(fd, f"SECRET|{args.secret.strip()}\n".encode("utf-8"))
                            gw_state.update(gw_patch)
                        if obs and len(queued_obs) < 64:
                            queued_obs.append(obs)
            except OSError:
                if fd is not None:
                    try:
                        os.close(fd)
                    except OSError:
                        pass
                    fd = None
                continue

            now = time.monotonic()
            if queued_obs or (now - last_push >= 4.0):
                last_push = now
                body = json.dumps(
                    {
                        "gateway_id": gw_state.get("gateway_id", "GW-USB"),
                        "sector_id": sector_id,
                        "radio_ok": bool(gw_state.get("radio_ok", False)),
                        "battery_mv": gw_state.get("battery_mv", 0),
                        "battery_pct": gw_state.get("battery_pct", 100),
                        "temp_c": gw_state.get("temp_c", 25),
                        "relay_count": gw_state.get("relay_count", 0),
                        "observations": queued_obs[:64],
                    }
                ).encode("utf-8")
                req = Request(
                    f"{server_url}/api/admin/gateway/report",
                    data=body,
                    headers={
                        "Content-Type": "application/json",
                        "X-Gateway-Token": token,
                    },
                    method="POST",
                )
                try:
                    with urlopen(req, timeout=4.0) as resp:
                        reply = json.loads(resp.read().decode("utf-8"))
                        queued_obs.clear()
                        probe_nonce = reply.get("pending_probe_nonce")
                        if isinstance(probe_nonce, str) and probe_nonce and fd is not None:
                            os.write(fd, f"PROBE|{probe_nonce}\n".encode("utf-8"))
                            print(f"[GatewayAgent] Dispatched LPI Stealth Probe ({probe_nonce}) to {sector_id}")
                except (URLError, TimeoutError, ValueError, OSError):
                    pass
    except KeyboardInterrupt:
        if fd is not None:
            os.close(fd)
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
