"""Unit tests for k-of-n Shamir Quorum, Sector Compartmentalization, Live Admin, and LPI Probe."""

from __future__ import annotations

import json
import re
import secrets
import shutil
import subprocess
import tempfile
import threading
import unittest
from urllib.request import ProxyHandler, Request, build_opener

from app.gateway_agent import parse_serial_event_for_report
from app.main import _BoundedHTTPServer, _Handler
from app.services.admin_live_service import LiveAdminService
from app.services.group_service import GroupService
from app.services.status_service import NetworkSandboxService
from app.ui.network_view import NETWORK_VIEW_HTML
from radio.hardware_bridge import HardwareNodeBridge
from security.threshold_quorum import (
    KeyShare,
    MultiAdminVault,
    reconstruct_secret_key,
    split_secret_key,
)


class ThresholdQuorumTests(unittest.TestCase):
    def test_shamir_split_and_reconstruct_exact_256bit_keys(self) -> None:
        for raw_key in (b"\x00" * 32, b"\xff" * 32, secrets.token_bytes(32)):
            shares_2of3 = split_secret_key(raw_key, 2, 3)
            self.assertEqual(len(shares_2of3), 3)
            self.assertEqual(reconstruct_secret_key([shares_2of3[0], shares_2of3[2]]), raw_key)
            self.assertEqual(reconstruct_secret_key([shares_2of3[1], shares_2of3[2]]), raw_key)

            # Single officer share MUST fail
            with self.assertRaises(ValueError):
                reconstruct_secret_key([shares_2of3[0]])

        shares_3of5 = split_secret_key(secrets.token_bytes(32), 3, 5)
        with self.assertRaises(ValueError):
            reconstruct_secret_key(shares_3of5[:2])

    def test_corrupted_share_detected_by_checksum(self) -> None:
        key = secrets.token_bytes(32)
        shares = split_secret_key(key, 2, 3)
        tampered = shares[0][:-1] + ("0" if shares[0][-1] != "0" else "1")
        with self.assertRaises(ValueError):
            KeyShare.decode(tampered)

    def test_multi_admin_vault_sector_compartmentalization_and_lock(self) -> None:
        vault = MultiAdminVault(default_unlock_ttl_sec=600.0)
        init_res = vault.initialize_quorum(2, 3, keep_unlocked_sec=300.0)
        shares = list(init_res["shares"])  # type: ignore[arg-type]

        vault.store_node_location(
            "Relay-North-01",
            lat=50.4501,
            lon=30.5234,
            sector_id="sector-north",
            label="Ridge Oak #4",
        )
        vault.store_node_location(
            "Relay-East-02",
            lat=49.9935,
            lon=36.2304,
            sector_id="sector-east",
            label="Tower B",
        )

        # Immediately lock vault -> zero coordinates exposed in RAM
        vault.lock()
        self.assertFalse(vault.status()["unlocked"])
        self.assertIsNone(vault.get_node_location_view("Relay-North-01")["lat"])
        self.assertIsNone(vault.get_node_location_view("Relay-East-02")["lat"])

        # Unlocking ONLY sector-north reveals Relay-North-01 while keeping sector-east sealed!
        vault.unlock([shares[0], shares[2]], sector_id="sector-north", ttl_sec=120.0)
        north_view = vault.get_node_location_view("Relay-North-01")
        east_view = vault.get_node_location_view("Relay-East-02")
        self.assertTrue(north_view["coords_unlocked"])
        self.assertAlmostEqual(float(north_view["lat"]), 50.4501, places=5)  # type: ignore[arg-type]
        self.assertFalse(east_view["coords_unlocked"])
        self.assertIsNone(east_view["lat"])

        # Wrong / forged share combination fails canary authentication
        other_shares = split_secret_key(secrets.token_bytes(32), 2, 3)
        with self.assertRaises(PermissionError):
            vault.unlock([other_shares[0], other_shares[1]], sector_id="all")


class LiveAdminAndStealthProbeTests(unittest.TestCase):
    def test_live_admin_starts_empty_and_ingests_stealth_probe_invisibly(self) -> None:
        groups = GroupService()
        groups.ensure_group("mesh-default", "Default")
        sandbox = NetworkSandboxService(seed=7)
        live = LiveAdminService(stale_timeout_sec=180)
        bridge = HardwareNodeBridge(groups, sandbox, admin_live_service=live)

        # 1. Zero imaginary nodes at startup
        initial = live.get_live_state()
        self.assertEqual(initial["nodes"], [])
        self.assertEqual(initial["links"], [])

        # 2. Quorum setup + pre-register two physical autonomous relays (Relay-01 and Relay-02)
        q = live.vault.initialize_quorum(2, 3, keep_unlocked_sec=120.0)
        live.register_node_location("Relay-01", lat=49.84, lon=24.03, sector_id="sector-north")
        live.register_node_location("Relay-02", lat=49.85, lon=24.05, sector_id="sector-north")
        live.vault.lock()

        # 3. Gateway connects over USB Serial and rear admin triggers LPI Stealth Probe
        bridge._handle_serial_line(
            '{"event":"status","node_id":"GW-REAR-1","radio_ok":true,"key_provisioned":true,"batt_mv":0,"batt_pct":100,"temp_c":26,"relay_count":4,"neighbors":[]}'
        )
        probe = live.start_lpi_probe(sector_id="all")
        nonce = str(probe["probe_nonce"])
        self.assertEqual(len(nonce), 8)
        self.assertFalse(probe["soldier_visible"])

        # 4. Relay-01 replies with jittered LPI ADMIN_ACK (ephemeral RF source N-A91F, encrypted callsign Relay-01)
        bridge._handle_serial_line(
            f'{{"event":"probe_ack","src":"N-A91F","hops":2,"rssi":-78,"snr":7.5,"raw":"ACK|Relay-01|{nonce}|3960|81|24|39"}}'
        )

        # Verify regular fighters NEVER see LPI probes or ACKs in chat!
        self.assertEqual(groups.list_messages("mesh-default"), [])

        # Verify Relay-01 is marked verified_alive while coordinates remain locked
        mid_state = live.get_live_state()
        nodes_by_id = {n["node_id"]: n for n in mid_state["nodes"]}  # type: ignore[index]
        self.assertEqual(nodes_by_id["Relay-01"]["probe_state"], "verified_alive")
        self.assertEqual(nodes_by_id["Relay-01"]["battery_pct"], 81)
        self.assertFalse(nodes_by_id["Relay-01"]["coords_unlocked"])
        self.assertIsNone(nodes_by_id["Relay-01"]["lat"])

        # Simulate jitter window expiring -> Relay-02 (which never replied) is flagged probe_silent / offline_replace
        live._active_probe_started_at -= 15.0
        after_window = live.get_live_state()
        after_by_id = {n["node_id"]: n for n in after_window["nodes"]}  # type: ignore[index]
        self.assertEqual(after_by_id["Relay-02"]["probe_state"], "probe_silent")
        self.assertEqual(after_by_id["Relay-02"]["status"], "offline_replace")

        # Unlock with 2-of-3 officer shares -> technician gets Relay-02's exact replacement coordinates
        shares = list(q["shares"])  # type: ignore[arg-type]
        live.vault.unlock([shares[0], shares[1]], sector_id="sector-north")
        unlocked_state = live.get_live_state()
        r2 = next(n for n in unlocked_state["nodes"] if n["node_id"] == "Relay-02")  # type: ignore[index]
        self.assertTrue(r2["coords_unlocked"])
        self.assertAlmostEqual(float(r2["lat"]), 49.85, places=4)

    def test_remote_gateway_report_and_privacy_filter(self) -> None:
        live = LiveAdminService()
        probe = live.start_lpi_probe(sector_id="sector-east")

        # Verify gateway_agent parser never leaks fighter chat message text
        gw_patch, obs = parse_serial_event_for_report(
            '{"event":"rx","src":"N-1234","dst":"BROADCAST","group":"g1","sender":"Alpha","id":"m1","hops":1,"rssi":-70,"snr":9.0,"msg":"TOP SECRET TEXT"}'
        )
        self.assertIsNone(gw_patch)
        assert obs is not None
        self.assertNotIn("msg", obs)
        self.assertNotIn("TOP SECRET TEXT", str(obs))

        res = live.ingest_gateway_report(
            {
                "gateway_id": "GW-EAST-01",
                "sector_id": "sector-east",
                "radio_ok": True,
                "observations": [obs],
            }
        )
        self.assertEqual(res["ingested_observations"], 1)
        self.assertEqual(res["pending_probe_nonce"], probe["probe_nonce"])

    def test_simplified_admin_html_removes_imaginary_sandbox_controls(self) -> None:
        self.assertNotIn("mode-jammer", NETWORK_VIEW_HTML)
        self.assertNotIn("Reset 6-Node Mesh", NETWORK_VIEW_HTML)
        self.assertIn("/api/admin/live", NETWORK_VIEW_HTML)
        self.assertIn("/api/admin/probe", NETWORK_VIEW_HTML)
        self.assertIn("/api/admin/quorum/unlock", NETWORK_VIEW_HTML)

        # Verify all button IDs referenced in JS exist in HTML markup
        referenced_ids = set(re.findall(r"\$\('([a-z0-9-]+)'\)", NETWORK_VIEW_HTML))
        html_ids = set(re.findall(r'id="([a-z0-9-]+)"', NETWORK_VIEW_HTML))
        self.assertTrue(
            referenced_ids.issubset(html_ids),
            f"JS references missing DOM IDs: {referenced_ids - html_ids}",
        )

        # Verify embedded JavaScript parses cleanly without SyntaxError
        if shutil.which("node") is not None:
            match = re.search(r"<script>(.*)</script>", NETWORK_VIEW_HTML, re.S)
            self.assertIsNotNone(match)
            assert match is not None
            with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8") as js_file:
                js_file.write(match.group(1))
                js_file.flush()
                chk = subprocess.run(["node", "--check", js_file.name], capture_output=True, text=True, check=False)
                self.assertEqual(chk.returncode, 0, f"Admin JS syntax error:\n{chk.stderr}")

    def test_admin_http_endpoints_end_to_end(self) -> None:
        server = _BoundedHTTPServer(("127.0.0.1", 0), _Handler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        opener = build_opener(ProxyHandler({}))
        base = f"http://127.0.0.1:{port}"
        try:
            def post_json(path: str, payload: dict[str, object]) -> dict[str, object]:
                req = Request(
                    base + path,
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with opener.open(req, timeout=3.0) as resp:
                    self.assertEqual(resp.status, 200)
                    return json.loads(resp.read().decode("utf-8"))  # type: ignore[no-any-return]

            # 1. GET /admin HTML + GET /api/admin/live
            with opener.open(base + "/admin", timeout=3.0) as html_resp:
                self.assertEqual(html_resp.status, 200)
                self.assertIn("Stealth Mesh", html_resp.read().decode("utf-8"))

            with opener.open(base + "/api/admin/live", timeout=3.0) as live_resp:
                self.assertEqual(live_resp.status, 200)
                live_init = json.loads(live_resp.read().decode("utf-8"))
                self.assertIn("nodes", live_init)

            # 2. Initialize 2-of-3 quorum -> save node location -> lock -> unlock -> probe -> clear
            q_init = post_json("/api/admin/quorum/init", {"threshold": 2, "total_shares": 3, "keep_unlocked_sec": 300})
            shares = list(q_init["shares"])  # type: ignore[arg-type]
            self.assertEqual(len(shares), 3)

            loc_saved = post_json(
                "/api/admin/node/location",
                {"node_id": "Relay-Test-1", "sector_id": "sector-north", "lat": 50.45, "lon": 30.52, "label": "Oak"},
            )
            self.assertTrue(loc_saved["encrypted"])

            locked = post_json("/api/admin/quorum/lock", {})
            self.assertFalse(locked["unlocked"])

            unlocked = post_json(
                "/api/admin/quorum/unlock",
                {"shares": [shares[0], shares[2]], "sector_id": "sector-north", "ttl_sec": 300},
            )
            self.assertTrue(unlocked["unlocked"])

            probe_res = post_json("/api/admin/probe", {"sector_id": "sector-north"})
            self.assertIn("probe_nonce", probe_res)

            cleared = post_json("/api/admin/clear", {})
            self.assertEqual(len(cleared["nodes"]), 1)  # Registered Relay-Test-1 preserved
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
