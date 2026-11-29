#include "stealth_mesh.h"
#include <Arduino.h>
#include <SPI.h>

// Semtech SX1276 LoRa Register Map
namespace SX1276Reg {
    constexpr uint8_t FIFO                 = 0x00;
    constexpr uint8_t OP_MODE              = 0x01;
    constexpr uint8_t FRF_MSB              = 0x06;
    constexpr uint8_t FRF_MID              = 0x07;
    constexpr uint8_t FRF_LSB              = 0x08;
    constexpr uint8_t PA_CONFIG            = 0x09;
    constexpr uint8_t OCP                  = 0x0B;
    constexpr uint8_t LNA                  = 0x0C;
    constexpr uint8_t FIFO_ADDR_PTR        = 0x0D;
    constexpr uint8_t FIFO_TX_BASE_ADDR    = 0x0E;
    constexpr uint8_t FIFO_RX_BASE_ADDR    = 0x0F;
    constexpr uint8_t FIFO_RX_CURRENT_ADDR = 0x10;
    constexpr uint8_t IRQ_FLAGS_MASK       = 0x11;
    constexpr uint8_t IRQ_FLAGS            = 0x12;
    constexpr uint8_t RX_NB_BYTES          = 0x13;
    constexpr uint8_t MODEM_STAT           = 0x18;
    constexpr uint8_t PKT_SNR_VALUE        = 0x19;
    constexpr uint8_t PKT_RSSI_VALUE       = 0x1A;
    constexpr uint8_t FEI_MSB              = 0x28;
    constexpr uint8_t FEI_MID              = 0x29;
    constexpr uint8_t FEI_LSB              = 0x2A;
    constexpr uint8_t MODEM_CONFIG_1       = 0x1D;
    constexpr uint8_t MODEM_CONFIG_2       = 0x1E;
    constexpr uint8_t PREAMBLE_MSB         = 0x20;
    constexpr uint8_t PREAMBLE_LSB         = 0x21;
    constexpr uint8_t PAYLOAD_LENGTH       = 0x22;
    constexpr uint8_t HOP_PERIOD           = 0x24;
    constexpr uint8_t MODEM_CONFIG_3       = 0x26;
    constexpr uint8_t SYNC_WORD            = 0x39;
    constexpr uint8_t DIO_MAPPING_1        = 0x40;
    constexpr uint8_t VERSION              = 0x42;
    constexpr uint8_t PA_DAC               = 0x4D;
    constexpr uint8_t HOP_CHANNEL          = 0x1C;

    // LoRa OpModes
    constexpr uint8_t MODE_LORA_SLEEP      = 0x80;
    constexpr uint8_t MODE_LORA_STDBY      = 0x81;
    constexpr uint8_t MODE_LORA_TX         = 0x83;
    constexpr uint8_t MODE_LORA_RX_CONT    = 0x85;

    // IRQ Flags
    constexpr uint8_t IRQ_RX_DONE          = 0x40;
    constexpr uint8_t IRQ_PAYLOAD_CRC_ERR  = 0x20;
    constexpr uint8_t IRQ_VALID_HEADER     = 0x10;
    constexpr uint8_t IRQ_TX_DONE          = 0x08;
    constexpr uint8_t IRQ_FHSS_CHANGE      = 0x02;
}

// 16 Wideband Anti-EW FHSS channels spanning 856.3 - 885.7 MHz (~30 MHz span)
// Non-standard channel centers interleaved across low/mid/high sub-bands so each hop jumps 10-25 MHz
static constexpr uint32_t FHSS_CHANNELS_HZ[16] = {
    868100000UL, 856300000UL, 879700000UL, 862900000UL,
    874300000UL, 858700000UL, 883900000UL, 865300000UL,
    877100000UL, 860900000UL, 885700000UL, 870700000UL,
    857500000UL, 881300000UL, 866900000UL, 872500000UL
};

static volatile bool g_dio2_irq_pending = false;

static void IRAM_ATTR onDio2FhssRise() {
    g_dio2_irq_pending = true;
}

static uint8_t writeReg(uint8_t reg, uint8_t val) {
    digitalWrite(StealthPins::LORA_NSS, LOW);
    SPI.beginTransaction(SPISettings(4000000, MSBFIRST, SPI_MODE0));
    SPI.transfer(reg | 0x80);
    uint8_t prev = SPI.transfer(val);
    SPI.endTransaction();
    digitalWrite(StealthPins::LORA_NSS, HIGH);
    return prev;
}

static uint8_t readReg(uint8_t reg) {
    digitalWrite(StealthPins::LORA_NSS, LOW);
    SPI.beginTransaction(SPISettings(4000000, MSBFIRST, SPI_MODE0));
    SPI.transfer(reg & 0x7F);
    uint8_t val = SPI.transfer(0x00);
    SPI.endTransaction();
    digitalWrite(StealthPins::LORA_NSS, HIGH);
    return val;
}

uint8_t RadioDriver::readChipVersion() {
    return readReg(SX1276Reg::VERSION);
}

uint8_t RadioDriver::readHopPeriod() {
    return readReg(SX1276Reg::HOP_PERIOD);
}

uint8_t RadioDriver::readOpMode() {
    return readReg(SX1276Reg::OP_MODE);
}

uint8_t RadioDriver::readIrqFlags() {
    return readReg(SX1276Reg::IRQ_FLAGS);
}

void RadioDriver::setFrequencyHz(uint32_t freq_hz) {
    current_freq_hz_ = freq_hz;
    uint64_t frf = ((uint64_t)freq_hz << 19) / 32000000ULL;
    writeReg(SX1276Reg::FRF_MSB, (uint8_t)(frf >> 16));
    writeReg(SX1276Reg::FRF_MID, (uint8_t)(frf >> 8));
    writeReg(SX1276Reg::FRF_LSB, (uint8_t)(frf >> 0));
}

static uint32_t nextHopPrf(uint32_t& state) {
    // Nonlinear SplitMix32 / MurmurHash3 avalanche PRF for key-derived 64-step FHSS schedule
    state += 0x9E3779B9UL;
    uint32_t z = state;
    z = (z ^ (z >> 16)) * 0x85EBCA6BUL;
    z = (z ^ (z >> 13)) * 0xC2B2AE35UL;
    return z ^ (z >> 16);
}

static uint8_t deriveSafeSyncWord(uint32_t token) {
    if (token == 0) return 0x2B;
    uint32_t st = token ^ 0x6C8E9CF5UL;
    uint32_t r = nextHopPrf(st);
    // SX1276 datasheet: neither nibble may be 0x0; also avoid public/private LoRaWAN 0x34 & 0x12 and static 0x2B
    uint8_t hi = (uint8_t)(1U + ((r >> 8) % 14U));
    uint8_t lo = (uint8_t)(1U + (r % 14U));
    uint8_t sw = (uint8_t)((hi << 4) | lo);
    if (sw == 0x12U || sw == 0x34U || sw == 0x2BU) {
        sw ^= 0x63U;
        if ((sw & 0xF0U) == 0) sw |= 0x40U;
        if ((sw & 0x0FU) == 0) sw |= 0x05U;
    }
    return sw;
}

void RadioDriver::setChannelByIndex(uint8_t channel_index) {
    setFrequencyHz(FHSS_CHANNELS_HZ[channel_index & 0x0FU]);
}

void RadioDriver::setFhssSeed(uint8_t seed) {
    fhss_seed_ = seed & 0x0FU;
    base_fhss_token_ = 0;
    active_tod_slot_ = 0;
    sync_word_ = 0x2B;
    use_token_schedule_ = false;
}

void RadioDriver::rebuildScheduleFromEffectiveToken(uint32_t effective_token) {
    uint32_t st = effective_token ^ 0xA55A3C69UL;
    hop_schedule_[0] = (uint8_t)(nextHopPrf(st) & 0x0FU);
    fhss_seed_ = hop_schedule_[0];
    for (size_t i = 1; i < 64; ++i) {
        // Guarantee every consecutive hop moves to a distinct wideband channel (step 1..15 mod 16)
        uint8_t delta = (uint8_t)(1U + (nextHopPrf(st) % 15U));
        hop_schedule_[i] = (uint8_t)((hop_schedule_[i - 1] + delta) & 0x0FU);
    }
    use_token_schedule_ = true;
}

void RadioDriver::setFhssToken(uint32_t token) {
    base_fhss_token_ = token;
    active_tod_slot_ = 0;
    sync_word_ = deriveSafeSyncWord(token);
    rebuildScheduleFromEffectiveToken(token);
}

void RadioDriver::applyTodSlot(uint32_t epoch_slot) {
    if (base_fhss_token_ == 0) return;
    active_tod_slot_ = epoch_slot;
    uint32_t slot_state = epoch_slot ^ 0x517CC1B7UL;
    uint32_t mixed = base_fhss_token_ ^ nextHopPrf(slot_state);
    if (mixed == 0) mixed = 1UL;
    sync_word_ = deriveSafeSyncWord(mixed);
    rebuildScheduleFromEffectiveToken(mixed);
}

void RadioDriver::clearFhssKey() {
    volatile uint8_t* p = reinterpret_cast<volatile uint8_t*>(hop_schedule_);
    for (size_t i = 0; i < sizeof(hop_schedule_); ++i) {
        p[i] = 0;
    }
    base_fhss_token_ = 0;
    active_tod_slot_ = 0;
    fhss_seed_ = 0;
    sync_word_ = 0x2B;
    use_token_schedule_ = false;
}

void RadioDriver::setRfProfile(uint8_t profile) {
    rf_profile_ = (profile == 1) ? 1 : 0;
    standby();
    if (rf_profile_ == 1) {
        // STEALTH_FAST (~55 ms total burst): BW=250kHz, CR=4/5, Explicit (0x82), SF7 + CRC (0x74), HopPeriod=16 (8.19ms/hop)
        writeReg(SX1276Reg::MODEM_CONFIG_1, 0x82);
        writeReg(SX1276Reg::MODEM_CONFIG_2, 0x74);
        writeReg(SX1276Reg::MODEM_CONFIG_3, 0x04);
        writeReg(SX1276Reg::PREAMBLE_MSB, 0x00);
        writeReg(SX1276Reg::PREAMBLE_LSB, 0x0C);
        writeReg(SX1276Reg::HOP_PERIOD, fhss_enabled_ ? 16 : 0x00);
    } else {
        // REB_LONGRANGE (max anti-jam link budget with wideband FHSS XTAL tolerance): BW=250kHz, CR=4/5, Explicit (0x82), SF9 + CRC (0x94), HopPeriod=12
        writeReg(SX1276Reg::MODEM_CONFIG_1, 0x82);
        writeReg(SX1276Reg::MODEM_CONFIG_2, 0x94);
        writeReg(SX1276Reg::MODEM_CONFIG_3, 0x04);
        writeReg(SX1276Reg::PREAMBLE_MSB, 0x00);
        writeReg(SX1276Reg::PREAMBLE_LSB, 0x0C);
        writeReg(SX1276Reg::HOP_PERIOD, fhss_enabled_ ? 12 : 0x00);
    }
}

void RadioDriver::setTxPowerDbm(int8_t power_dbm) {
    if (power_dbm < 2) {
        power_dbm = 2;
    } else if (power_dbm > 17) {
        power_dbm = 17;
    }
    tx_power_dbm_ = power_dbm;
    // RFM95W uses PA_BOOST pin: Pout = 2 + OutputPower [2..17 dBm] with PA_DAC = 0x84
    writeReg(SX1276Reg::PA_DAC, 0x84);
    writeReg(SX1276Reg::PA_CONFIG, (uint8_t)(0x80U | (uint8_t)(tx_power_dbm_ - 2)));
}

bool RadioDriver::begin(bool enable_fhss, uint8_t hop_period_symbols) {
    fhss_enabled_ = enable_fhss;
    pinMode(StealthPins::LORA_NSS, OUTPUT);
    digitalWrite(StealthPins::LORA_NSS, HIGH);
    pinMode(StealthPins::LORA_RST, OUTPUT);
    pinMode(StealthPins::LORA_DIO0, INPUT);
    pinMode(StealthPins::LORA_DIO2, INPUT);
    attachInterrupt(digitalPinToInterrupt(StealthPins::LORA_DIO2), onDio2FhssRise, RISING);

    SPI.begin(StealthPins::SPI_SCK, StealthPins::SPI_MISO, StealthPins::SPI_MOSI, StealthPins::LORA_NSS);

    // Hardware reset pulse on RFM95W Pin 6 (RESET -> GPIO3)
    digitalWrite(StealthPins::LORA_RST, LOW);
    delay(10);
    digitalWrite(StealthPins::LORA_RST, HIGH);
    delay(10);

    uint8_t version = readChipVersion();
    if (version != 0x12) {
        return false; // SX1276 must return 0x12
    }

    // SX1276 datasheet 4.1.3: LongRangeMode bit (7) may ONLY be set when already in Sleep mode (0x00)
    writeReg(SX1276Reg::OP_MODE, 0x00);
    delay(5);
    sleep(); // MODE_LORA_SLEEP (0x80)
    delay(5);
    setChannelByIndex(0);

    // Raise over-current protection to 140 mA (0x31) so +17 dBm PA_BOOST never trips the 100 mA default
    writeReg(SX1276Reg::OCP, 0x31);
    writeReg(SX1276Reg::FIFO_TX_BASE_ADDR, 0x00);
    writeReg(SX1276Reg::FIFO_RX_BASE_ADDR, 0x00);
    writeReg(SX1276Reg::LNA, readReg(SX1276Reg::LNA) | 0x03); // LNA boost
    setRfProfile(rf_profile_);
    if (rf_profile_ == 0 && hop_period_symbols != 12) {
        writeReg(SX1276Reg::HOP_PERIOD, enable_fhss ? hop_period_symbols : 0x00);
    }
    writeReg(SX1276Reg::SYNC_WORD, sync_word_);

    // Configurable PA_BOOST output (2..17 dBm; defaults to +17 dBm)
    setTxPowerDbm(tx_power_dbm_);
    writeReg(SX1276Reg::DIO_MAPPING_1, 0x00); // DIO0=RxDone/TxDone, DIO2=FhssChangeChannel

    standby();
    return true;
}

void RadioDriver::handleFhssInterrupt() {
    bool dio2_hit = g_dio2_irq_pending || (digitalRead(StealthPins::LORA_DIO2) == HIGH);
    uint8_t irq = readReg(SX1276Reg::IRQ_FLAGS);
    if (!(irq & SX1276Reg::IRQ_FHSS_CHANGE)) {
        g_dio2_irq_pending = false;
        return;
    }

    // Time-critical FHSS hop path FIRST: retune synthesizer and clear IRQ before any string formatting
    uint8_t hop_ch = readReg(SX1276Reg::HOP_CHANNEL) & 0x3F;
    uint8_t idx = use_token_schedule_
        ? (uint8_t)(hop_schedule_[hop_ch] & 0x0FU)
        : (uint8_t)((hop_ch * 7U + fhss_seed_) & 0x0FU);
    setChannelByIndex(idx);
    writeReg(SX1276Reg::IRQ_FLAGS, SX1276Reg::IRQ_FHSS_CHANGE);
    g_dio2_irq_pending = false;

    if (dio2_hit) {
        dio2_pin_verified_ = true;
    }
    if (!in_tx_ && cur_packet_hops_ == 0) {
        uint8_t start_idx = startChannelIndex();
        uint32_t start_mhz_x10 = FHSS_CHANNELS_HZ[start_idx] / 100000UL;
        snprintf(
            last_hop_trace_,
            sizeof(last_hop_trace_),
            "%lu.%lu",
            (unsigned long)(start_mhz_x10 / 10),
            (unsigned long)(start_mhz_x10 % 10)
        );
    }
    ++total_fhss_hops_;
    ++cur_packet_hops_;
    if (!in_tx_) {
        last_rx_hop_ms_ = millis();
    }

    char step[16];
    uint32_t mhz_x10 = FHSS_CHANNELS_HZ[idx] / 100000UL;
    snprintf(step, sizeof(step), "->%lu.%lu", (unsigned long)(mhz_x10 / 10), (unsigned long)(mhz_x10 % 10));
    if (strlen(last_hop_trace_) + strlen(step) + 1 < sizeof(last_hop_trace_)) {
        strcat(last_hop_trace_, step);
    }
}

void RadioDriver::startReceive() {
    standby();
    in_tx_ = false;
    cur_packet_hops_ = 0;
    last_rx_hop_ms_ = 0;
    g_dio2_irq_pending = false;
    writeReg(SX1276Reg::SYNC_WORD, sync_word_);
    setChannelByIndex(startChannelIndex());
    writeReg(SX1276Reg::IRQ_FLAGS, 0xFF);
    writeReg(SX1276Reg::FIFO_ADDR_PTR, 0x00);
    writeReg(SX1276Reg::OP_MODE, SX1276Reg::MODE_LORA_RX_CONT);
}

bool RadioDriver::isBusyReceiving() {
    handleFhssInterrupt();
    if (cur_packet_hops_ > 0) {
        return true;
    }
    uint8_t stat = readReg(SX1276Reg::MODEM_STAT);
    return (stat & 0x0AU) != 0; // Signal synchronized (0x02) or Header valid (0x08)
}

bool RadioDriver::transmitFrame(const uint8_t* data, size_t len, bool allow_tx) {
    if (!allow_tx || data == nullptr || len == 0 || len > SMSH_MAX_FRAME_SIZE) {
        return false;
    }
    standby();
    in_tx_ = true;
    g_dio2_irq_pending = false;
    writeReg(SX1276Reg::SYNC_WORD, sync_word_);
    uint8_t start_idx = startChannelIndex();
    setChannelByIndex(start_idx);
    cur_packet_hops_ = 0;
    uint32_t start_mhz_x10 = FHSS_CHANNELS_HZ[start_idx] / 100000UL;
    snprintf(last_hop_trace_, sizeof(last_hop_trace_), "%lu.%lu", (unsigned long)(start_mhz_x10 / 10), (unsigned long)(start_mhz_x10 % 10));
    writeReg(SX1276Reg::IRQ_FLAGS, 0xFF);
    writeReg(SX1276Reg::FIFO_ADDR_PTR, 0x00);

    digitalWrite(StealthPins::LORA_NSS, LOW);
    SPI.beginTransaction(SPISettings(4000000, MSBFIRST, SPI_MODE0));
    SPI.transfer(SX1276Reg::FIFO | 0x80);
    for (size_t i = 0; i < len; ++i) {
        SPI.transfer(data[i]);
    }
    SPI.endTransaction();
    digitalWrite(StealthPins::LORA_NSS, HIGH);

    writeReg(SX1276Reg::PAYLOAD_LENGTH, (uint8_t)len);
    writeReg(SX1276Reg::OP_MODE, SX1276Reg::MODE_LORA_TX);

    uint32_t start_ms = millis();
    while ((millis() - start_ms) < 2500) {
        handleFhssInterrupt();
        uint8_t irq = readReg(SX1276Reg::IRQ_FLAGS);
        if (irq & SX1276Reg::IRQ_TX_DONE) {
            last_packet_hops_ = cur_packet_hops_;
            writeReg(SX1276Reg::IRQ_FLAGS, 0xFF);
            startReceive();
            return true;
        }
        delayMicroseconds(10);
    }
    startReceive();
    return false;
}

bool RadioDriver::pollReceivedFrame(
    uint8_t* out_buf,
    size_t max_len,
    size_t& out_len,
    int16_t& rssi_dbm,
    float& snr_db
) {
    handleFhssInterrupt();
    uint8_t irq = readReg(SX1276Reg::IRQ_FLAGS);
    if (irq & SX1276Reg::IRQ_VALID_HEADER) {
        // Diagnostics: count every LoRa header the modem locked onto (even if the payload later fails)
        ++valid_header_count_;
        writeReg(SX1276Reg::IRQ_FLAGS, SX1276Reg::IRQ_VALID_HEADER);
    }
    if (!(irq & SX1276Reg::IRQ_RX_DONE)) {
        // Self-heal back to base FHSS channel if an aborted mid-air packet hopped without completing RX_DONE
        if (cur_packet_hops_ > 0 && last_rx_hop_ms_ != 0 && (millis() - last_rx_hop_ms_) > 200UL) {
            ++aborted_rx_count_;
            recordRxError(2);
            startReceive();
        }
        return false;
    }
    bool crc_err = (irq & SX1276Reg::IRQ_PAYLOAD_CRC_ERR) != 0;
    uint8_t rx_len = readReg(SX1276Reg::RX_NB_BYTES);
    uint8_t rx_addr = readReg(SX1276Reg::FIFO_RX_CURRENT_ADDR);
    writeReg(SX1276Reg::FIFO_ADDR_PTR, rx_addr);
    last_fei_hz_ = readFrequencyErrorHz();

    if (crc_err || rx_len == 0 || rx_len > max_len) {
        if (crc_err) {
            ++crc_err_count_;
        }
        recordRxError(crc_err ? 1 : 3);
        startReceive();
        return false;
    }

    digitalWrite(StealthPins::LORA_NSS, LOW);
    SPI.beginTransaction(SPISettings(4000000, MSBFIRST, SPI_MODE0));
    SPI.transfer(SX1276Reg::FIFO & 0x7F);
    for (uint8_t i = 0; i < rx_len; ++i) {
        out_buf[i] = SPI.transfer(0x00);
    }
    SPI.endTransaction();
    digitalWrite(StealthPins::LORA_NSS, HIGH);

    int8_t raw_snr = (int8_t)readReg(SX1276Reg::PKT_SNR_VALUE);
    snr_db = raw_snr * 0.25f;
    rssi_dbm = -157 + (int16_t)readReg(SX1276Reg::PKT_RSSI_VALUE);
    out_len = rx_len;
    last_packet_hops_ = cur_packet_hops_;

    // Immediately return synthesizer to base FHSS channel so subsequent packets are received
    startReceive();
    return true;
}

void RadioDriver::setFhssEnabled(bool enabled) {
    fhss_enabled_ = enabled;
    setRfProfile(rf_profile_); // rewrites HOP_PERIOD (0 disables hardware FHSS)
}

int32_t RadioDriver::readFrequencyErrorHz() {
    // SX1276 datasheet 4.1.5: FreqError is a 20-bit two's-complement value in RegFeiMsb[3:0]/Mid/Lsb.
    // Ferr[Hz] = FreqError * 2^24 / Fxtal * (BW[kHz] / 500)
    uint32_t raw = ((uint32_t)(readReg(SX1276Reg::FEI_MSB) & 0x0FU) << 16) |
                   ((uint32_t)readReg(SX1276Reg::FEI_MID) << 8) |
                   (uint32_t)readReg(SX1276Reg::FEI_LSB);
    int32_t signed_raw = (raw & 0x80000UL) ? (int32_t)(raw | 0xFFF00000UL) : (int32_t)raw;
    float bw_khz = 250.0f;
    return (int32_t)((float)signed_raw * (16777216.0f / 32000000.0f) * (bw_khz / 500.0f));
}

void RadioDriver::recordRxError(uint8_t reason) {
    rx_err_pending_ = true;
    rx_err_reason_ = reason;
    rx_err_snr_ = ((int8_t)readReg(SX1276Reg::PKT_SNR_VALUE)) * 0.25f;
    rx_err_rssi_ = (int16_t)(-157 + (int16_t)readReg(SX1276Reg::PKT_RSSI_VALUE));
    rx_err_fei_hz_ = last_fei_hz_;
    rx_err_hops_ = cur_packet_hops_;
}

bool RadioDriver::takeRxError(uint8_t& reason, int16_t& rssi_dbm, float& snr_db, int32_t& fei_hz, uint8_t& hops) {
    if (!rx_err_pending_) {
        return false;
    }
    rx_err_pending_ = false;
    reason = rx_err_reason_;
    rssi_dbm = rx_err_rssi_;
    snr_db = rx_err_snr_;
    fei_hz = rx_err_fei_hz_;
    hops = rx_err_hops_;
    return true;
}

void RadioDriver::sleep() {
    writeReg(SX1276Reg::OP_MODE, SX1276Reg::MODE_LORA_SLEEP);
}

void RadioDriver::standby() {
    writeReg(SX1276Reg::OP_MODE, SX1276Reg::MODE_LORA_STDBY);
}
