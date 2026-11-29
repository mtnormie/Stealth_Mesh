"""Network health diagnostics for nodes, links, and topology connectivity."""

from __future__ import annotations

from dataclasses import dataclass

from core.network import Network
from routing.failure_detector import FailureDetector
from routing.graph import build_effective_topology


@dataclass(frozen=True, slots=True)
class NetworkHealthReport:
    """Snapshot of node availability, active links, and isolated nodes."""

    total_nodes: int
    available_nodes: int
    unavailable_nodes: tuple[str, ...]
    isolated_nodes: tuple[str, ...]
    active_link_count: int


def diagnose_network(
    network: Network,
    *,
    failure_detector: FailureDetector | None = None,
) -> NetworkHealthReport:
    """Inspect a Network and its effective topology to report health and isolation."""
    if not isinstance(network, Network):
        raise TypeError("network must be a Network instance")

    effective = build_effective_topology(network, failure_detector=failure_detector)
    total_nodes = len(network.nodes)
    available_nodes = len(effective.nodes)
    unavailable = tuple(sorted(set(network.nodes) - set(effective.nodes)))

    isolated: list[str] = []
    edge_double_count = 0
    for node_id in sorted(effective.nodes):
        deg = len(effective.neighbors(node_id))
        edge_double_count += deg
        if deg == 0:
            isolated.append(node_id)

    return NetworkHealthReport(
        total_nodes=total_nodes,
        available_nodes=available_nodes,
        unavailable_nodes=unavailable,
        isolated_nodes=tuple(isolated),
        active_link_count=edge_double_count // 2,
    )


@dataclass(frozen=True, slots=True)
class RelayNodeTelemetry:
    """Hardware health telemetry snapshot for an autonomous battery-powered relay node."""

    node_id: str
    available: bool = True
    battery_mv: int = 3980
    battery_pct: int = 84
    temp_c: int = 24
    relay_count: int = 0
    last_seen_age_sec: int = 0


def evaluate_relay_health(
    telemetry: RelayNodeTelemetry,
    *,
    stale_timeout_sec: int = 900,
) -> dict[str, object]:
    """Classify relay node maintenance status and return technician dispatch instructions."""
    if not isinstance(telemetry, RelayNodeTelemetry):
        raise TypeError("telemetry must be a RelayNodeTelemetry instance")
    if stale_timeout_sec < 1:
        raise ValueError("stale_timeout_sec must be positive")

    is_stale = telemetry.last_seen_age_sec > stale_timeout_sec
    if not telemetry.available or is_stale:
        status = "offline_replace"
        action_uk = "ВИЇЗД ТЕХНІКІВ: вузол не відповідає — потрібна заміна плати/живлення"
        action_en = "DISPATCH TECHS: node silent/offline — replace unit or battery"
    elif telemetry.battery_mv > 0 and (telemetry.battery_mv <= 3450 or telemetry.battery_pct <= 18):
        status = "low_battery"
        action_uk = f"ПЛАНОВА ЗАМІНА АКБ: низький заряд ({telemetry.battery_pct}%, {telemetry.battery_mv / 1000:.2f} В)"
        action_en = f"REPLACE BATTERY: low charge ({telemetry.battery_pct}%, {telemetry.battery_mv / 1000:.2f} V)"
    elif telemetry.temp_c >= 68 or telemetry.temp_c <= -22:
        status = "thermal_warning"
        action_uk = f"ТЕРМОКОНТРОЛЬ: аномальна температура корпусу ({telemetry.temp_c}°C)"
        action_en = f"THERMAL ALERT: abnormal enclosure temperature ({telemetry.temp_c}°C)"
    else:
        status = "healthy"
        action_uk = "Норма (автономне чергування)"
        action_en = "Healthy (autonomous relay active)"

    return {
        "node_id": telemetry.node_id,
        "available": telemetry.available,
        "status": status,
        "battery_mv": telemetry.battery_mv,
        "battery_pct": max(0, min(100, telemetry.battery_pct)),
        "voltage_v": round(telemetry.battery_mv / 1000.0, 2) if telemetry.battery_mv > 0 else 5.0,
        "temp_c": telemetry.temp_c,
        "relay_count": max(0, telemetry.relay_count),
        "last_seen_age_sec": max(0, telemetry.last_seen_age_sec),
        "action_uk": action_uk,
        "action_en": action_en,
    }
