# Stealth Mesh Firmware (`ESP32-C3 SuperMini` + `RFM95W-868S2`)

Embedded C++ firmware for the physical Stealth Mesh node using **ESP32-C3 SuperMini** and **HopeRF RFM95W-868S2 (`SX1276`, 868 MHz)**.

## Features

- **`src/radio_driver.cpp`:** Direct SPI register driver for Semtech `SX1276` (`RegVersion == 0x12`), 16-channel wideband nonlinear 64-step FHSS schedule (`856.3–885.7 MHz`), dynamic per-group `RegSyncWord`, configurable TX power (`2..17 dBm`), dual RF profiles (`PROFILE|REB` `SF9/125kHz` and `PROFILE|STEALTH` `SF7/250kHz` ~55 ms burst), 30-second `TOD-FHSS` start-channel rotation (`TOD|1|<unix_sec>`), Listen-Before-Talk (`RegModemStat`), and automatic base-channel recovery.
- **`src/packet_handler.cpp`:** Binary wire format (`SMSH` + `CRC-32`) with full per-packet wire-frame whitening (`whitenWireFrame` / `dewhitenWireFrame`, zero cleartext headers on air), `AES-256-GCM` authenticated payload encryption (`96-bit IV` + `128-bit tag` + header `AAD`), 128-entry ring deduplicator, and `hop_limit` (`1..8`) enforcement.
- **`src/message_queue.cpp`:** Bounded 16-slot FIFO frame queue in static RAM with zeroizing `clear()`.
- **`src/main.cpp`:** Zero-RF-leakage (`0.00 mW` Wi-Fi & Bluetooth hard-disabled) wired USB-CDC interface (`115200` baud) with **Ghost Fighter Mode** (`ROLE|GHOST`, default ON — zero auto-relays, zero auto-pings), dedicated relay mode (`ROLE|RELAY` / `RELAY_SEED|<8hex>`), stateless RAM-only `PBKDF2-HMAC-SHA256` key provisioning (`SECRET|<passphrase>`), TX power control (`POWER|<2..17>`), and instant RAM wipe (`WIPE` or holding `BOOT` for 2s).

## Building & Flashing (PlatformIO)

```bash
cd firmware
pio run -t upload
pio device monitor -b 115200
```
