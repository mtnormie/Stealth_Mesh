#ifndef STEALTH_MESH_H
#define STEALTH_MESH_H

#include <stdint.h>
#include <stddef.h>

// Exact pinout: ESP32-C3 SuperMini (U1) <-> HopeRF RFM95W-868S2 (SX1276, U2)
namespace StealthPins {
    constexpr int SPI_SCK   = 4;  // RFM95W Pin 4  (SCK)
    constexpr int SPI_MISO  = 5;  // RFM95W Pin 2  (MISO)
    constexpr int SPI_MOSI  = 6;  // RFM95W Pin 3  (MOSI)
    constexpr int LORA_NSS  = 7;  // RFM95W Pin 5  (NSS / CS)
    constexpr int LORA_RST  = 3;  // RFM95W Pin 6  (RESET)
    constexpr int LORA_DIO0 = 2;  // RFM95W Pin 14 (DIO0: RxDone / TxDone)
    constexpr int LORA_DIO2 = 1;  // RFM95W Pin 16 (DIO2: FhssChangeChannel)
    constexpr int LED_PIN   = 8;  // ESP32-C3 SuperMini onboard blue LED (active LOW)
    constexpr int BOOT_BTN  = 9;  // ESP32-C3 SuperMini BOOT button (GPIO9, active LOW)
    constexpr int VBAT_ADC  = 0;  // GPIO0 (ADC1_CH0): 100k/100k Li-Ion battery voltage divider
}

// Binary Wire Frame Constants (matches core/packet.py)
constexpr uint8_t  SMSH_MAGIC[4]       = {'S', 'M', 'S', 'H'};
constexpr uint8_t  SMSH_VERSION        = 1;
constexpr uint8_t  SMSH_DEFAULT_HOPS   = 6;
constexpr uint8_t  SMSH_MAX_HOPS       = 8;
constexpr size_t   SMSH_MIN_SEALED_LEN = 29;  // 12B IV + >=1B ciphertext + 16B GCM tag
constexpr size_t   SMSH_MAX_FRAME_SIZE = 252; // Fits within SX1276 255-byte FIFO including 2B wire whitening nonce
constexpr size_t   SMSH_MAX_ID_LEN     = 36;
constexpr size_t   SMSH_MAX_PAYLOAD    = 160;
constexpr size_t   SMSH_MAX_NEIGHBORS  = 16;

struct NeighborEntry {
    bool     active;
    char     node_id[SMSH_MAX_ID_LEN + 1];
    int16_t  last_rssi_dbm;
    float    last_snr_db;
    uint8_t  hops;
    uint32_t rx_packets;
    uint32_t last_seen_ms;
};

struct MeshFrame {
    uint8_t  version;
    uint8_t  hop_limit;
    char     packet_id[SMSH_MAX_ID_LEN + 1];
    char     message_id[SMSH_MAX_ID_LEN + 1];
    char     source[SMSH_MAX_ID_LEN + 1];
    char     destination[SMSH_MAX_ID_LEN + 1];
    uint8_t  payload[SMSH_MAX_PAYLOAD];
    uint16_t payload_len;
    int16_t  last_rssi_dbm;
    float    last_snr_db;
};

// Radio Driver API (SX1276 SPI + Hardware FHSS)
class RadioDriver {
public:
    bool begin(bool enable_fhss = true, uint8_t hop_period_symbols = 12);
    uint8_t readChipVersion();
    uint8_t readHopPeriod();
    uint8_t readOpMode();
    uint8_t readIrqFlags();
    void setChannelByIndex(uint8_t channel_index);
    void setFrequencyHz(uint32_t freq_hz);
    void setTxPowerDbm(int8_t power_dbm);
    void setRfProfile(uint8_t profile);
    void startReceive();
    bool transmitFrame(const uint8_t* data, size_t len, bool allow_tx = true);
    bool pollReceivedFrame(uint8_t* out_buf, size_t max_len, size_t& out_len, int16_t& rssi_dbm, float& snr_db);
    bool isBusyReceiving();
    void handleFhssInterrupt();
    void sleep();
    void standby();

    uint32_t totalFhssHops() const { return total_fhss_hops_; }
    uint8_t  lastPacketHops() const { return last_packet_hops_; }
    bool     dio2PinVerified() const { return dio2_pin_verified_; }
    uint32_t currentFreqHz() const { return current_freq_hz_; }
    int8_t   txPowerDbm() const { return tx_power_dbm_; }
    uint8_t  rfProfile() const { return rf_profile_; }
    uint8_t  syncWord() const { return sync_word_; }
    const char* lastHopTrace() const { return last_hop_trace_; }
    void setFhssSeed(uint8_t seed);
    void setFhssToken(uint32_t token);
    void applyTodSlot(uint32_t epoch_slot);
    void clearFhssKey();
    uint32_t fhssToken() const { return base_fhss_token_; }
    uint8_t startChannelIndex() const {
        return use_token_schedule_ ? (hop_schedule_[0] & 0x0FU) : (fhss_seed_ & 0x0FU);
    }

    // --- RF link diagnostics (bench testing) ---
    /** Enable/disable SX1276 hardware FHSS (HopPeriod register); takes effect on next startReceive()/TX. */
    void setFhssEnabled(bool enabled);
    bool fhssEnabled() const { return fhss_enabled_; }
    /** Read the SX1276 LoRa frequency-error indicator (RegFei*) of the last received packet in Hz. */
    int32_t readFrequencyErrorHz();
    /**
     * Pop the last pending RX failure (if any).
     * reason: 1 = payload CRC error, 2 = aborted mid-air (no RxDone after hops), 3 = invalid length.
     */
    bool takeRxError(uint8_t& reason, int16_t& rssi_dbm, float& snr_db, int32_t& fei_hz, uint8_t& hops);
    uint32_t crcErrorCount() const { return crc_err_count_; }
    uint32_t validHeaderCount() const { return valid_header_count_; }
    uint32_t abortedRxCount() const { return aborted_rx_count_; }
    int32_t  lastFrequencyErrorHz() const { return last_fei_hz_; }

private:
    void rebuildScheduleFromEffectiveToken(uint32_t effective_token);

    uint32_t total_fhss_hops_   = 0;
    uint32_t last_rx_hop_ms_    = 0;
    uint32_t base_fhss_token_   = 0;
    uint32_t active_tod_slot_   = 0;
    uint8_t  last_packet_hops_  = 0;
    uint8_t  cur_packet_hops_   = 0;
    uint8_t  fhss_seed_         = 3;
    uint8_t  rf_profile_        = 0;     // 0 = REB SF9/125kHz, 1 = STEALTH SF7/250kHz (~55ms)
    uint8_t  sync_word_         = 0x2B;
    int8_t   tx_power_dbm_      = 17;
    bool     fhss_enabled_      = true;
    bool     use_token_schedule_ = false;
    bool     in_tx_             = false;
    bool     dio2_pin_verified_ = false;
    uint32_t current_freq_hz_   = 868100000UL;
    uint8_t  hop_schedule_[64]  = {};
    char     last_hop_trace_[128] = "868.1";

    // RF link diagnostics state
    uint32_t crc_err_count_      = 0;
    uint32_t valid_header_count_ = 0;
    uint32_t aborted_rx_count_   = 0;
    int32_t  last_fei_hz_        = 0;
    bool     rx_err_pending_     = false;
    uint8_t  rx_err_reason_      = 0;
    int16_t  rx_err_rssi_        = 0;
    float    rx_err_snr_         = 0.0f;
    int32_t  rx_err_fei_hz_      = 0;
    uint8_t  rx_err_hops_        = 0;
    void recordRxError(uint8_t reason);
};

// Packet Handler API (SMSH Binary Wire Format + Wire Whitening + AES-256-GCM + CRC-32 + Deduplication)
class PacketHandler {
public:
    static bool isValidSafeId(const char* id_str, size_t max_len);
    static uint32_t computeCrc32(const uint8_t* data, size_t len);
    static bool sealFramePayload(MeshFrame& frame, const uint8_t key[32], const uint8_t iv[12]);
    static bool openFramePayload(MeshFrame& frame, const uint8_t key[32]);
    static bool encodeFrame(const MeshFrame& frame, uint8_t* out_buf, size_t max_len, size_t& out_len);
    static bool decodeFrame(const uint8_t* raw, size_t raw_len, MeshFrame& out_frame);
    static bool whitenWireFrame(
        const uint8_t* plain_wire,
        size_t plain_len,
        uint32_t fhss_token,
        uint16_t wire_nonce,
        uint8_t* out_air,
        size_t max_air_len,
        size_t& out_air_len
    );
    static bool dewhitenWireFrame(
        const uint8_t* raw_air,
        size_t raw_air_len,
        uint32_t fhss_token,
        uint8_t* out_plain,
        size_t max_plain_len,
        size_t& out_plain_len
    );
    bool isDuplicateAndRemember(const char* message_id);
    void clearDeduplicationCache();
private:
    static constexpr size_t DEDUP_CAPACITY = 128;
    char seen_ids_[DEDUP_CAPACITY][SMSH_MAX_ID_LEN + 1] = {};
    size_t next_slot_ = 0;
};

// Bounded FIFO Message Queue for Embedded RAM
class EmbeddedMessageQueue {
public:
    bool enqueue(const MeshFrame& frame);
    bool dequeue(MeshFrame& out_frame);
    void clear();
    size_t size() const { return count_; }
private:
    static constexpr size_t CAPACITY = 16;
    MeshFrame ring_[CAPACITY] = {};
    size_t head_ = 0;
    size_t tail_ = 0;
    size_t count_ = 0;
};

// Power & Autonomous Relay Health Manager API
class PowerManager {
public:
    void begin();
    void enterLightDutyCycle(RadioDriver& radio, uint32_t sleep_ms);
    uint16_t readBatteryMillivolts() const;
    uint8_t estimateBatteryPercent(uint16_t batt_mv) const;
    int8_t readChipTemperatureC() const;
    bool isLowBattery(uint16_t batt_mv) const;
};

#endif // STEALTH_MESH_H
