"""Distributed Multi-Admin Trust: Shamir k-of-n Secret Sharing and Sector Location Vault.

Ensures no single administrator or captured officer can decrypt physical mesh node
coordinates or unilaterally expose the entire network topology:
- Master 256-bit vault key is split into ``n`` shares with threshold ``k`` (``2 <= k <= n``)
  over the prime field ``GF(2^257 - 93)`` (information-theoretically secure below ``k`` shares).
- Physical node coordinates are additionally compartmentalized by ``sector_id`` via
  domain-separated HMAC-SHA256 subkeys and sealed with AES-256-GCM authenticated encryption.
- Unlocked keys exist strictly in volatile memory with an automatic expiration TTL.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import hmac
import json
import secrets
import threading
import time

from security.encryption import EncryptedPayload, decrypt, encrypt

# 257-bit prime strictly larger than 2^256 so any 32-byte AES-256 key fits losslessly as a field element
_PRIME = (1 << 257) - 93
_SHARE_PREFIX = "SMQ1"
_SECTOR_ID_CHARS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_")


def normalize_sector_id(sector_id: str) -> str:
    """Validate and normalize a tactical sector identifier (e.g., 'sector-north')."""
    if not isinstance(sector_id, str):
        raise TypeError("sector_id must be a string")
    cleaned = sector_id.strip().lower() or "sector-default"
    if len(cleaned) > 32 or not all(ch in _SECTOR_ID_CHARS for ch in cleaned):
        raise ValueError("sector_id must be 1..32 ASCII alphanumeric, '-' or '_' characters")
    return cleaned


def _mod_inverse(a: int, p: int = _PRIME) -> int:
    a_mod = a % p
    if a_mod == 0:
        raise ValueError("cannot invert zero in finite field")
    return pow(a_mod, p - 2, p)


def _share_checksum(threshold: int, total: int, index: int, y_hex: str) -> str:
    """Compute an unkeyed format checksum to catch human copy/paste errors without leaking key info."""
    raw = f"{_SHARE_PREFIX}:{threshold}:{total}:{index}:{y_hex}".encode("ascii")
    return hashlib.sha256(raw).hexdigest()[:8]


@dataclass(frozen=True, slots=True)
class KeyShare:
    """Parsed representation of one officer's Shamir secret share."""

    threshold: int
    total: int
    index: int
    value: int

    def encode(self) -> str:
        """Format share as a compact human-transferable string."""
        y_hex = f"{self.value:065x}"
        chk = _share_checksum(self.threshold, self.total, self.index, y_hex)
        return f"{_SHARE_PREFIX}-{self.threshold}of{self.total}-{self.index}-{y_hex}-{chk}"

    @classmethod
    def decode(cls, token: str) -> "KeyShare":
        """Parse and validate a formatted Shamir share string."""
        if not isinstance(token, str):
            raise TypeError("share token must be a string")
        parts = token.strip().split("-")
        if len(parts) != 5 or parts[0] != _SHARE_PREFIX or "of" not in parts[1]:
            raise ValueError("invalid Shamir share token format")
        k_str, n_str = parts[1].split("of", 1)
        threshold = int(k_str)
        total = int(n_str)
        index = int(parts[2])
        y_hex = parts[3].lower()
        chk = parts[4].lower()
        if threshold < 2 or total < threshold or total > 16:
            raise ValueError("invalid threshold parameters in share")
        if index < 1 or index > total:
            raise ValueError("share index out of range")
        if len(y_hex) > 66:
            raise ValueError("invalid share field element length")
        expected_chk = _share_checksum(threshold, total, index, y_hex)
        if not hmac.compare_digest(chk, expected_chk):
            raise ValueError("share checksum mismatch (corrupted or mistyped token)")
        value = int(y_hex, 16)
        if value < 0 or value >= _PRIME:
            raise ValueError("share value outside prime field")
        return cls(threshold=threshold, total=total, index=index, value=value)


def split_secret_key(secret_key: bytes, threshold: int, total: int) -> list[str]:
    """Split a 32-byte AES-256 key into ``total`` Shamir shares requiring ``threshold`` to reconstruct."""
    if not isinstance(secret_key, (bytes, bytearray)) or len(secret_key) != 32:
        raise ValueError("secret_key must be exactly 32 bytes")
    if isinstance(threshold, bool) or isinstance(total, bool) or not isinstance(threshold, int) or not isinstance(total, int):
        raise TypeError("threshold and total must be integers")
    if threshold < 2 or total < threshold or total > 16:
        raise ValueError("require 2 <= threshold <= total <= 16")

    secret_int = int.from_bytes(secret_key, "big")
    coeffs = [secret_int] + [secrets.randbelow(_PRIME - 1) + 1 for _ in range(threshold - 1)]

    shares: list[str] = []
    for x in range(1, total + 1):
        # Horner's method evaluation of polynomial at x over GF(_PRIME)
        y = 0
        for coeff in reversed(coeffs):
            y = (y * x + coeff) % _PRIME
        shares.append(KeyShare(threshold=threshold, total=total, index=x, value=y).encode())
    return shares


def reconstruct_secret_key(share_tokens: list[str]) -> bytes:
    """Reconstruct a 32-byte AES-256 key from at least ``threshold`` distinct Shamir shares."""
    if not isinstance(share_tokens, list) or not share_tokens:
        raise ValueError("at least 2 share tokens are required")

    parsed: list[KeyShare] = [KeyShare.decode(tok) for tok in share_tokens if isinstance(tok, str) and tok.strip()]
    if not parsed:
        raise ValueError("no valid share tokens provided")

    threshold = parsed[0].threshold
    total = parsed[0].total
    by_index: dict[int, KeyShare] = {}
    for share in parsed:
        if share.threshold != threshold or share.total != total:
            raise ValueError("shares belong to incompatible quorum configurations")
        if share.index in by_index and by_index[share.index].value != share.value:
            raise ValueError(f"conflicting values supplied for share #{share.index}")
        by_index[share.index] = share

    if len(by_index) < threshold:
        raise ValueError(f"insufficient shares: got {len(by_index)}, require at least {threshold}")

    selected = list(by_index.values())[:threshold]
    # Lagrange interpolation at x = 0 over GF(_PRIME)
    secret_int = 0
    for i, share_i in enumerate(selected):
        xi = share_i.index
        num = 1
        den = 1
        for j, share_j in enumerate(selected):
            if i == j:
                continue
            xj = share_j.index
            num = (num * (-xj)) % _PRIME
            den = (den * (xi - xj)) % _PRIME
        lagrange_basis = (num * _mod_inverse(den, _PRIME)) % _PRIME
        secret_int = (secret_int + share_i.value * lagrange_basis) % _PRIME

    if secret_int >= (1 << 256):
        raise ValueError("reconstructed field value is not a valid 256-bit key (wrong shares)")
    return secret_int.to_bytes(32, "big")


def derive_sector_key(master_vault_key: bytes, sector_id: str) -> bytes:
    """Derive a compartmentalized 32-byte AES-256 key for a specific geographical sector."""
    if not isinstance(master_vault_key, (bytes, bytearray)) or len(master_vault_key) != 32:
        raise ValueError("master_vault_key must be 32 bytes")
    clean_sector = normalize_sector_id(sector_id)
    return hmac.new(
        bytes(master_vault_key),
        f"StealthMesh-SectorLocation-v1:{clean_sector}".encode("utf-8"),
        hashlib.sha256,
    ).digest()


@dataclass(slots=True)
class EncryptedNodeLocation:
    """AES-256-GCM sealed physical coordinates bound to ``(node_id, sector_id)``."""

    node_id: str
    sector_id: str
    payload: EncryptedPayload
    updated_at: float


class MultiAdminVault:
    """k-of-n quorum-controlled encrypted vault for sensitive mesh node coordinates."""

    _CANARY_AAD = b"StealthMesh-QuorumCanary-v1"
    _CANARY_PLAIN = b"QUORUM_VAULT_VERIFIED"

    def __init__(self, *, default_unlock_ttl_sec: float = 900.0) -> None:
        if default_unlock_ttl_sec <= 0:
            raise ValueError("default_unlock_ttl_sec must be positive")
        self._lock = threading.RLock()
        self._default_ttl = float(default_unlock_ttl_sec)
        self._initialized: bool = False
        self._threshold: int = 0
        self._total_shares: int = 0
        self._canary: EncryptedPayload | None = None
        self._locations: dict[str, EncryptedNodeLocation] = {}
        # Volatile unlocked keys: either sector-scoped subkeys or full master key, wiped on lock/expiry
        self._unlocked_master: bytearray | None = None
        self._unlocked_sectors: dict[str, bytearray] = {}
        self._unlocked_until_monotonic: float = 0.0

    def initialize_quorum(
        self,
        threshold: int = 2,
        total_shares: int = 3,
        *,
        keep_unlocked_sec: float = 0.0,
    ) -> dict[str, object]:
        """Generate a new 256-bit vault key, split into k-of-n officer shares, and seal the vault."""
        raw_master = bytearray(secrets.token_bytes(32))
        try:
            shares = split_secret_key(bytes(raw_master), threshold, total_shares)
            canary = encrypt(bytes(raw_master), self._CANARY_PLAIN, self._CANARY_AAD)
            with self._lock:
                self._wipe_unlocked_locked()
                self._initialized = True
                self._threshold = threshold
                self._total_shares = total_shares
                self._canary = canary
                self._locations.clear()
                if keep_unlocked_sec > 0.0:
                    self._unlocked_master = bytearray(raw_master)
                    self._unlocked_until_monotonic = time.monotonic() + float(keep_unlocked_sec)
        finally:
            for i in range(len(raw_master)):
                raw_master[i] = 0

        return {
            "initialized": True,
            "threshold": threshold,
            "total_shares": total_shares,
            "shares": shares,
            "unlocked": keep_unlocked_sec > 0.0,
        }

    def unlock(
        self,
        share_tokens: list[str],
        *,
        sector_id: str | None = None,
        ttl_sec: float | None = None,
    ) -> dict[str, object]:
        """Verify at least ``k`` officer shares and unlock either a single sector or all sectors."""
        with self._lock:
            if not self._initialized or self._canary is None:
                raise ValueError("quorum vault is not initialized yet")
            canary = self._canary

        reconstructed = bytearray(reconstruct_secret_key(share_tokens))
        try:
            try:
                plain = decrypt(bytes(reconstructed), canary, self._CANARY_AAD)
            except ValueError as exc:
                raise PermissionError("invalid quorum shares: vault key verification failed") from exc
            if plain != self._CANARY_PLAIN:
                raise PermissionError("invalid quorum shares: canary mismatch")

            effective_ttl = float(ttl_sec) if ttl_sec is not None else self._default_ttl
            if effective_ttl <= 0 or effective_ttl > 7200.0:
                raise ValueError("ttl_sec must be between 1 and 7200 seconds")

            with self._lock:
                self._wipe_unlocked_locked()
                self._unlocked_until_monotonic = time.monotonic() + effective_ttl
                if sector_id and sector_id.strip() and sector_id.strip().lower() != "all":
                    clean_sec = normalize_sector_id(sector_id)
                    subkey = derive_sector_key(bytes(reconstructed), clean_sec)
                    self._unlocked_sectors[clean_sec] = bytearray(subkey)
                else:
                    self._unlocked_master = bytearray(reconstructed)
                return self.status()
        finally:
            for i in range(len(reconstructed)):
                reconstructed[i] = 0

    def lock(self) -> dict[str, object]:
        """Immediately zeroize all unlocked keys in memory and seal node coordinates."""
        with self._lock:
            self._wipe_unlocked_locked()
            return self.status()

    def status(self) -> dict[str, object]:
        """Return current quorum configuration, lock state, and remaining unlock seconds."""
        with self._lock:
            self._enforce_expiry_locked()
            now_m = time.monotonic()
            rem = max(0, int(self._unlocked_until_monotonic - now_m)) if self._is_any_unlocked_locked() else 0
            if self._unlocked_master is not None:
                scope: str = "all_sectors"
            elif self._unlocked_sectors:
                scope = ",".join(sorted(self._unlocked_sectors))
            else:
                scope = "locked"
            return {
                "initialized": self._initialized,
                "threshold": self._threshold,
                "total_shares": self._total_shares,
                "unlocked": self._is_any_unlocked_locked(),
                "unlocked_scope": scope,
                "unlock_remaining_sec": rem,
                "stored_locations_count": len(self._locations),
                "sectors": sorted({loc.sector_id for loc in self._locations.values()}),
            }

    def store_node_location(
        self,
        node_id: str,
        *,
        lat: float,
        lon: float,
        sector_id: str = "sector-default",
        label: str = "",
        share_tokens: list[str] | None = None,
    ) -> dict[str, object]:
        """Encrypt and bind physical GPS coordinates to ``node_id`` within ``sector_id``."""
        clean_id = (node_id or "").strip()
        if not clean_id or len(clean_id) > 48:
            raise ValueError("node_id must be 1..48 characters")
        if not (-90.0 <= float(lat) <= 90.0) or not (-180.0 <= float(lon) <= 180.0):
            raise ValueError("invalid GPS coordinates: require -90<=lat<=90 and -180<=lon<=180")
        clean_sector = normalize_sector_id(sector_id)
        clean_label = (label or "").strip()[:64]

        sector_key = self._resolve_sector_key(clean_sector, share_tokens=share_tokens)
        try:
            doc = json.dumps(
                {
                    "lat": round(float(lat), 6),
                    "lon": round(float(lon), 6),
                    "label": clean_label,
                },
                ensure_ascii=False,
            ).encode("utf-8")
            aad = f"{clean_id}|{clean_sector}".encode("utf-8")
            sealed = encrypt(bytes(sector_key), doc, aad)
        finally:
            for i in range(len(sector_key)):
                sector_key[i] = 0

        with self._lock:
            self._locations[clean_id] = EncryptedNodeLocation(
                node_id=clean_id,
                sector_id=clean_sector,
                payload=sealed,
                updated_at=time.time(),
            )
        return {
            "node_id": clean_id,
            "sector_id": clean_sector,
            "encrypted": True,
        }

    def get_node_location_view(self, node_id: str) -> dict[str, object]:
        """Return decrypted coordinates ONLY if the node's sector is currently unlocked by quorum."""
        with self._lock:
            self._enforce_expiry_locked()
            entry = self._locations.get(node_id)
            if entry is None:
                return {
                    "has_encrypted_location": False,
                    "sector_id": None,
                    "coords_unlocked": False,
                    "lat": None,
                    "lon": None,
                    "label": "",
                }
            sector_key = self._peek_unlocked_sector_key_locked(entry.sector_id)
            if sector_key is None:
                return {
                    "has_encrypted_location": True,
                    "sector_id": entry.sector_id,
                    "coords_unlocked": False,
                    "lat": None,
                    "lon": None,
                    "label": "",
                }
            try:
                aad = f"{entry.node_id}|{entry.sector_id}".encode("utf-8")
                raw = decrypt(bytes(sector_key), entry.payload, aad)
                parsed = json.loads(raw.decode("utf-8"))
                return {
                    "has_encrypted_location": True,
                    "sector_id": entry.sector_id,
                    "coords_unlocked": True,
                    "lat": parsed.get("lat"),
                    "lon": parsed.get("lon"),
                    "label": parsed.get("label", ""),
                }
            except Exception:
                return {
                    "has_encrypted_location": True,
                    "sector_id": entry.sector_id,
                    "coords_unlocked": False,
                    "lat": None,
                    "lon": None,
                    "label": "",
                }
            finally:
                for i in range(len(sector_key)):
                    sector_key[i] = 0

    def _resolve_sector_key(self, sector_id: str, *, share_tokens: list[str] | None = None) -> bytearray:
        with self._lock:
            self._enforce_expiry_locked()
            if not self._initialized or self._canary is None:
                raise ValueError("quorum vault is not initialized yet")
            existing = self._peek_unlocked_sector_key_locked(sector_id)
            if existing is not None:
                return existing
            canary = self._canary

        if not share_tokens:
            raise PermissionError(
                f"sector '{sector_id}' is locked: unlock with {self._threshold}-of-{self._total_shares} officer shares first"
            )
        reconstructed = bytearray(reconstruct_secret_key(share_tokens))
        try:
            try:
                plain = decrypt(bytes(reconstructed), canary, self._CANARY_AAD)
            except ValueError as exc:
                raise PermissionError("invalid quorum shares") from exc
            if plain != self._CANARY_PLAIN:
                raise PermissionError("invalid quorum shares")
            return bytearray(derive_sector_key(bytes(reconstructed), sector_id))
        finally:
            for i in range(len(reconstructed)):
                reconstructed[i] = 0

    def _peek_unlocked_sector_key_locked(self, sector_id: str) -> bytearray | None:
        if sector_id in self._unlocked_sectors:
            return bytearray(self._unlocked_sectors[sector_id])
        if self._unlocked_master is not None:
            return bytearray(derive_sector_key(bytes(self._unlocked_master), sector_id))
        return None

    def _is_any_unlocked_locked(self) -> bool:
        return self._unlocked_master is not None or bool(self._unlocked_sectors)

    def _enforce_expiry_locked(self) -> None:
        if self._is_any_unlocked_locked() and time.monotonic() >= self._unlocked_until_monotonic:
            self._wipe_unlocked_locked()

    def _wipe_unlocked_locked(self) -> None:
        if self._unlocked_master is not None:
            for i in range(len(self._unlocked_master)):
                self._unlocked_master[i] = 0
            self._unlocked_master = None
        for buf in self._unlocked_sectors.values():
            for i in range(len(buf)):
                buf[i] = 0
        self._unlocked_sectors.clear()
        self._unlocked_until_monotonic = 0.0
