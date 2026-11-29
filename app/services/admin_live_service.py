"""Live Hardware-Only Admin Discovery, LPI Stealth Probe Tracking, and k-of-n Quorum Service.

Unlike NetworkSandboxService (used strictly for offline routing/EW unit tests),
LiveAdminService contains ZERO simulated or pre-populated nodes. Every node and link
shown in ``/admin`` originates exclusively from:
1. A physical ESP32-C3 + SX1276 gateway attached over USB-C Serial,
2. Remote rear-echelon sector gateways reporting over authenticated HTTPS, or
3. Physical relay nodes explicitly registered into the k-of-n encrypted location vault.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import re
import secrets
import threading
import time

from monitoring.diagnostics import RelayNodeTelemetry, evaluate_relay_health
from security.threshold_quorum import MultiAdminVault, normalize_sector_id

_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9._\-\u0400-\u04FF ]{1,48}$")


def _clean_node_id(raw: str, fallback: str = "Node") -> str:
    cleaned = (raw or "").strip()[:48]
    if not cleaned or not _SAFE_ID_RE.match(cleaned):
        cleaned = re.sub(r"[^A-Za-z0-9._\-\u0400-\u04FF ]", "", cleaned).strip()[:48]
    return cleaned or fallback


@dataclass(slots=True)
class LiveNodeRecord:
    """Real physical gateway or mesh relay node observed over 868 MHz LoRa."""

    node_id: str
    role: str = "relay"  # "gateway" | "relay"
    ephemeral_rf_id: str = ""
    sector_id: str = "sector-default"
    gateway_id: str = ""
    rssi_dbm: int = 0
    snr_db: float = 0.0
    hops: int = 0
    rx_packets: int = 0
    battery_mv: int = 0
    battery_pct: int = 100
    temp_c: int = 25
    relay_count: int = 0
    radio_ok: bool = True
    first_seen_ts: float = field(default_factory=time.time)
    last_seen_ts: float = 0.0
    last_probe_nonce: str = ""
    last_probe_rtt_ms: int = 0


@dataclass(slots=True)
class LiveLinkRecord:
    """Real observed RF link between a gateway (or relay) and a discovered physical node."""

    source: str
    target: str
    rssi_dbm: int
    snr_db: float
    hops: int
    rx_packets: int
    updated_at: float


class LiveAdminService:
    """Manage strictly real discovered mesh nodes, LPI stealth probes, and k-of-n encrypted coordinates."""

    PROBE_JITTER_WINDOW_SEC = 10.0

    def __init__(
        self,
        *,
        stale_timeout_sec: int = 300,
        unlock_ttl_sec: float = 900.0,
    ) -> None:
        if stale_timeout_sec < 10:
            raise ValueError("stale_timeout_sec must be at least 10 seconds")
        self._lock = threading.RLock()
        self._stale_timeout_sec = int(stale_timeout_sec)
        self.vault = MultiAdminVault(default_unlock_ttl_sec=unlock_ttl_sec)
        self._nodes: dict[str, LiveNodeRecord] = {}
        self._links: dict[tuple[str, str], LiveLinkRecord] = {}
        self._active_probe_nonce: str = ""
        self._active_probe_started_at: float = 0.0
        self._active_probe_sector: str = "all"
        self._probe_history_count: int = 0
        self._pending_gateway_probes: dict[str, str] = {}

    def record_gateway_heartbeat(
        self,
        gateway_id: str,
        *,
        sector_id: str = "sector-default",
        radio_ok: bool = True,
        battery_mv: int = 0,
        battery_pct: int = 100,
        temp_c: int = 25,
        relay_count: int = 0,
    ) -> None:
        """Register or refresh a physical USB/sector LoRa gateway controller."""
        gw = _clean_node_id(gateway_id, "GW-01")
        if gw == "LOCAL-SIM":
            return
        sec = normalize_sector_id(sector_id)
        now = time.time()
        with self._lock:
            rec = self._nodes.get(gw)
            if rec is None:
                rec = LiveNodeRecord(
                    node_id=gw,
                    role="gateway",
                    ephemeral_rf_id=gw,
                    sector_id=sec,
                    gateway_id=gw,
                    hops=0,
                    first_seen_ts=now,
                )
                self._nodes[gw] = rec
            rec.role = "gateway"
            rec.sector_id = sec
            rec.radio_ok = bool(radio_ok)
            if battery_mv > 0:
                rec.battery_mv = int(battery_mv)
                rec.battery_pct = max(0, min(100, int(battery_pct)))
            rec.temp_c = int(temp_c)
            rec.relay_count = max(rec.relay_count, int(relay_count))
            rec.last_seen_ts = now

    def record_rf_observation(
        self,
        gateway_id: str,
        rf_source_id: str,
        *,
        callsign: str | None = None,
        sector_id: str = "sector-default",
        rssi_dbm: int = -75,
        snr_db: float = 8.0,
        hops: int = 1,
        battery_mv: int | None = None,
        battery_pct: int | None = None,
        temp_c: int | None = None,
        relay_count: int | None = None,
        probe_nonce: str | None = None,
    ) -> dict[str, object]:
        """Record a genuine over-the-air packet/beacon/telemetry/probe_ack from a physical node."""
        gw = _clean_node_id(gateway_id, "GW-LOCAL")
        rf_id = _clean_node_id(rf_source_id, "Node")
        canonical_id = _clean_node_id(callsign, rf_id) if (callsign and callsign.strip()) else rf_id
        sec = normalize_sector_id(sector_id)
        now = time.time()

        with self._lock:
            if gw != "LOCAL-SIM" and gw not in self._nodes:
                self._nodes[gw] = LiveNodeRecord(
                    node_id=gw,
                    role="gateway",
                    ephemeral_rf_id=gw,
                    sector_id=sec,
                    gateway_id=gw,
                    hops=0,
                    first_seen_ts=now,
                    last_seen_ts=now,
                )

            rec = self._nodes.get(canonical_id)
            if rec is None:
                rec = LiveNodeRecord(
                    node_id=canonical_id,
                    role="relay",
                    ephemeral_rf_id=rf_id,
                    sector_id=sec,
                    gateway_id=gw,
                    first_seen_ts=now,
                )
                self._nodes[canonical_id] = rec

            rec.ephemeral_rf_id = rf_id
            rec.gateway_id = gw
            if sec != "sector-default" or not rec.sector_id:
                rec.sector_id = sec
            rec.rssi_dbm = int(rssi_dbm)
            rec.snr_db = round(float(snr_db), 2)
            rec.hops = max(1, int(hops))
            rec.rx_packets += 1
            rec.last_seen_ts = now

            if battery_mv is not None and battery_mv > 0:
                rec.battery_mv = int(battery_mv)
            if battery_pct is not None:
                rec.battery_pct = max(0, min(100, int(battery_pct)))
            if temp_c is not None:
                rec.temp_c = int(temp_c)
            if relay_count is not None:
                rec.relay_count = max(0, int(relay_count))

            if probe_nonce:
                clean_nonce = probe_nonce.strip()[:16]
                rec.last_probe_nonce = clean_nonce
                if self._active_probe_nonce and clean_nonce == self._active_probe_nonce and self._active_probe_started_at > 0:
                    rec.last_probe_rtt_ms = max(1, int((now - self._active_probe_started_at) * 1000.0))

            if gw != "LOCAL-SIM" and gw != canonical_id:
                edge_key = (gw, canonical_id) if gw < canonical_id else (canonical_id, gw)
                prev_link = self._links.get(edge_key)
                pkt_cnt = (prev_link.rx_packets + 1) if prev_link else 1
                self._links[edge_key] = LiveLinkRecord(
                    source=gw,
                    target=canonical_id,
                    rssi_dbm=int(rssi_dbm),
                    snr_db=round(float(snr_db), 2),
                    hops=max(1, int(hops)),
                    rx_packets=pkt_cnt,
                    updated_at=now,
                )

            return {"node_id": canonical_id, "gateway_id": gw, "hops": rec.hops, "rssi_dbm": rec.rssi_dbm}

    def start_lpi_probe(self, *, sector_id: str = "all") -> dict[str, object]:
        """Create a new ultra-short LPI stealth probe challenge nonce for local & remote gateways."""
        clean_sec = "all" if not sector_id or sector_id.strip().lower() == "all" else normalize_sector_id(sector_id)
        nonce = secrets.token_hex(4)  # 8 hex chars -> 12-byte plaintext "PRB|<8hex>"
        now = time.time()
        with self._lock:
            self._active_probe_nonce = nonce
            self._active_probe_started_at = now
            self._active_probe_sector = clean_sec
            self._probe_history_count += 1
            for node in self._nodes.values():
                if node.role == "gateway":
                    if clean_sec == "all" or node.sector_id == clean_sec:
                        self._pending_gateway_probes[node.node_id] = nonce
            # Also queue under wildcard for newly connecting remote gateways within 15s
            self._pending_gateway_probes["*"] = nonce
        return {
            "probe_nonce": nonce,
            "sector_id": clean_sec,
            "started_at": now,
            "wire_payload_bytes": 12,
            "jitter_window_ms": [650, 5200],
            "soldier_visible": False,
        }

    def pop_pending_probe_for_gateway(self, gateway_id: str, *, sector_id: str = "sector-default") -> str | None:
        """Allow a remote rear-echelon sector gateway to fetch any pending LPI probe nonce."""
        gw = _clean_node_id(gateway_id, "GW-REMOTE")
        sec = normalize_sector_id(sector_id)
        now = time.time()
        with self._lock:
            if self._active_probe_started_at <= 0 or (now - self._active_probe_started_at) > 20.0:
                self._pending_gateway_probes.clear()
                return None
            if self._active_probe_sector not in ("all", sec):
                return None
            nonce = self._pending_gateway_probes.pop(gw, None)
            if nonce is None and "*" in self._pending_gateway_probes:
                nonce = self._pending_gateway_probes.pop("*", None)
            return nonce

    def ingest_gateway_report(self, payload: dict[str, object]) -> dict[str, object]:
        """Ingest discovered nodes, telemetry, and probe ACKs pushed by a remote rear-echelon gateway."""
        if not isinstance(payload, dict):
            raise TypeError("gateway report must be a JSON object")
        gw_id = _clean_node_id(str(payload.get("gateway_id", "")), "")
        if not gw_id:
            raise ValueError("gateway_id is required")
        sec = normalize_sector_id(str(payload.get("sector_id", "sector-default")))
        radio_ok = bool(payload.get("radio_ok", True))
        batt_mv = int(payload.get("battery_mv", 0)) if isinstance(payload.get("battery_mv"), (int, float)) else 0
        batt_pct = int(payload.get("battery_pct", 100)) if isinstance(payload.get("battery_pct"), (int, float)) else 100
        temp_c = int(payload.get("temp_c", 25)) if isinstance(payload.get("temp_c"), (int, float)) else 25
        relay_cnt = int(payload.get("relay_count", 0)) if isinstance(payload.get("relay_count"), (int, float)) else 0

        self.record_gateway_heartbeat(
            gw_id,
            sector_id=sec,
            radio_ok=radio_ok,
            battery_mv=batt_mv,
            battery_pct=batt_pct,
            temp_c=temp_c,
            relay_count=relay_cnt,
        )

        ingested = 0
        raw_obs = payload.get("observations", [])
        if not isinstance(raw_obs, list) or len(raw_obs) > 64:
            raise ValueError("observations must be a list of at most 64 items")
        for item in raw_obs:
            if not isinstance(item, dict):
                continue
            src = str(item.get("node_id", "")).strip()
            if not src:
                continue
            cs = str(item.get("callsign", "")).strip() or None
            rssi = int(item.get("rssi_dbm", -75))
            snr = float(item.get("snr_db", 8.0))
            hops = int(item.get("hops", 1))
            bmv = int(item["battery_mv"]) if isinstance(item.get("battery_mv"), (int, float)) else None
            bpct = int(item["battery_pct"]) if isinstance(item.get("battery_pct"), (int, float)) else None
            tc = int(item["temp_c"]) if isinstance(item.get("temp_c"), (int, float)) else None
            rc = int(item["relay_count"]) if isinstance(item.get("relay_count"), (int, float)) else None
            pnonce = str(item.get("probe_nonce", "")).strip() or None
            self.record_rf_observation(
                gw_id,
                src,
                callsign=cs,
                sector_id=sec,
                rssi_dbm=rssi,
                snr_db=snr,
                hops=hops,
                battery_mv=bmv,
                battery_pct=bpct,
                temp_c=tc,
                relay_count=rc,
                probe_nonce=pnonce,
            )
            ingested += 1

        pending_probe = self.pop_pending_probe_for_gateway(gw_id, sector_id=sec)
        return {
            "gateway_id": gw_id,
            "sector_id": sec,
            "ingested_observations": ingested,
            "pending_probe_nonce": pending_probe,
        }

    def register_node_location(
        self,
        node_id: str,
        *,
        lat: float,
        lon: float,
        sector_id: str = "sector-default",
        label: str = "",
        share_tokens: list[str] | None = None,
    ) -> dict[str, object]:
        """Store AES-256-GCM encrypted GPS coordinates in the k-of-n vault and ensure node tracking."""
        clean_id = _clean_node_id(node_id, "")
        if not clean_id:
            raise ValueError("node_id is required")
        sec = normalize_sector_id(sector_id)
        res = self.vault.store_node_location(
            clean_id,
            lat=lat,
            lon=lon,
            sector_id=sec,
            label=label,
            share_tokens=share_tokens,
        )
        with self._lock:
            if clean_id not in self._nodes:
                # Registered physical relay node awaiting first RF check-in
                self._nodes[clean_id] = LiveNodeRecord(
                    node_id=clean_id,
                    role="relay",
                    ephemeral_rf_id="",
                    sector_id=sec,
                    last_seen_ts=0.0,
                )
            else:
                self._nodes[clean_id].sector_id = sec
        return res

    def clear_stale_unregistered(self) -> dict[str, object]:
        """Clear transient history while preserving quorum-registered relay nodes."""
        with self._lock:
            keep: dict[str, LiveNodeRecord] = {}
            for nid, rec in self._nodes.items():
                loc = self.vault.get_node_location_view(nid)
                if loc.get("has_encrypted_location"):
                    rec.last_seen_ts = 0.0
                    rec.last_probe_nonce = ""
                    keep[nid] = rec
            self._nodes = keep
            self._links.clear()
        return self.get_live_state()

    def get_live_state(self, *, local_hw_status: dict[str, object] | None = None) -> dict[str, object]:
        """Return strictly real discovered hardware nodes, links, probe states, and quorum status."""
        if isinstance(local_hw_status, dict) and local_hw_status.get("connected"):
            gw_id = str(local_hw_status.get("gateway_node_id") or "").strip()
            if gw_id and gw_id != "LOCAL-SIM":
                self.record_gateway_heartbeat(
                    gw_id,
                    radio_ok=bool(local_hw_status.get("radio_ok", False)),
                    relay_count=int(local_hw_status.get("relay_count", 0)),  # type: ignore[arg-type]
                )

        now = time.time()
        quorum_info = self.vault.status()

        with self._lock:
            probe_nonce = self._active_probe_nonce
            probe_started = self._active_probe_started_at
            probe_elapsed = (now - probe_started) if probe_started > 0 else -1.0

            nodes_out: list[dict[str, object]] = []
            alive_count = 0
            silent_count = 0
            warning_count = 0

            for nid in sorted(self._nodes):
                rec = self._nodes[nid]
                ever_seen = rec.last_seen_ts > 0.0
                age_sec = max(0, int(now - rec.last_seen_ts)) if ever_seen else 999999
                available = ever_seen and (age_sec <= self._stale_timeout_sec)

                # Evaluate probe response status
                if not probe_nonce:
                    probe_state = "idle"
                elif rec.role == "gateway":
                    probe_state = "gateway_controller"
                elif (
                    rec.last_probe_nonce == probe_nonce
                    or (ever_seen and rec.last_seen_ts >= probe_started)
                ):
                    probe_state = "verified_alive"
                    available = True
                elif 0.0 <= probe_elapsed <= self.PROBE_JITTER_WINDOW_SEC:
                    probe_state = "awaiting_jitter"
                else:
                    probe_state = "probe_silent"
                    available = False

                if rec.role == "gateway":
                    health_status = "healthy" if (available and rec.radio_ok) else "offline_replace"
                    action_uk = "Шлюзовий контролер активний" if health_status == "healthy" else "Шлюз офлайн / перевірте USB або RFM95W"
                    action_en = "Gateway controller online" if health_status == "healthy" else "Gateway offline / check USB or RFM95W"
                else:
                    diag = evaluate_relay_health(
                        RelayNodeTelemetry(
                            node_id=rec.node_id,
                            available=available,
                            battery_mv=rec.battery_mv if rec.battery_mv > 0 else 3980,
                            battery_pct=rec.battery_pct,
                            temp_c=rec.temp_c,
                            relay_count=rec.relay_count,
                            last_seen_age_sec=age_sec if ever_seen else self._stale_timeout_sec + 1,
                        ),
                        stale_timeout_sec=self._stale_timeout_sec,
                    )
                    health_status = str(diag["status"])
                    action_uk = str(diag["action_uk"])
                    action_en = str(diag["action_en"])

                if health_status == "offline_replace":
                    silent_count += 1
                elif health_status in ("low_battery", "thermal_warning"):
                    warning_count += 1
                    alive_count += 1
                else:
                    alive_count += 1

                loc_view = self.vault.get_node_location_view(rec.node_id)
                eff_sector = str(loc_view.get("sector_id") or rec.sector_id or "sector-default")

                nodes_out.append(
                    {
                        "node_id": rec.node_id,
                        "ephemeral_rf_id": rec.ephemeral_rf_id,
                        "role": rec.role,
                        "sector_id": eff_sector,
                        "gateway_id": rec.gateway_id,
                        "available": available,
                        "ever_seen": ever_seen,
                        "status": health_status,
                        "probe_state": probe_state,
                        "last_probe_rtt_ms": rec.last_probe_rtt_ms,
                        "rssi_dbm": rec.rssi_dbm,
                        "snr_db": rec.snr_db,
                        "hops": rec.hops,
                        "rx_packets": rec.rx_packets,
                        "battery_mv": rec.battery_mv,
                        "battery_pct": rec.battery_pct,
                        "voltage_v": round(rec.battery_mv / 1000.0, 2) if rec.battery_mv > 0 else None,
                        "temp_c": rec.temp_c,
                        "relay_count": rec.relay_count,
                        "last_seen_age_sec": age_sec if ever_seen else None,
                        "action_uk": action_uk,
                        "action_en": action_en,
                        "has_encrypted_location": bool(loc_view["has_encrypted_location"]),
                        "coords_unlocked": bool(loc_view["coords_unlocked"]),
                        "lat": loc_view["lat"],
                        "lon": loc_view["lon"],
                        "label": loc_view["label"],
                    }
                )

            links_out: list[dict[str, object]] = []
            for lnk in self._links.values():
                link_age = max(0, int(now - lnk.updated_at))
                if link_age <= self._stale_timeout_sec * 2:
                    links_out.append(
                        {
                            "source": lnk.source,
                            "target": lnk.target,
                            "rssi_dbm": lnk.rssi_dbm,
                            "snr_db": lnk.snr_db,
                            "hops": lnk.hops,
                            "rx_packets": lnk.rx_packets,
                            "age_sec": link_age,
                            "active": link_age <= self._stale_timeout_sec,
                        }
                    )

            return {
                "nodes": nodes_out,
                "links": links_out,
                "summary": {
                    "total_nodes": len(nodes_out),
                    "alive_nodes": alive_count,
                    "warning_nodes": warning_count,
                    "silent_nodes": silent_count,
                    "active_links": sum(1 for item in links_out if item["active"]),
                },
                "probe": {
                    "active_nonce": probe_nonce or None,
                    "sector_id": self._active_probe_sector,
                    "elapsed_sec": round(probe_elapsed, 1) if probe_elapsed >= 0 else None,
                    "awaiting_jitter": 0.0 <= probe_elapsed <= self.PROBE_JITTER_WINDOW_SEC,
                    "total_sent": self._probe_history_count,
                },
                "quorum": quorum_info,
                "hardware": local_hw_status or {},
            }
