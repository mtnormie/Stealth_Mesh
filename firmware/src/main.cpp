#include "stealth_mesh.h"
#include <Arduino.h>
#include <WiFi.h>
#include <Preferences.h>
#include <esp_wifi.h>
#include <esp_system.h>
#include <mbedtls/sha256.h>
#include <mbedtls/pkcs5.h>
#include <mbedtls/platform_util.h>

static RadioDriver          g_radio;
static PacketHandler        g_packets;
static EmbeddedMessageQueue g_tx_queue;
static PowerManager         g_power;
static Preferences          g_prefs;

static bool     g_radio_ok        = false;
static bool     g_tx_enabled      = true;
static uint32_t g_boot_epoch      = 1;
static uint32_t g_msg_counter     = 0;
static uint32_t g_tx_count        = 0;
static uint32_t g_rx_count        = 0;
static uint32_t g_relay_count     = 0;
static int16_t  g_last_rssi       = 0;
static float    g_last_snr        = 0.0f;
static uint32_t g_last_heartbeat  = 0;
static char     g_node_id[16]     = "N-0000"; // Ephemeral rotating callsign (never leaks hardware MAC)
static char     g_callsign[32]    = "Боєць-1"; // Fighter callsign stored in NVS flash for zero-command sending
static uint8_t  g_mesh_key[32]    = {}; // RAM-only stateless session key (never persisted to Flash)
static bool     g_key_provisioned = false;
static bool     g_blind_relay_mode = false;
static bool     g_ghost_mode       = true;  // Fighter safety default: ZERO involuntary RF replies/relays
static bool     g_diag_enabled     = false; // Bench RF diagnostics (DIAG|1): emits rx_raw / rx_err / rx_drop USB events
static bool     g_tod_enabled      = false;
static uint32_t g_tod_base_unix    = 0;
static uint32_t g_tod_base_ms      = 0;
static uint32_t g_last_tod_slot    = 0;
static uint32_t g_boot_btn_pressed_at = 0;
static uint32_t g_last_low_bat_alert_ms = 0;
static uint32_t g_next_tx_ready_ms    = 0;
static uint32_t g_tx_defer_started_ms = 0;
static char     g_pending_probe_nonce[17] = {};
static uint32_t g_pending_probe_ack_at_ms = 0;
static bool     g_pending_probe_low_pwr   = false;
static bool     g_lpi_ack_reduce_pwr      = false;
static uint32_t g_blind_window_start_ms   = 0;
static uint16_t g_blind_window_count      = 0;

static uint32_t deriveFhssTokenFromKey(const uint8_t key[32]) {
    static const unsigned char kDomain[] = "StealthMesh-FHSS-Token-v2|";
    uint8_t digest[32] = {};
    mbedtls_sha256_context ctx;
    mbedtls_sha256_init(&ctx);
    mbedtls_sha256_starts(&ctx, 0);
    mbedtls_sha256_update(&ctx, kDomain, sizeof(kDomain) - 1);
    mbedtls_sha256_update(&ctx, key, 32);
    mbedtls_sha256_finish(&ctx, digest);
    mbedtls_sha256_free(&ctx);
    uint32_t tok = ((uint32_t)digest[0] << 24) |
                   ((uint32_t)digest[1] << 16) |
                   ((uint32_t)digest[2] << 8)  |
                   ((uint32_t)digest[3]);
    mbedtls_platform_zeroize(digest, sizeof(digest));
    return tok ? tok : 1UL;
}

static void assignRandomWireIds(MeshFrame& frame, char prefix) {
    // Pure hardware-TRNG IDs with ZERO monotonic counter in cleartext (prevents SIGINT packet linking)
    uint32_t r1 = esp_random();
    uint32_t r2 = esp_random();
    snprintf(frame.packet_id, SMSH_MAX_ID_LEN, "%c-%08lX", prefix, (unsigned long)r1);
    snprintf(frame.message_id, SMSH_MAX_ID_LEN, "M-%08lX", (unsigned long)r2);
}

static void wipeSessionKeys(const char* reason) {
    mbedtls_platform_zeroize(g_mesh_key, sizeof(g_mesh_key));
    mbedtls_platform_zeroize(g_pending_probe_nonce, sizeof(g_pending_probe_nonce));
    g_key_provisioned = false;
    g_blind_relay_mode = false;
    g_ghost_mode = true;
    g_tod_enabled = false;
    g_tod_base_unix = 0;
    g_last_tod_slot = 0;
    g_lpi_ack_reduce_pwr = false;
    g_tx_queue.clear();
    g_packets.clearDeduplicationCache();
    g_radio.clearFhssKey();
    if (g_radio_ok) {
        g_radio.startReceive();
    }
    g_prefs.begin("stealthmesh", false);
    g_prefs.remove("mkey");
    g_prefs.remove("rseed");
    g_prefs.remove("rtok");
    g_prefs.end();
    if (Serial.availableForWrite() >= 32) {
        Serial.printf("{\"event\":\"wiped\",\"reason\":\"%s\",\"stateless_ram_only\":true}\n",
                      reason ? reason : "manual");
    }
}

static constexpr uint32_t NEIGHBOR_EXPIRE_MS = 180000UL; // Keep passive neighbor records for 3 min

// Live Passive Neighbor Table (populated strictly from received traffic — zero background transmissions!)
static NeighborEntry g_neighbors[SMSH_MAX_NEIGHBORS] = {};
static char          g_serial_line[384]             = {};
static size_t        g_serial_pos                   = 0;

static String escapeJsonString(const char* raw, size_t max_chars = 160) {
    if (raw == nullptr) return String("");
    String out;
    out.reserve(strlen(raw) + 8);
    for (size_t i = 0; raw[i] != '\0' && i < max_chars; ++i) {
        unsigned char c = (unsigned char)raw[i];
        if (c < 0x20 || c == 0x7F) {
            out += ' ';
        } else if (c == '\\') {
            out += "\\\\";
        } else if (c == '"') {
            out += "\\\"";
        } else if (c == '<') {
            out += "\\u003c";
        } else if (c == '>') {
            out += "\\u003e";
        } else {
            out += (char)c;
        }
    }
    return out;
}

static void rotateEphemeralNodeId() {
    // Generate a random ephemeral tactical ID so enemy SIGINT cannot correlate a static hardware MAC
    uint16_t ephem = (uint16_t)(esp_random() & 0xFFFFU);
    snprintf(g_node_id, sizeof(g_node_id), "N-%04X", ephem);
}

static void recordNeighbor(const char* node_id, int16_t rssi, float snr, uint8_t hops) {
    if (node_id == nullptr || node_id[0] == '\0' || strcmp(node_id, g_node_id) == 0) {
        return;
    }
    uint32_t now = millis();
    int free_slot = -1;
    int oldest_slot = 0;
    uint32_t oldest_ms = now;

    for (size_t i = 0; i < SMSH_MAX_NEIGHBORS; ++i) {
        if (g_neighbors[i].active && strncmp(g_neighbors[i].node_id, node_id, SMSH_MAX_ID_LEN) == 0) {
            g_neighbors[i].last_rssi_dbm = rssi;
            g_neighbors[i].last_snr_db = snr;
            g_neighbors[i].hops = hops;
            g_neighbors[i].rx_packets += 1;
            g_neighbors[i].last_seen_ms = now;
            return;
        }
        if (!g_neighbors[i].active && free_slot < 0) {
            free_slot = (int)i;
        }
        if (g_neighbors[i].active && g_neighbors[i].last_seen_ms <= oldest_ms) {
            oldest_ms = g_neighbors[i].last_seen_ms;
            oldest_slot = (int)i;
        }
    }

    int slot = (free_slot >= 0) ? free_slot : oldest_slot;
    g_neighbors[slot].active = true;
    strncpy(g_neighbors[slot].node_id, node_id, SMSH_MAX_ID_LEN);
    g_neighbors[slot].node_id[SMSH_MAX_ID_LEN] = '\0';
    g_neighbors[slot].last_rssi_dbm = rssi;
    g_neighbors[slot].last_snr_db = snr;
    g_neighbors[slot].hops = hops;
    g_neighbors[slot].rx_packets = 1;
    g_neighbors[slot].last_seen_ms = now;
}

static size_t countActiveNeighbors() {
    uint32_t now = millis();
    size_t count = 0;
    for (size_t i = 0; i < SMSH_MAX_NEIGHBORS; ++i) {
        if (g_neighbors[i].active && (now - g_neighbors[i].last_seen_ms <= NEIGHBOR_EXPIRE_MS)) {
            ++count;
        }
    }
    return count;
}

static String buildNeighborsJson() {
    uint32_t now = millis();
    String out = "[";
    bool first = true;
    for (size_t i = 0; i < SMSH_MAX_NEIGHBORS; ++i) {
        if (!g_neighbors[i].active) continue;
        uint32_t age_ms = now - g_neighbors[i].last_seen_ms;
        if (age_ms > NEIGHBOR_EXPIRE_MS) continue;
        if (!first) out += ",";
        first = false;
        char item[192];
        snprintf(
            item, sizeof(item),
            "{\"node_id\":\"%s\",\"rssi\":%d,\"snr\":%.2f,\"hops\":%u,\"rx_packets\":%lu,\"age_sec\":%lu}",
            g_neighbors[i].node_id,
            (int)g_neighbors[i].last_rssi_dbm,
            g_neighbors[i].last_snr_db,
            (unsigned)g_neighbors[i].hops,
            (unsigned long)g_neighbors[i].rx_packets,
            (unsigned long)(age_ms / 1000UL)
        );
        out += item;
    }
    out += "]";
    return out;
}

// Pack group_id + sender + body into encrypted wire payload ("G|<group_id>|<sender>|<body>")
static size_t packEnvelope(
    const char* group_id,
    const char* sender,
    const char* body,
    char* out_buf,
    size_t max_len
) {
    const char* gid = (group_id && group_id[0]) ? group_id : "mesh-default";
    const char* snd = (sender && sender[0]) ? sender : g_node_id;
    int written = snprintf(out_buf, max_len, "G|%s|%s|%s", gid, snd, body ? body : "");
    if (written < 0) return 0;
    size_t len = (size_t)written;
    if (len >= max_len) {
        len = max_len - 1;
        while (len > 0 && (((uint8_t)out_buf[len]) & 0xC0) == 0x80) {
            --len;
        }
        out_buf[len] = '\0';
    }
    return len;
}

// Unpack decrypted wire payload ("G|<group_id>|<sender>|<body>" or plain text fallback)
static void unpackEnvelope(
    const char* raw_text,
    char* out_group,
    size_t group_cap,
    char* out_sender,
    size_t sender_cap,
    char* out_body,
    size_t body_cap,
    const char* fallback_sender
) {
    strncpy(out_group, "mesh-default", group_cap - 1);
    out_group[group_cap - 1] = '\0';
    strncpy(out_sender, fallback_sender ? fallback_sender : "Node", sender_cap - 1);
    out_sender[sender_cap - 1] = '\0';
    out_body[0] = '\0';

    if (raw_text == nullptr) return;
    if (strncmp(raw_text, "G|", 2) == 0) {
        const char* p1 = raw_text + 2;
        const char* p2 = strchr(p1, '|');
        if (p2 != nullptr) {
            size_t glen = (size_t)(p2 - p1);
            if (glen > 0 && glen < group_cap) {
                memcpy(out_group, p1, glen);
                out_group[glen] = '\0';
            }
            const char* p3 = strchr(p2 + 1, '|');
            if (p3 != nullptr) {
                size_t slen = (size_t)(p3 - (p2 + 1));
                if (slen > 0 && slen < sender_cap) {
                    memcpy(out_sender, p2 + 1, slen);
                    out_sender[slen] = '\0';
                }
                strncpy(out_body, p3 + 1, body_cap - 1);
                out_body[body_cap - 1] = '\0';
                return;
            }
        }
    }
    strncpy(out_body, raw_text, body_cap - 1);
    out_body[body_cap - 1] = '\0';
}

static size_t computePaddedPlainLen(size_t raw_len, size_t max_plain) {
    // Add 1..8 random pad bytes after NUL to mask exact text length while keeping RF Time-on-Air minimal
    size_t jitter = 1U + (size_t)(esp_random() & 0x07U);
    size_t target = raw_len + 1U + jitter;
    return (target <= max_plain) ? target : max_plain;
}

static int8_t selectAdaptiveUnicastPowerDbm(const char* dst_node, int8_t configured_dbm) {
    if (dst_node == nullptr || strcmp(dst_node, "BROADCAST") == 0 || configured_dbm <= 5) {
        return configured_dbm;
    }
    uint32_t now = millis();
    for (size_t i = 0; i < SMSH_MAX_NEIGHBORS; ++i) {
        if (!g_neighbors[i].active) continue;
        if ((now - g_neighbors[i].last_seen_ms) > NEIGHBOR_EXPIRE_MS) continue;
        if (strncmp(g_neighbors[i].node_id, dst_node, SMSH_MAX_ID_LEN) == 0 && g_neighbors[i].hops == 1) {
            if (g_neighbors[i].last_rssi_dbm > -68 && g_neighbors[i].last_snr_db > 7.0f) {
                return 5;  // Strong close-range link: step down to +5 dBm (~3.2 mW) against DF
            }
            if (g_neighbors[i].last_rssi_dbm > -80 && g_neighbors[i].last_snr_db > 4.0f && configured_dbm > 10) {
                return 10; // Medium-range link: step down to +10 dBm (10 mW)
            }
        }
    }
    return configured_dbm;
}

static bool queueEncryptedLoRaMessage(
    const char* group_id,
    const char* sender,
    const char* dst_node,
    const char* body_text,
    uint8_t hop_limit = SMSH_DEFAULT_HOPS
) {
    const char* dst = (dst_node && dst_node[0]) ? dst_node : "BROADCAST";
    if (!g_key_provisioned || !PacketHandler::isValidSafeId(dst, SMSH_MAX_ID_LEN)) {
        return false;
    }

    char envelope[SMSH_MAX_PAYLOAD + 1] = {};
    size_t max_plain = SMSH_MAX_PAYLOAD - 28; // Reserve 12B IV + 16B GCM Tag (132B max plaintext)
    size_t env_len = packEnvelope(group_id, sender, body_text, envelope, max_plain + 1);
    if (env_len == 0) {
        mbedtls_platform_zeroize(envelope, sizeof(envelope));
        return false;
    }

    // Rotate ephemeral source ID on each outgoing transmission so SIGINT cannot track a fixed node ID
    rotateEphemeralNodeId();

    MeshFrame frame = {};
    frame.version = SMSH_VERSION;
    frame.hop_limit = (hop_limit > SMSH_MAX_HOPS) ? SMSH_MAX_HOPS : (hop_limit == 0 ? 1 : hop_limit);
    ++g_msg_counter;
    assignRandomWireIds(frame, 'P');
    strncpy(frame.source, g_node_id, SMSH_MAX_ID_LEN);
    strncpy(frame.destination, dst, SMSH_MAX_ID_LEN);

    size_t padded_len = computePaddedPlainLen(env_len, max_plain);
    esp_fill_random(frame.payload, padded_len);
    memcpy(frame.payload, envelope, env_len);
    if (env_len < padded_len) {
        frame.payload[env_len] = '\0'; // NUL delimiter before random anti-traffic-analysis padding
    }
    frame.payload_len = (uint16_t)padded_len;
    mbedtls_platform_zeroize(envelope, sizeof(envelope));

    uint8_t iv[12];
    esp_fill_random(iv, sizeof(iv));
    if (!PacketHandler::sealFramePayload(frame, g_mesh_key, iv)) {
        mbedtls_platform_zeroize(&frame, sizeof(frame));
        return false;
    }

    g_packets.isDuplicateAndRemember(frame.message_id);
    return g_tx_queue.enqueue(frame);
}

static void enqueueOneShotDiscoveryPing() {
    if (!g_key_provisioned) {
        return;
    }
    rotateEphemeralNodeId();
    MeshFrame frame = {};
    frame.version = SMSH_VERSION;
    frame.hop_limit = 3;
    ++g_msg_counter;
    assignRandomWireIds(frame, 'B');
    strncpy(frame.source, g_node_id, SMSH_MAX_ID_LEN);
    strncpy(frame.destination, "BEACON", SMSH_MAX_ID_LEN);

    char bpayload[64] = {};
    int blen = snprintf(bpayload, sizeof(bpayload), "BCN|%s|%u", g_node_id, (unsigned)countActiveNeighbors());
    if (blen <= 0) return;
    memcpy(frame.payload, bpayload, (size_t)blen);
    frame.payload_len = (uint16_t)blen;
    mbedtls_platform_zeroize(bpayload, sizeof(bpayload));

    uint8_t iv[12];
    esp_fill_random(iv, sizeof(iv));
    if (PacketHandler::sealFramePayload(frame, g_mesh_key, iv)) {
        g_packets.isDuplicateAndRemember(frame.message_id);
        g_tx_queue.enqueue(frame);
    }
}

static void enqueueRelayTelemetryAlert(uint16_t batt_mv, uint8_t batt_pct, int8_t temp_c) {
    if (!g_key_provisioned) {
        return;
    }
    rotateEphemeralNodeId();
    MeshFrame frame = {};
    frame.version = SMSH_VERSION;
    frame.hop_limit = SMSH_DEFAULT_HOPS;
    ++g_msg_counter;
    assignRandomWireIds(frame, 'T');
    strncpy(frame.source, g_node_id, SMSH_MAX_ID_LEN);
    strncpy(frame.destination, "TELEMETRY", SMSH_MAX_ID_LEN);

    char tpayload[80] = {};
    int tlen = snprintf(
        tpayload,
        sizeof(tpayload),
        "TLM|%s|%u|%u|%d|%lu",
        g_callsign,
        (unsigned)batt_mv,
        (unsigned)batt_pct,
        (int)temp_c,
        (unsigned long)g_relay_count
    );
    if (tlen <= 0) return;
    memcpy(frame.payload, tpayload, (size_t)tlen);
    frame.payload_len = (uint16_t)tlen;
    mbedtls_platform_zeroize(tpayload, sizeof(tpayload));

    uint8_t iv[12];
    esp_fill_random(iv, sizeof(iv));
    if (PacketHandler::sealFramePayload(frame, g_mesh_key, iv)) {
        g_packets.isDuplicateAndRemember(frame.message_id);
        g_tx_queue.enqueue(frame);
    }
}

static void enqueueLpiAdminProbe(const char* nonce) {
    if (!g_key_provisioned || nonce == nullptr || nonce[0] == '\0') {
        return;
    }
    char clean_nonce[17] = {};
    size_t j = 0;
    for (size_t i = 0; nonce[i] != '\0' && j < 16; ++i) {
        char ch = nonce[i];
        if ((ch >= '0' && ch <= '9') || (ch >= 'a' && ch <= 'f') || (ch >= 'A' && ch <= 'F')) {
            clean_nonce[j++] = ch;
        }
    }
    if (j == 0) return;

    rotateEphemeralNodeId();
    MeshFrame frame = {};
    frame.version = SMSH_VERSION;
    frame.hop_limit = 4;
    ++g_msg_counter;
    assignRandomWireIds(frame, 'Q');
    strncpy(frame.source, g_node_id, SMSH_MAX_ID_LEN);
    strncpy(frame.destination, "ADMIN_PROBE", SMSH_MAX_ID_LEN);

    char ppayload[32] = {};
    int plen = snprintf(ppayload, sizeof(ppayload), "PRB|%s", clean_nonce);
    if (plen <= 0) return;
    memcpy(frame.payload, ppayload, (size_t)plen);
    frame.payload_len = (uint16_t)plen;
    mbedtls_platform_zeroize(ppayload, sizeof(ppayload));

    uint8_t iv[12];
    esp_fill_random(iv, sizeof(iv));
    if (PacketHandler::sealFramePayload(frame, g_mesh_key, iv)) {
        g_packets.isDuplicateAndRemember(frame.message_id);
        g_tx_queue.enqueue(frame);
    }
}

static void enqueueLpiProbeAck(const char* nonce, bool low_power_hint) {
    if (!g_key_provisioned || nonce == nullptr || nonce[0] == '\0') {
        return;
    }
    rotateEphemeralNodeId();
    uint16_t batt_mv = g_power.readBatteryMillivolts();
    uint8_t batt_pct = g_power.estimateBatteryPercent(batt_mv);
    int8_t temp_c = g_power.readChipTemperatureC();

    MeshFrame frame = {};
    frame.version = SMSH_VERSION;
    frame.hop_limit = 4;
    ++g_msg_counter;
    assignRandomWireIds(frame, 'A');
    strncpy(frame.source, g_node_id, SMSH_MAX_ID_LEN);
    strncpy(frame.destination, "ADMIN_ACK", SMSH_MAX_ID_LEN);

    char apayload[96] = {};
    int alen = snprintf(
        apayload,
        sizeof(apayload),
        "ACK|%s|%s|%u|%u|%d|%lu",
        g_callsign,
        nonce,
        (unsigned)batt_mv,
        (unsigned)batt_pct,
        (int)temp_c,
        (unsigned long)g_relay_count
    );
    if (alen <= 0) return;
    memcpy(frame.payload, apayload, (size_t)alen);
    frame.payload_len = (uint16_t)alen;
    mbedtls_platform_zeroize(apayload, sizeof(apayload));

    uint8_t iv[12];
    esp_fill_random(iv, sizeof(iv));
    if (PacketHandler::sealFramePayload(frame, g_mesh_key, iv)) {
        g_packets.isDuplicateAndRemember(frame.message_id);
        if (g_tx_queue.enqueue(frame)) {
            g_lpi_ack_reduce_pwr = low_power_hint;
        }
    }
}

static void emitStatusJson() {
    if (Serial.availableForWrite() < 512) {
        return; // Never block or truncate JSON when powered from a standalone powerbank without USB host
    }
    uint8_t ver = g_radio.readChipVersion();
    uint16_t batt_mv = g_power.readBatteryMillivolts();
    uint8_t batt_pct = g_power.estimateBatteryPercent(batt_mv);
    int8_t temp_c = g_power.readChipTemperatureC();
    String safe_callsign = escapeJsonString(g_callsign, 30);
    Serial.printf(
        "{\"event\":\"status\",\"node_id\":\"%s\",\"callsign\":\"%s\",\"wifi\":\"HARD_DISABLED_0mW\",\"bt\":\"HARD_DISABLED_0mW\",\"key_provisioned\":%s,\"blind_relay\":%s,\"ghost_mode\":%s,\"rf_profile\":%u,\"tod_fhss\":%s,\"sync_word\":\"0x%02X\",\"batt_mv\":%u,\"batt_pct\":%u,\"temp_c\":%d,\"stateless_ram_only\":true,\"radio_ok\":%s,\"chip_version\":\"0x%02X\",\"tx_enabled\":%s,\"tx_dbm\":%d,\"tx_count\":%lu,\"rx_count\":%lu,\"relay_count\":%lu,\"neighbors_online\":%u,\"last_rssi\":%d,\"last_snr\":%.2f,\"hop_period\":%u,\"dio2_ok\":%s,\"last_pkt_hops\":%u,\"total_hops\":%lu,\"hop_trace\":\"%s\",\"neighbors\":%s}\n",
        g_node_id,
        safe_callsign.c_str(),
        g_key_provisioned ? "true" : "false",
        g_blind_relay_mode ? "true" : "false",
        g_ghost_mode ? "true" : "false",
        (unsigned)g_radio.rfProfile(),
        g_tod_enabled ? "true" : "false",
        (unsigned)g_radio.syncWord(),
        (unsigned)batt_mv,
        (unsigned)batt_pct,
        (int)temp_c,
        (ver == 0x12) ? "true" : "false",
        ver,
        g_tx_enabled ? "true" : "false",
        (int)g_radio.txPowerDbm(),
        (unsigned long)g_tx_count,
        (unsigned long)g_rx_count,
        (unsigned long)g_relay_count,
        (unsigned)countActiveNeighbors(),
        (int)g_last_rssi,
        g_last_snr,
        (unsigned)g_radio.readHopPeriod(),
        g_radio.dio2PinVerified() ? "true" : "false",
        (unsigned)g_radio.lastPacketHops(),
        (unsigned long)g_radio.totalFhssHops(),
        g_radio.lastHopTrace(),
        buildNeighborsJson().c_str()
    );
}

/** Emit RF link diagnostic counters (header locks, CRC errors, aborted RX, frequency error). */
static void emitDiagJson() {
    if (Serial.availableForWrite() < 256) {
        return;
    }
    Serial.printf(
        "{\"event\":\"diag\",\"diag\":%s,\"fhss\":%s,\"hop_period\":%u,\"rf_profile\":%u,\"sync_word\":\"0x%02X\",\"start_ch\":%u,\"freq_hz\":%lu,\"hdr_ok\":%lu,\"crc_err\":%lu,\"rx_abort\":%lu,\"rx_count\":%lu,\"tx_count\":%lu,\"last_fei_hz\":%ld}\n",
        g_diag_enabled ? "true" : "false",
        g_radio.fhssEnabled() ? "true" : "false",
        (unsigned)g_radio.readHopPeriod(),
        (unsigned)g_radio.rfProfile(),
        (unsigned)g_radio.syncWord(),
        (unsigned)g_radio.startChannelIndex(),
        (unsigned long)g_radio.currentFreqHz(),
        (unsigned long)g_radio.validHeaderCount(),
        (unsigned long)g_radio.crcErrorCount(),
        (unsigned long)g_radio.abortedRxCount(),
        (unsigned long)g_rx_count,
        (unsigned long)g_tx_count,
        (long)g_radio.lastFrequencyErrorHz()
    );
}

/** Report why a received RF frame was dropped (only when DIAG|1 is active). */
static void emitRxDropJson(const char* reason, int16_t rssi, float snr, size_t len) {
    if (!g_diag_enabled || Serial.availableForWrite() < 160) {
        return;
    }
    Serial.printf(
        "{\"event\":\"rx_drop\",\"reason\":\"%s\",\"len\":%u,\"rssi\":%d,\"snr\":%.2f,\"fei_hz\":%ld,\"hops\":%u}\n",
        reason,
        (unsigned)len,
        (int)rssi,
        snr,
        (long)g_radio.lastFrequencyErrorHz(),
        (unsigned)g_radio.lastPacketHops()
    );
}

// Handle Wired USB Type-C Serial commands from Laptop / Android Phone (Zero Wi-Fi / Zero BT)
static void pollUsbSerialCommands() {
    while (Serial.available() > 0) {
        char c = (char)Serial.read();
        if (c == '\r') continue;
        if (c == '\n') {
            g_serial_line[g_serial_pos] = '\0';
            if (g_serial_pos > 0) {
                if (strncmp(g_serial_line, "SEND|", 5) == 0) {
                    // Format: SEND|<group_id>|<sender>|<dst>|<body>
                    char* p1 = g_serial_line + 5;
                    char* p2 = strchr(p1, '|');
                    if (p2) {
                        *p2 = '\0';
                        char* p3 = strchr(p2 + 1, '|');
                        if (p3) {
                            *p3 = '\0';
                            char* p4 = strchr(p3 + 1, '|');
                            if (p4) {
                                *p4 = '\0';
                                queueEncryptedLoRaMessage(p1, p2 + 1, p3 + 1, p4 + 1);
                            }
                        }
                    }
                } else if (strncmp(g_serial_line, "CALLSIGN|", 9) == 0) {
                    const char* cs = g_serial_line + 9;
                    size_t cslen = strlen(cs);
                    if (cslen >= 1 && cslen < sizeof(g_callsign)) {
                        strncpy(g_callsign, cs, sizeof(g_callsign) - 1);
                        g_callsign[sizeof(g_callsign) - 1] = '\0';
                        g_prefs.begin("stealthmesh", false);
                        g_prefs.putString("callsign", g_callsign);
                        g_prefs.end();
                        emitStatusJson();
                    }
                } else if (strncmp(g_serial_line, "POWER|", 6) == 0) {
                    int dbm = atoi(g_serial_line + 6);
                    if (dbm >= 2 && dbm <= 17) {
                        g_radio.setTxPowerDbm((int8_t)dbm);
                        emitStatusJson();
                    }
                } else if (strncmp(g_serial_line, "ROLE|", 5) == 0) {
                    const char* role = g_serial_line + 5;
                    if (strcmp(role, "GHOST") == 0 || strcmp(role, "1") == 0) {
                        g_ghost_mode = true;
                        mbedtls_platform_zeroize(g_pending_probe_nonce, sizeof(g_pending_probe_nonce));
                        emitStatusJson();
                    } else if (strcmp(role, "RELAY") == 0 || strcmp(role, "0") == 0) {
                        g_ghost_mode = false;
                        emitStatusJson();
                    }
                } else if (strncmp(g_serial_line, "PROFILE|", 8) == 0) {
                    const char* prof = g_serial_line + 8;
                    if (strcmp(prof, "STEALTH") == 0 || strcmp(prof, "FAST") == 0 || strcmp(prof, "1") == 0) {
                        g_radio.setRfProfile(1);
                        if (g_radio_ok) g_radio.startReceive();
                        emitStatusJson();
                    } else if (strcmp(prof, "REB") == 0 || strcmp(prof, "LONGRANGE") == 0 || strcmp(prof, "0") == 0) {
                        g_radio.setRfProfile(0);
                        if (g_radio_ok) g_radio.startReceive();
                        emitStatusJson();
                    }
                } else if (strncmp(g_serial_line, "TOD|", 4) == 0) {
                    const char* arg = g_serial_line + 4;
                    if (arg[0] == '1' && arg[1] == '|') {
                        uint32_t unix_sec = (uint32_t)strtoul(arg + 2, nullptr, 10);
                        if (unix_sec > 1000000UL) {
                            g_tod_enabled = true;
                            g_tod_base_unix = unix_sec;
                            g_tod_base_ms = millis();
                            g_last_tod_slot = unix_sec / 30UL;
                            if (g_radio.fhssToken() != 0) {
                                g_radio.applyTodSlot(g_last_tod_slot);
                            }
                            if (g_radio_ok) g_radio.startReceive();
                            emitStatusJson();
                        }
                    } else if (arg[0] == '0') {
                        g_tod_enabled = false;
                        g_last_tod_slot = 0;
                        if (g_radio.fhssToken() != 0) {
                            g_radio.setFhssToken(g_radio.fhssToken());
                        }
                        if (g_radio_ok) g_radio.startReceive();
                        emitStatusJson();
                    }
                } else if (strcmp(g_serial_line, "BEACON") == 0 || strcmp(g_serial_line, "PING") == 0) {
                    enqueueOneShotDiscoveryPing();
                } else if (strncmp(g_serial_line, "PROBE|", 6) == 0) {
                    enqueueLpiAdminProbe(g_serial_line + 6);
                } else if (strcmp(g_serial_line, "TELEMETRY") == 0) {
                    uint16_t bmv = g_power.readBatteryMillivolts();
                    enqueueRelayTelemetryAlert(bmv, g_power.estimateBatteryPercent(bmv), g_power.readChipTemperatureC());
                } else if (strncmp(g_serial_line, "RELAY_SEED|", 11) == 0) {
                    const char* arg = g_serial_line + 11;
                    size_t alen = strlen(arg);
                    if (alen == 8) {
                        char* endp = nullptr;
                        uint32_t tok = (uint32_t)strtoul(arg, &endp, 16);
                        if (endp != nullptr && *endp == '\0' && tok != 0) {
                            g_blind_relay_mode = true;
                            g_ghost_mode = false;
                            g_radio.setFhssToken(tok);
                            if (g_tod_enabled && g_tod_base_unix > 0) {
                                uint32_t cur_slot = (g_tod_base_unix + ((millis() - g_tod_base_ms) / 1000UL)) / 30UL;
                                g_last_tod_slot = cur_slot;
                                g_radio.applyTodSlot(cur_slot);
                            }
                            g_prefs.begin("stealthmesh", false);
                            g_prefs.putUInt("rtok", tok);
                            g_prefs.remove("rseed");
                            g_prefs.end();
                            if (g_radio_ok) g_radio.startReceive();
                            emitStatusJson();
                        }
                    } else if (alen >= 1 && alen <= 2) {
                        int rseed = atoi(arg);
                        if (rseed >= 0 && rseed <= 15) {
                            g_blind_relay_mode = true;
                            g_ghost_mode = false;
                            g_radio.setFhssSeed((uint8_t)rseed);
                            g_prefs.begin("stealthmesh", false);
                            g_prefs.putInt("rseed", rseed);
                            g_prefs.remove("rtok");
                            g_prefs.end();
                            if (g_radio_ok) g_radio.startReceive();
                            emitStatusJson();
                        }
                    }
                } else if (strcmp(g_serial_line, "STATUS") == 0 || strcmp(g_serial_line, "NEIGHBORS") == 0) {
                    emitStatusJson();
                } else if (strncmp(g_serial_line, "DIAG|", 5) == 0) {
                    // Bench diagnostics: DIAG|1 enables rx_raw/rx_err/rx_drop events, DIAG|0 disables them
                    g_diag_enabled = (g_serial_line[5] == '1');
                    emitDiagJson();
                } else if (strncmp(g_serial_line, "FHSS|", 5) == 0) {
                    // Bench diagnostics: FHSS|0 disables hardware frequency hopping (single channel), FHSS|1 restores it
                    if (g_serial_line[5] == '0' || g_serial_line[5] == '1') {
                        g_radio.setFhssEnabled(g_serial_line[5] == '1');
                        if (g_radio_ok) g_radio.startReceive();
                        emitDiagJson();
                    }
                } else if (strcmp(g_serial_line, "WIPE") == 0 || strcmp(g_serial_line, "DURESS_WIPE") == 0) {
                    wipeSessionKeys("usb_duress_wipe");
                } else if (strncmp(g_serial_line, "SECRET|", 7) == 0) {
                    const char* sec = g_serial_line + 7;
                    size_t slen = strlen(sec);
                    if (slen >= 8 && slen <= 128) {
                        // Stateless RAM-only key provisioning via PBKDF2-HMAC-SHA256 (10,000 rounds, domain salt)
                        static const unsigned char kSalt[] = "StealthMesh-v2-PBKDF2-868MHz";
                        if (mbedtls_pkcs5_pbkdf2_hmac_ext(
                                MBEDTLS_MD_SHA256,
                                (const unsigned char*)sec, slen,
                                kSalt, sizeof(kSalt) - 1,
                                10000,
                                sizeof(g_mesh_key),
                                g_mesh_key) == 0) {
                            g_key_provisioned = true;
                            g_blind_relay_mode = false;
                            uint32_t fhss_tok = deriveFhssTokenFromKey(g_mesh_key);
                            g_radio.setFhssToken(fhss_tok);
                            if (g_tod_enabled && g_tod_base_unix > 0) {
                                uint32_t cur_slot = (g_tod_base_unix + ((millis() - g_tod_base_ms) / 1000UL)) / 30UL;
                                g_last_tod_slot = cur_slot;
                                g_radio.applyTodSlot(cur_slot);
                            }
                            if (g_radio_ok) {
                                // Immediately retune passive receiver to the newly derived 32-bit FHSS schedule
                                g_radio.startReceive();
                            }
                            if (Serial.availableForWrite() >= 64) {
                                Serial.printf(
                                    "{\"event\":\"provisioned\",\"stateless_ram_only\":true,\"kdf\":\"pbkdf2_sha256\",\"fhss_seed\":%u,\"fhss_token\":\"%08lX\"}\n",
                                    (unsigned)g_radio.startChannelIndex(),
                                    (unsigned long)fhss_tok
                                );
                            }
                        }
                    }
                } else {
                    // Zero-command fallback: any plain text line from a phone is automatically encrypted & transmitted!
                    queueEncryptedLoRaMessage("mesh-default", g_callsign, "BROADCAST", g_serial_line);
                }
            }
            g_serial_pos = 0;
        } else if (g_serial_pos + 1 < sizeof(g_serial_line)) {
            g_serial_line[g_serial_pos++] = c;
        }
    }
}

void setup() {
    Serial.setTxBufferSize(2048);
    Serial.begin(115200);
    Serial.setTxTimeoutMs(5);
    randomSeed(esp_random());
    g_power.begin();
    pinMode(StealthPins::BOOT_BTN, INPUT_PULLUP);

    // HARD-KILL ALL 2.4 GHz RADIOS (Wi-Fi & Bluetooth permanently OFF — 0.00 mW emission!)
    WiFi.persistent(false);
    WiFi.disconnect(true);
    WiFi.mode(WIFI_OFF);
    esp_wifi_stop();
    esp_wifi_deinit();
    btStop();

    rotateEphemeralNodeId();

    // Load non-sensitive NVS metadata and scrub any legacy key entries (Stateless RAM-only node)
    g_prefs.begin("stealthmesh", false);
    g_boot_epoch = g_prefs.getUInt("epoch", 0) + 1;
    g_prefs.putUInt("epoch", g_boot_epoch);
    g_prefs.remove("mkey");
    String saved_cs = g_prefs.getString("callsign", "Боєць-1");
    strncpy(g_callsign, saved_cs.c_str(), sizeof(g_callsign) - 1);
    g_callsign[sizeof(g_callsign) - 1] = '\0';
    uint32_t saved_rtok = g_prefs.getUInt("rtok", 0);
    int saved_rseed = g_prefs.getInt("rseed", -1);
    g_prefs.end();

    mbedtls_platform_zeroize(g_mesh_key, sizeof(g_mesh_key));
    g_key_provisioned = false;
    if (saved_rtok != 0) {
        g_blind_relay_mode = true;
        g_ghost_mode = false;
        g_radio.setFhssToken(saved_rtok);
    } else if (saved_rseed >= 0 && saved_rseed <= 15) {
        g_blind_relay_mode = true;
        g_ghost_mode = false;
        g_radio.setFhssSeed((uint8_t)saved_rseed);
    } else {
        g_radio.setFhssSeed(0);
    }
    g_radio_ok = g_radio.begin(true, 12);
    if (g_radio_ok) {
        // Enter 100% passive silent LoRa receive mode (0 mW RF output until user explicitly sends a packet)
        g_radio.startReceive();
        digitalWrite(StealthPins::LED_PIN, HIGH); // Keep onboard LED OFF (active LOW) for visual stealth
    }
}

void loop() {
    pollUsbSerialCommands();

    // Hardware Panic Wipe: holding BOOT (GPIO9) for 2+ seconds zeroes RAM session keys & relay tokens immediately
    if (digitalRead(StealthPins::BOOT_BTN) == LOW) {
        if (g_boot_btn_pressed_at == 0) {
            g_boot_btn_pressed_at = millis();
        } else if (millis() - g_boot_btn_pressed_at >= 2000UL && (g_key_provisioned || g_blind_relay_mode)) {
            wipeSessionKeys("boot_button_panic");
        }
    } else {
        g_boot_btn_pressed_at = 0;
    }

    // Time-of-Day (TOD) 30-second FHSS epoch rotation so even passive start-channel listeners lose lock
    if (g_tod_enabled && g_tod_base_unix > 0 && g_radio.fhssToken() != 0 && g_radio_ok && !g_radio.isBusyReceiving()) {
        uint32_t cur_unix = g_tod_base_unix + ((millis() - g_tod_base_ms) / 1000UL);
        uint32_t cur_slot = cur_unix / 30UL;
        if (cur_slot != g_last_tod_slot) {
            g_last_tod_slot = cur_slot;
            g_radio.applyTodSlot(cur_slot);
            g_radio.startReceive();
        }
    }

    // Periodic status heartbeat strictly over wired USB Serial + throttled Last-Gasp low-battery alert (Relay role only)
    if ((millis() - g_last_heartbeat >= 3000UL) && (!g_radio_ok || !g_radio.isBusyReceiving())) {
        g_last_heartbeat = millis();
        uint8_t ver = g_radio.readChipVersion();
        bool was_ok = g_radio_ok;
        g_radio_ok = (ver == 0x12);
        if (!was_ok && g_radio_ok) {
            // Re-initialize SX1276 after cold-boot miss or brownout so registers & RX mode are restored
            g_radio_ok = g_radio.begin(g_radio.fhssEnabled(), 12);
            if (g_radio_ok) {
                g_radio.startReceive();
            }
        }
        emitStatusJson();

        uint16_t bmv = g_power.readBatteryMillivolts();
        if (!g_ghost_mode && g_radio_ok && g_key_provisioned && g_power.isLowBattery(bmv)) {
            if (g_last_low_bat_alert_ms == 0 || (millis() - g_last_low_bat_alert_ms) >= 1800000UL) {
                g_last_low_bat_alert_ms = millis();
                enqueueRelayTelemetryAlert(bmv, g_power.estimateBatteryPercent(bmv), g_power.readChipTemperatureC());
            }
        }
    }

    if (!g_radio_ok) {
        return;
    }

    // Passive LoRa 868 MHz Receive & Multi-Hop Relay (with full wire-frame de-whitening)
    uint8_t raw_air_buf[SMSH_MAX_FRAME_SIZE];
    size_t raw_air_len = 0;
    int16_t rssi = 0;
    float snr = 0.0f;

    if (g_radio.pollReceivedFrame(raw_air_buf, sizeof(raw_air_buf), raw_air_len, rssi, snr)) {
        if (g_diag_enabled && Serial.availableForWrite() >= 160) {
            Serial.printf(
                "{\"event\":\"rx_raw\",\"len\":%u,\"rssi\":%d,\"snr\":%.2f,\"fei_hz\":%ld,\"hops\":%u}\n",
                (unsigned)raw_air_len,
                (int)rssi,
                snr,
                (long)g_radio.lastFrequencyErrorHz(),
                (unsigned)g_radio.lastPacketHops()
            );
        }
        uint8_t raw_buf[SMSH_MAX_FRAME_SIZE];
        size_t raw_len = 0;
        MeshFrame rx_frame;
        bool frame_ok = PacketHandler::dewhitenWireFrame(raw_air_buf, raw_air_len, g_radio.fhssToken(), raw_buf, sizeof(raw_buf), raw_len) &&
                        PacketHandler::decodeFrame(raw_buf, raw_len, rx_frame);
        if (!frame_ok) {
            emitRxDropJson("frame_decode", rssi, snr, raw_air_len);
        }
        if (frame_ok) {
            if (g_blind_relay_mode && !g_key_provisioned) {
                // Blind Autonomous Relay: only forward sealed-size frames under a strict 24 pkt/min anti-DoS cap
                uint32_t now_blind = millis();
                if (now_blind - g_blind_window_start_ms >= 60000UL) {
                    g_blind_window_start_ms = now_blind;
                    g_blind_window_count = 0;
                }
                if (rx_frame.payload_len >= SMSH_MIN_SEALED_LEN &&
                    g_blind_window_count < 24 &&
                    strcmp(rx_frame.source, g_node_id) != 0 &&
                    !g_packets.isDuplicateAndRemember(rx_frame.message_id)) {
                    ++g_rx_count;
                    ++g_blind_window_count;
                    g_last_rssi = rssi;
                    g_last_snr = snr;
                    recordNeighbor(rx_frame.source, rssi, snr, 1);
                    if (rx_frame.hop_limit > 1) {
                        rx_frame.hop_limit -= 1;
                        if (g_tx_queue.enqueue(rx_frame)) {
                            ++g_relay_count;
                            g_next_tx_ready_ms = millis() + 140UL + (esp_random() % 620UL);
                        }
                    }
                }
            } else if (g_key_provisioned && strcmp(rx_frame.source, g_node_id) != 0) {
                MeshFrame decrypted_frame = rx_frame;
                // Authenticate and decrypt AES-256-GCM payload BEFORE updating deduplication cache or relaying
                if (PacketHandler::openFramePayload(decrypted_frame, g_mesh_key)) {
                    if (!g_packets.isDuplicateAndRemember(rx_frame.message_id)) {
                        ++g_rx_count;
                        g_last_rssi = rssi;
                        g_last_snr = snr;

                        bool is_beacon = (strcmp(rx_frame.destination, "BEACON") == 0);
                        bool is_telemetry = (strcmp(rx_frame.destination, "TELEMETRY") == 0);
                        bool is_admin_probe = (strcmp(rx_frame.destination, "ADMIN_PROBE") == 0);
                        bool is_admin_ack = (strcmp(rx_frame.destination, "ADMIN_ACK") == 0);
                        uint8_t initial_hops = is_beacon ? 3 : ((is_admin_probe || is_admin_ack) ? 4 : SMSH_DEFAULT_HOPS);
                        uint8_t hops_taken = (rx_frame.hop_limit <= initial_hops)
                            ? (uint8_t)(initial_hops - rx_frame.hop_limit + 1)
                            : 1;

                        recordNeighbor(decrypted_frame.source, rssi, snr, hops_taken);

                        if (is_beacon) {
                            if (Serial.availableForWrite() >= 32) {
                                Serial.printf(
                                    "{\"event\":\"beacon\",\"src\":\"%s\",\"hops\":%u,\"rssi\":%d,\"snr\":%.2f}\n",
                                    decrypted_frame.source,
                                    (unsigned)hops_taken,
                                    (int)rssi,
                                    snr
                                );
                            }
                        } else if (is_admin_probe) {
                            // Ghost fighter nodes NEVER auto-reply over RF to probes (zero involuntary emissions!)
                            if (!g_ghost_mode) {
                                char pbuf[SMSH_MAX_PAYLOAD + 1] = {};
                                memcpy(pbuf, decrypted_frame.payload, decrypted_frame.payload_len);
                                if (strncmp(pbuf, "PRB|", 4) == 0 && pbuf[4] != '\0') {
                                    strncpy(g_pending_probe_nonce, pbuf + 4, sizeof(g_pending_probe_nonce) - 1);
                                    g_pending_probe_nonce[sizeof(g_pending_probe_nonce) - 1] = '\0';
                                    // Desynchronized anti-correlation reply delay (650..5200 ms)
                                    g_pending_probe_ack_at_ms = millis() + 650UL + (esp_random() % 4551UL);
                                    g_pending_probe_low_pwr = (rssi > -82);
                                }
                                mbedtls_platform_zeroize(pbuf, sizeof(pbuf));
                            }
                        } else if (is_admin_ack) {
                            // LPI Probe ACK: emitted strictly as admin control telemetry, never shown in fighter chat!
                            char abuf[SMSH_MAX_PAYLOAD + 1] = {};
                            memcpy(abuf, decrypted_frame.payload, decrypted_frame.payload_len);
                            if (Serial.availableForWrite() >= 64) {
                                String safeAck = escapeJsonString(abuf, 96);
                                Serial.printf(
                                    "{\"event\":\"probe_ack\",\"src\":\"%s\",\"hops\":%u,\"rssi\":%d,\"snr\":%.2f,\"raw\":\"%s\"}\n",
                                    decrypted_frame.source,
                                    (unsigned)hops_taken,
                                    (int)rssi,
                                    snr,
                                    safeAck.c_str()
                                );
                            }
                            mbedtls_platform_zeroize(abuf, sizeof(abuf));
                        } else if (is_telemetry) {
                            char tbuf[SMSH_MAX_PAYLOAD + 1] = {};
                            memcpy(tbuf, decrypted_frame.payload, decrypted_frame.payload_len);
                            if (Serial.availableForWrite() >= 64) {
                                String safeTlm = escapeJsonString(tbuf, 96);
                                Serial.printf(
                                    "{\"event\":\"telemetry\",\"src\":\"%s\",\"hops\":%u,\"rssi\":%d,\"snr\":%.2f,\"raw\":\"%s\"}\n",
                                    decrypted_frame.source,
                                    (unsigned)hops_taken,
                                    (int)rssi,
                                    snr,
                                    safeTlm.c_str()
                                );
                            }
                            mbedtls_platform_zeroize(tbuf, sizeof(tbuf));
                        } else {
                            char text_buf[SMSH_MAX_PAYLOAD + 1] = {};
                            memcpy(text_buf, decrypted_frame.payload, decrypted_frame.payload_len);

                            char msg_group[24] = {};
                            char msg_sender[32] = {};
                            char msg_body[132] = {};
                            unpackEnvelope(
                                text_buf,
                                msg_group, sizeof(msg_group),
                                msg_sender, sizeof(msg_sender),
                                msg_body, sizeof(msg_body),
                                decrypted_frame.source
                            );
                            mbedtls_platform_zeroize(text_buf, sizeof(text_buf));

                            String safeGroup = escapeJsonString(msg_group, 24);
                            String safeSender = escapeJsonString(msg_sender, 32);
                            String safeMsg = escapeJsonString(msg_body, 132);
                            mbedtls_platform_zeroize(msg_body, sizeof(msg_body));
                            if (Serial.availableForWrite() >= 32) {
                                Serial.printf(
                                    "{\"event\":\"rx\",\"src\":\"%s\",\"dst\":\"%s\",\"group\":\"%s\",\"sender\":\"%s\",\"id\":\"%s\",\"hops\":%u,\"rssi\":%d,\"snr\":%.2f,\"msg\":\"%s\"}\n",
                                    decrypted_frame.source,
                                    decrypted_frame.destination,
                                    safeGroup.c_str(),
                                    safeSender.c_str(),
                                    decrypted_frame.message_id,
                                    (unsigned)hops_taken,
                                    (int)rssi,
                                    snr,
                                    safeMsg.c_str()
                                );
                            }
                        }

                        // Multi-Hop Relay: ONLY dedicated Relay nodes forward traffic; Ghost fighters stay 100% RF-silent!
                        if (!g_ghost_mode && strcmp(rx_frame.destination, g_node_id) != 0 && rx_frame.hop_limit > 1) {
                            rx_frame.hop_limit -= 1;
                            if (g_tx_queue.enqueue(rx_frame)) {
                                ++g_relay_count;
                                uint32_t jitter_ms = 120UL + (esp_random() % 601UL);
                                g_next_tx_ready_ms = millis() + jitter_ms;
                            }
                        }
                    }
                }
                mbedtls_platform_zeroize(&decrypted_frame, sizeof(decrypted_frame));
            }
        }
        mbedtls_platform_zeroize(raw_buf, sizeof(raw_buf));
        mbedtls_platform_zeroize(&rx_frame, sizeof(rx_frame));
    } else if (g_diag_enabled) {
        uint8_t err_reason = 0;
        int16_t err_rssi = 0;
        float err_snr = 0.0f;
        int32_t err_fei = 0;
        uint8_t err_hops = 0;
        if (g_radio.takeRxError(err_reason, err_rssi, err_snr, err_fei, err_hops) && Serial.availableForWrite() >= 160) {
            const char* rname = (err_reason == 1) ? "crc_err" : ((err_reason == 2) ? "aborted_rx" : "bad_len");
            Serial.printf(
                "{\"event\":\"rx_err\",\"reason\":\"%s\",\"rssi\":%d,\"snr\":%.2f,\"fei_hz\":%ld,\"hops\":%u,\"crc_total\":%lu,\"hdr_total\":%lu}\n",
                rname,
                (int)err_rssi,
                err_snr,
                (long)err_fei,
                (unsigned)err_hops,
                (unsigned long)g_radio.crcErrorCount(),
                (unsigned long)g_radio.validHeaderCount()
            );
        }
    }

    // Enqueue pending jittered LPI Probe ACK when its randomized anti-correlation timer matures (Relay role only)
    uint32_t now_ms = millis();
    if (!g_ghost_mode && g_pending_probe_nonce[0] != '\0' && (int32_t)(now_ms - g_pending_probe_ack_at_ms) >= 0) {
        char nonce_copy[17] = {};
        strncpy(nonce_copy, g_pending_probe_nonce, sizeof(nonce_copy) - 1);
        mbedtls_platform_zeroize(g_pending_probe_nonce, sizeof(g_pending_probe_nonce));
        enqueueLpiProbeAck(nonce_copy, g_pending_probe_low_pwr);
        mbedtls_platform_zeroize(nonce_copy, sizeof(nonce_copy));
    }

    // Transmit queued frame in an ultra-short 16-channel FHSS burst (with wire-frame whitening & LBT defer), then return to passive RX
    if (g_tx_enabled && g_tx_queue.size() > 0 && (int32_t)(now_ms - g_next_tx_ready_ms) >= 0) {
        if (g_radio.isBusyReceiving() && (g_tx_defer_started_ms == 0 || (now_ms - g_tx_defer_started_ms) < 1500UL)) {
            if (g_tx_defer_started_ms == 0) {
                g_tx_defer_started_ms = now_ms;
            }
            g_next_tx_ready_ms = now_ms + 45UL + (esp_random() % 85UL);
        } else {
            g_tx_defer_started_ms = 0;
            MeshFrame tx_frame;
            if (g_tx_queue.dequeue(tx_frame)) {
                uint8_t wire[SMSH_MAX_FRAME_SIZE - 2];
                size_t wire_len = 0;
                uint8_t air_wire[SMSH_MAX_FRAME_SIZE];
                size_t air_len = 0;
                uint16_t w_nonce = (uint16_t)(esp_random() & 0xFFFFU);
                if (PacketHandler::encodeFrame(tx_frame, wire, sizeof(wire), wire_len) &&
                    PacketHandler::whitenWireFrame(wire, wire_len, g_radio.fhssToken(), w_nonce, air_wire, sizeof(air_wire), air_len)) {
                    mbedtls_platform_zeroize(wire, sizeof(wire));
                    int8_t prev_dbm = g_radio.txPowerDbm();
                    int8_t target_dbm = selectAdaptiveUnicastPowerDbm(tx_frame.destination, prev_dbm);
                    if (g_lpi_ack_reduce_pwr && strcmp(tx_frame.destination, "ADMIN_ACK") == 0 && target_dbm > 5) {
                        target_dbm = 5; // LPI reduced burst (+5 dBm ~ 3.2 mW) when link margin is strong
                        g_lpi_ack_reduce_pwr = false;
                    }
                    bool lpi_reduced = (target_dbm != prev_dbm);
                    if (lpi_reduced) {
                        g_radio.setTxPowerDbm(target_dbm);
                    }
                    bool tx_done = g_radio.transmitFrame(air_wire, air_len, g_tx_enabled);
                    int8_t used_dbm = g_radio.txPowerDbm();
                    if (lpi_reduced) {
                        g_radio.setTxPowerDbm(prev_dbm);
                    }
                    if (tx_done) {
                        ++g_tx_count;
                        if (Serial.availableForWrite() >= 32) {
                            Serial.printf(
                                "{\"event\":\"tx_ok\",\"id\":\"%s\",\"dst\":\"%s\",\"bytes\":%u,\"tx_dbm\":%d,\"fhss_hops\":%u,\"dio2_pin\":%s,\"trace\":\"%s MHz\"}\n",
                                tx_frame.message_id,
                                tx_frame.destination,
                                (unsigned)air_len,
                                (int)used_dbm,
                                (unsigned)g_radio.lastPacketHops(),
                                g_radio.dio2PinVerified() ? "true" : "false",
                                g_radio.lastHopTrace()
                            );
                        }
                    } else if (Serial.availableForWrite() >= 128) {
                        Serial.printf(
                            "{\"event\":\"tx_fail\",\"id\":\"%s\",\"dst\":\"%s\",\"tx_dbm\":%d,\"ver\":\"0x%02X\",\"op_mode\":\"0x%02X\",\"irq\":\"0x%02X\",\"hops\":%u,\"trace\":\"%s\"}\n",
                            tx_frame.message_id,
                            tx_frame.destination,
                            (int)used_dbm,
                            (unsigned)g_radio.readChipVersion(),
                            (unsigned)g_radio.readOpMode(),
                            (unsigned)g_radio.readIrqFlags(),
                            (unsigned)g_radio.lastPacketHops(),
                            g_radio.lastHopTrace()
                        );
                    }
                } else {
                    mbedtls_platform_zeroize(wire, sizeof(wire));
                }
                mbedtls_platform_zeroize(&tx_frame, sizeof(tx_frame));
            }
        }
    }
}
