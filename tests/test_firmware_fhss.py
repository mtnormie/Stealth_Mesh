"""Automated hardware-in-the-loop register tests for ESP32-C3 + SX1276 FHSS firmware."""

from __future__ import annotations

from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


REPO_ROOT = Path(__file__).resolve().parent.parent
FIRMWARE_DIR = REPO_ROOT / "firmware"


_ARDUINO_MOCK_H = r"""#ifndef ARDUINO_H
#define ARDUINO_H

#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>

#define IRAM_ATTR
#define OUTPUT 1
#define INPUT 0
#define INPUT_PULLUP 2
#define LOW 0
#define HIGH 1
#define RISING 1

extern uint32_t g_mock_millis;
extern uint32_t g_mock_adc_mv;
extern float g_mock_temp_c;
extern int g_mock_pin_state[32];
extern void (*g_mock_dio2_isr)();

inline uint32_t millis() { return g_mock_millis; }
inline void delay(uint32_t ms) { g_mock_millis += ms; }
inline void delayMicroseconds(uint32_t) {}
inline void pinMode(int, int) {}
inline uint32_t analogReadMilliVolts(int) { return g_mock_adc_mv; }
inline float temperatureRead() { return g_mock_temp_c; }
inline void digitalWrite(int pin, int val) {
    if (pin >= 0 && pin < 32) g_mock_pin_state[pin] = val;
}
inline int digitalRead(int pin) {
    return (pin >= 0 && pin < 32) ? g_mock_pin_state[pin] : LOW;
}
inline int digitalPinToInterrupt(int pin) { return pin; }
inline void attachInterrupt(int, void (*isr)(), int) { g_mock_dio2_isr = isr; }

#endif
"""

_SPI_MOCK_H = r"""#ifndef SPI_H
#define SPI_H

#include <stdint.h>

#define MSBFIRST 1
#define SPI_MODE0 0

struct SPISettings {
    SPISettings(uint32_t, int, int) {}
};

extern uint8_t g_sx1276_regs[256];
extern uint8_t g_sx1276_fifo[256];

class MockSPIClass {
public:
    void begin(int, int, int, int) {}
    void beginTransaction(SPISettings) { phase_ = 0; }
    void endTransaction() { phase_ = 0; }

    uint8_t transfer(uint8_t b) {
        if (phase_ == 0) {
            write_mode_ = (b & 0x80U) != 0;
            reg_ = b & 0x7FU;
            phase_ = 1;
            return 0;
        }
        if (reg_ == 0x00U) {
            uint8_t ptr = g_sx1276_regs[0x0DU];
            uint8_t prev = g_sx1276_fifo[ptr];
            if (write_mode_) {
                g_sx1276_fifo[ptr] = b;
            }
            g_sx1276_regs[0x0DU] = (uint8_t)(ptr + 1U);
            return prev;
        }
        uint8_t prev = g_sx1276_regs[reg_];
        if (write_mode_) {
            if (reg_ == 0x12U) {
                // SX1276 RegIrqFlags clears bits written as 1
                g_sx1276_regs[0x12U] &= (uint8_t)(~b);
            } else {
                g_sx1276_regs[reg_] = b;
            }
        }
        return prev;
    }

private:
    int phase_ = 0;
    bool write_mode_ = false;
    uint8_t reg_ = 0;
};

extern MockSPIClass SPI;

#endif
"""

_TEST_HARNESS_CPP = r"""#include "stealth_mesh.h"
#include <Arduino.h>
#include <SPI.h>
#include <assert.h>
#include <string.h>

uint32_t g_mock_millis = 1000;
uint32_t g_mock_adc_mv = 1990;
float g_mock_temp_c = 27.5f;
int g_mock_pin_state[32] = {};
void (*g_mock_dio2_isr)() = nullptr;
uint8_t g_sx1276_regs[256] = {};
uint8_t g_sx1276_fifo[256] = {};
MockSPIClass SPI;

static uint32_t readConfiguredFreqHz() {
    uint64_t frf = ((uint64_t)g_sx1276_regs[0x06] << 16) |
                   ((uint64_t)g_sx1276_regs[0x07] << 8)  |
                   ((uint64_t)g_sx1276_regs[0x08]);
    // Round back to nearest 100 kHz channel center
    uint64_t hz = (frf * 32000000ULL + (1ULL << 18)) >> 19;
    return (uint32_t)((hz + 50000ULL) / 100000ULL * 100000ULL);
}

int main() {
    g_sx1276_regs[0x42] = 0x12; // SX1276 silicon version

    RadioDriver radio;
    radio.setFhssSeed(0);
    assert(radio.begin(true, 5));
    assert(radio.readHopPeriod() == 5);
    assert(radio.txPowerDbm() == 17);
    assert(g_sx1276_regs[0x09] == 0x8F);

    // 1. Provisioning a new FHSS seed + startReceive() must immediately retune receiver
    radio.setFhssSeed(9); // FHSS_CHANNELS_HZ[9] == 860.9 MHz
    radio.startReceive();
    assert(radio.currentFreqHz() == 860900000UL);
    assert(readConfiguredFreqHz() == 860900000UL);

    // 2. Simulate 3 intra-packet FHSS hops during RX followed by RX_DONE:
    //    synthesizer must follow hops and then immediately return to base channel 9 (860.9 MHz)
    for (uint8_t hop = 1; hop <= 3; ++hop) {
        g_sx1276_regs[0x1C] = hop;  // RegHopChannel
        g_sx1276_regs[0x12] |= 0x02; // IRQ_FHSS_CHANGE
        g_mock_pin_state[StealthPins::LORA_DIO2] = HIGH;
        if (g_mock_dio2_isr) g_mock_dio2_isr();
        uint8_t dummy[32];
        size_t out_len = 0;
        int16_t rssi = 0;
        float snr = 0.0f;
        assert(!radio.pollReceivedFrame(dummy, sizeof(dummy), out_len, rssi, snr));
        g_mock_pin_state[StealthPins::LORA_DIO2] = LOW;
        g_mock_millis += 20;
    }
    // After hop 3: idx = (3 * 7 + 9) & 0x0F = 30 & 0x0F = 14 -> 866.9 MHz
    assert(radio.currentFreqHz() == 866900000UL);
    assert(radio.dio2PinVerified());

    // Deliver RX_DONE with 5-byte payload
    const uint8_t sample[5] = {'T', 'E', 'S', 'T', '1'};
    memcpy(g_sx1276_fifo + 0x10, sample, 5);
    g_sx1276_regs[0x10] = 0x10; // FIFO_RX_CURRENT_ADDR
    g_sx1276_regs[0x13] = 5;    // RX_NB_BYTES
    g_sx1276_regs[0x19] = 32;   // SNR = +8.0 dB
    g_sx1276_regs[0x1A] = 90;   // RSSI = -67 dBm
    g_sx1276_regs[0x12] = 0x40; // IRQ_RX_DONE

    uint8_t rx_out[32] = {};
    size_t rx_len = 0;
    int16_t rssi_dbm = 0;
    float snr_db = 0.0f;
    assert(radio.pollReceivedFrame(rx_out, sizeof(rx_out), rx_len, rssi_dbm, snr_db));
    assert(rx_len == 5);
    assert(memcmp(rx_out, sample, 5) == 0);
    assert(radio.lastPacketHops() == 3);
    assert(strstr(radio.lastHopTrace(), "860.9->") == radio.lastHopTrace());
    // CRITICAL: receiver must be back on base channel 860.9 MHz for the next packet!
    assert(radio.currentFreqHz() == 860900000UL);
    assert(readConfiguredFreqHz() == 860900000UL);

    // 3. Simulate mid-packet hop followed by CRC error: must also restore base channel
    g_sx1276_regs[0x1C] = 2;
    g_sx1276_regs[0x12] = 0x02; // IRQ_FHSS_CHANGE
    assert(!radio.pollReceivedFrame(rx_out, sizeof(rx_out), rx_len, rssi_dbm, snr_db));
    assert(radio.currentFreqHz() != 860900000UL);
    g_sx1276_regs[0x12] = 0x40 | 0x20; // IRQ_RX_DONE | IRQ_PAYLOAD_CRC_ERR
    g_sx1276_regs[0x13] = 12;
    assert(!radio.pollReceivedFrame(rx_out, sizeof(rx_out), rx_len, rssi_dbm, snr_db));
    assert(radio.currentFreqHz() == 860900000UL);
    assert(readConfiguredFreqHz() == 860900000UL);

    // 4. Simulate aborted phantom packet (hops once, then silence > 200 ms without RX_DONE): must self-heal
    g_sx1276_regs[0x1C] = 1;
    g_sx1276_regs[0x12] = 0x02;
    assert(!radio.pollReceivedFrame(rx_out, sizeof(rx_out), rx_len, rssi_dbm, snr_db));
    assert(radio.currentFreqHz() != 860900000UL);
    assert(radio.isBusyReceiving());
    g_mock_millis += 250;
    assert(!radio.pollReceivedFrame(rx_out, sizeof(rx_out), rx_len, rssi_dbm, snr_db));
    assert(radio.currentFreqHz() == 860900000UL);
    assert(!radio.isBusyReceiving());

    // 5. Listen-Before-Talk RegModemStat carrier sense & TX power clamping (2..17 dBm)
    g_sx1276_regs[0x18] = 0x01; // Unsynchronized ambient noise bit alone should not block
    assert(!radio.isBusyReceiving());
    g_sx1276_regs[0x18] = 0x02; // Synchronized preamble active
    assert(radio.isBusyReceiving());
    g_sx1276_regs[0x18] = 0x00;

    radio.setTxPowerDbm(-5);
    assert(radio.txPowerDbm() == 2);
    assert(g_sx1276_regs[0x09] == 0x80);
    radio.setTxPowerDbm(25);
    assert(radio.txPowerDbm() == 17);
    assert(g_sx1276_regs[0x09] == 0x8F);
    radio.setTxPowerDbm(5);
    assert(radio.txPowerDbm() == 5);
    assert(g_sx1276_regs[0x09] == 0x83);

    // 7. Verify PowerManager Li-Ion voltage divider, % curve, and low-battery threshold
    PowerManager pm;
    pm.begin();
    g_mock_adc_mv = 2050; // 4100 mV across 1:2 divider
    uint16_t bmv = pm.readBatteryMillivolts();
    assert(bmv == 4100);
    assert(pm.estimateBatteryPercent(bmv) >= 90);
    assert(!pm.isLowBattery(bmv));

    g_mock_adc_mv = 1700; // 3400 mV -> low battery!
    uint16_t low_mv = pm.readBatteryMillivolts();
    assert(low_mv == 3400);
    assert(pm.isLowBattery(low_mv));
    assert(pm.estimateBatteryPercent(low_mv) <= 15);
    assert(pm.readChipTemperatureC() == 27);

    // 8. Verify 32-bit nonlinear FHSS token schedule:
    //    no two consecutive hops ever dwell on the same channel, and distinct tokens
    //    sharing the same start channel diverge onto different hop trajectories
    radio.setFhssToken(0x13579BDFUL);
    uint8_t base_ch_a = radio.startChannelIndex();
    radio.startReceive();
    uint32_t prev_hz = radio.currentFreqHz();
    uint32_t trace_a[8] = {};
    for (uint8_t hop = 1; hop <= 8; ++hop) {
        g_sx1276_regs[0x1C] = hop;
        g_sx1276_regs[0x12] = 0x02;
        assert(!radio.pollReceivedFrame(rx_out, sizeof(rx_out), rx_len, rssi_dbm, snr_db));
        uint32_t cur_hz = radio.currentFreqHz();
        assert(cur_hz != prev_hz); // never dwells on same frequency across consecutive hops
        trace_a[hop - 1] = cur_hz;
        prev_hz = cur_hz;
    }

    // Find another token with the exact same start channel and confirm trajectory divergence
    uint32_t tok_b = 0x2468ACE0UL;
    while (true) {
        radio.setFhssToken(tok_b);
        if (radio.startChannelIndex() == base_ch_a && tok_b != 0x13579BDFUL) break;
        ++tok_b;
    }
    radio.startReceive();
    bool diverged = false;
    for (uint8_t hop = 1; hop <= 8; ++hop) {
        g_sx1276_regs[0x1C] = hop;
        g_sx1276_regs[0x12] = 0x02;
        assert(!radio.pollReceivedFrame(rx_out, sizeof(rx_out), rx_len, rssi_dbm, snr_db));
        if (radio.currentFreqHz() != trace_a[hop - 1]) {
            diverged = true;
        }
    }
    assert(diverged);

    radio.clearFhssKey();
    assert(radio.fhssToken() == 0);
    assert(radio.startChannelIndex() == 0);

    // 9. Verify EmbeddedMessageQueue::clear() and PacketHandler hop_limit malleability rejection
    EmbeddedMessageQueue q;
    MeshFrame f = {};
    f.version = SMSH_VERSION;
    f.hop_limit = SMSH_DEFAULT_HOPS;
    strcpy(f.packet_id, "P-ABCDEF01");
    strcpy(f.message_id, "M-12345678");
    strcpy(f.source, "N-A1B2");
    strcpy(f.destination, "BROADCAST");
    f.payload_len = 32;
    assert(q.enqueue(f));
    assert(q.size() == 1);
    q.clear();
    assert(q.size() == 0);

    uint8_t wire[SMSH_MAX_FRAME_SIZE] = {};
    size_t wire_len = 0;
    assert(PacketHandler::encodeFrame(f, wire, sizeof(wire), wire_len));
    MeshFrame decoded = {};
    assert(PacketHandler::decodeFrame(wire, wire_len, decoded));
    assert(decoded.hop_limit == SMSH_DEFAULT_HOPS);

    // Attacker modifies hop_limit to 255 and recomputes CRC-32 -> must be rejected!
    wire[5] = 255;
    uint32_t forged_crc = PacketHandler::computeCrc32(wire, wire_len - 4);
    wire[wire_len - 4] = (uint8_t)((forged_crc >> 24) & 0xFF);
    wire[wire_len - 3] = (uint8_t)((forged_crc >> 16) & 0xFF);
    wire[wire_len - 2] = (uint8_t)((forged_crc >> 8) & 0xFF);
    wire[wire_len - 1] = (uint8_t)(forged_crc & 0xFF);
    assert(!PacketHandler::decodeFrame(wire, wire_len, decoded));

    // Verify 128-entry deduplication ring & clearDeduplicationCache
    PacketHandler ph;
    for (int i = 0; i < 100; ++i) {
        char mid[24];
        snprintf(mid, sizeof(mid), "M-%08X", i + 1);
        assert(!ph.isDuplicateAndRemember(mid));
    }
    // Entry #1 must still be remembered (capacity 128 > 32!)
    assert(ph.isDuplicateAndRemember("M-00000001"));
    ph.clearDeduplicationCache();
    assert(!ph.isDuplicateAndRemember("M-00000001"));

    // 10. Verify Dynamic Per-Group SyncWord, SF7/250kHz ~55ms Stealth Burst Profile, and 30s TOD-FHSS rotation
    radio.setFhssToken(0xCAFEBABEUL);
    radio.startReceive();
    uint8_t sw1 = radio.syncWord();
    assert(sw1 != 0x12 && sw1 != 0x34 && sw1 != 0x2B);
    assert((sw1 & 0x0FU) >= 1U && (sw1 & 0x0FU) <= 14U);
    assert(((sw1 >> 4) & 0x0FU) >= 1U && ((sw1 >> 4) & 0x0FU) <= 14U);
    assert(g_sx1276_regs[0x39] == sw1); // SX1276 RegSyncWord updated

    radio.setRfProfile(1); // STEALTH_FAST: SF7 / BW 250 kHz / HopPeriod 16
    assert(radio.rfProfile() == 1);
    assert(g_sx1276_regs[0x1D] == 0x82);
    assert(g_sx1276_regs[0x1E] == 0x74);
    assert(radio.readHopPeriod() == 16);

    radio.setRfProfile(0); // REB_LONGRANGE: SF9 / BW 250 kHz / HopPeriod 12
    assert(radio.rfProfile() == 0);
    assert(g_sx1276_regs[0x1D] == 0x82);
    assert(g_sx1276_regs[0x1E] == 0x94);
    assert(radio.readHopPeriod() == 12);

    // TOD 30-second epoch slot rotation shifts start frequency, SyncWord, and hop trajectory while keeping base token invariant
    radio.applyTodSlot(59900000UL);
    uint8_t slot_a_ch = radio.startChannelIndex();
    uint8_t slot_a_sw = radio.syncWord();
    assert(radio.fhssToken() == 0xCAFEBABEUL);
    bool slot_shifted = false;
    for (uint32_t s = 59900001UL; s <= 59900010UL; ++s) {
        radio.applyTodSlot(s);
        if (radio.startChannelIndex() != slot_a_ch || radio.syncWord() != slot_a_sw) {
            slot_shifted = true;
            break;
        }
    }
    assert(slot_shifted);
    assert(radio.fhssToken() == 0xCAFEBABEUL);

    // 11. Verify Full Wire-Frame Cryptographic Whitening (zero cleartext "SMSH", IDs, or headers on airwaves)
    uint8_t clean_wire[SMSH_MAX_FRAME_SIZE - 2] = {};
    size_t clean_len = 0;
    assert(PacketHandler::encodeFrame(f, clean_wire, sizeof(clean_wire), clean_len));
    assert(memcmp(clean_wire, "SMSH", 4) == 0);

    uint8_t air_1[SMSH_MAX_FRAME_SIZE] = {};
    size_t air_1_len = 0;
    uint8_t air_2[SMSH_MAX_FRAME_SIZE] = {};
    size_t air_2_len = 0;
    assert(PacketHandler::whitenWireFrame(clean_wire, clean_len, 0xCAFEBABEUL, 0x1234U, air_1, sizeof(air_1), air_1_len));
    assert(PacketHandler::whitenWireFrame(clean_wire, clean_len, 0xCAFEBABEUL, 0x9876U, air_2, sizeof(air_2), air_2_len));
    assert(air_1_len == clean_len + 2U);
    assert(air_2_len == clean_len + 2U);
    // Air frames with different per-packet nonces must look completely uncorrelated (blocks hop-to-hop bitwise correlation)
    assert(memcmp(air_1 + 2, air_2 + 2, clean_len) != 0);
    // Neither "SMSH" nor "BROADCAST" may appear anywhere in whitened RF bytes!
    for (size_t i = 0; i + 4 <= air_1_len; ++i) {
        assert(memcmp(air_1 + i, "SMSH", 4) != 0);
    }
    for (size_t i = 0; i + 9 <= air_1_len; ++i) {
        assert(memcmp(air_1 + i, "BROADCAST", 9) != 0);
    }

    // Wrong group token cannot de-whiten into a valid frame
    uint8_t wrong_out[SMSH_MAX_FRAME_SIZE] = {};
    size_t wrong_len = 0;
    MeshFrame wrong_frame = {};
    assert(PacketHandler::dewhitenWireFrame(air_1, air_1_len, 0xDEADBEEFUL, wrong_out, sizeof(wrong_out), wrong_len));
    assert(!PacketHandler::decodeFrame(wrong_out, wrong_len, wrong_frame));

    // Matching group token recovers byte-identical wire frame
    uint8_t rec_out[SMSH_MAX_FRAME_SIZE] = {};
    size_t rec_len = 0;
    MeshFrame rec_frame = {};
    assert(PacketHandler::dewhitenWireFrame(air_1, air_1_len, 0xCAFEBABEUL, rec_out, sizeof(rec_out), rec_len));
    assert(rec_len == clean_len);
    assert(memcmp(rec_out, clean_wire, clean_len) == 0);
    assert(PacketHandler::decodeFrame(rec_out, rec_len, rec_frame));
    assert(strcmp(rec_frame.destination, "BROADCAST") == 0);

    return 0;
}
"""

_MBEDTLS_GCM_MOCK_H = r"""#ifndef MBEDTLS_GCM_H
#define MBEDTLS_GCM_H
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#define MBEDTLS_CIPHER_ID_AES 2
#define MBEDTLS_GCM_ENCRYPT 1
struct mbedtls_gcm_context { uint8_t key[32]; };
inline void mbedtls_gcm_init(mbedtls_gcm_context* ctx) { memset(ctx, 0, sizeof(*ctx)); }
inline void mbedtls_gcm_free(mbedtls_gcm_context* ctx) { memset(ctx, 0, sizeof(*ctx)); }
inline int mbedtls_gcm_setkey(mbedtls_gcm_context* ctx, int, const unsigned char* key, unsigned int bits) {
    if (bits != 256) return -1;
    memcpy(ctx->key, key, 32);
    return 0;
}
inline int mbedtls_gcm_crypt_and_tag(mbedtls_gcm_context* ctx, int, size_t len,
    const unsigned char* iv, size_t, const unsigned char* aad, size_t aad_len,
    const unsigned char* in, unsigned char* out, size_t tag_len, unsigned char* tag) {
    for (size_t i = 0; i < len; ++i) out[i] = (unsigned char)(in[i] ^ ctx->key[i % 32] ^ iv[i % 12]);
    memset(tag, 0xA5, tag_len);
    for (size_t i = 0; i < aad_len; ++i) tag[i % tag_len] ^= aad[i];
    return 0;
}
inline int mbedtls_gcm_auth_decrypt(mbedtls_gcm_context* ctx, size_t len,
    const unsigned char* iv, size_t, const unsigned char* aad, size_t aad_len,
    const unsigned char* tag, size_t tag_len, const unsigned char* in, unsigned char* out) {
    unsigned char exp[16];
    memset(exp, 0xA5, tag_len);
    for (size_t i = 0; i < aad_len; ++i) exp[i % tag_len] ^= aad[i];
    if (memcmp(exp, tag, tag_len) != 0) return -1;
    for (size_t i = 0; i < len; ++i) out[i] = (unsigned char)(in[i] ^ ctx->key[i % 32] ^ iv[i % 12]);
    return 0;
}
#endif
"""


@unittest.skipUnless(shutil.which("g++") is not None, "g++ compiler required for C++ firmware tests")
class FirmwareFhssDriverTests(unittest.TestCase):
    """Compile and execute the C++ SX1276 RadioDriver FHSS state machine against a register mock."""

    def test_sx1276_fhss_channel_recovery_watchdog_and_power_control(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            (tmp_path / "Arduino.h").write_text(_ARDUINO_MOCK_H, encoding="utf-8")
            (tmp_path / "SPI.h").write_text(_SPI_MOCK_H, encoding="utf-8")
            mbed_dir = tmp_path / "mbedtls"
            mbed_dir.mkdir(parents=True, exist_ok=True)
            (mbed_dir / "gcm.h").write_text(_MBEDTLS_GCM_MOCK_H, encoding="utf-8")
            harness_cpp = tmp_path / "harness.cpp"
            harness_cpp.write_text(_TEST_HARNESS_CPP, encoding="utf-8")
            binary = tmp_path / "fhss_test_bin"

            compile_res = subprocess.run(
                [
                    "g++",
                    "-std=c++17",
                    "-O2",
                    "-Wall",
                    "-Wextra",
                    "-Werror",
                    f"-I{tmp_path}",
                    f"-I{FIRMWARE_DIR / 'include'}",
                    str(FIRMWARE_DIR / "src" / "radio_driver.cpp"),
                    str(FIRMWARE_DIR / "src" / "packet_handler.cpp"),
                    str(FIRMWARE_DIR / "src" / "message_queue.cpp"),
                    str(FIRMWARE_DIR / "src" / "power_manager.cpp"),
                    str(harness_cpp),
                    "-o",
                    str(binary),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(
                compile_res.returncode,
                0,
                f"g++ compilation failed:\n{compile_res.stderr}",
            )

            run_res = subprocess.run(
                [str(binary)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(
                run_res.returncode,
                0,
                f"C++ FHSS test harness failed:\n{run_res.stderr}\n{run_res.stdout}",
            )


if __name__ == "__main__":
    unittest.main()
