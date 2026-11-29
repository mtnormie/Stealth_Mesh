#include "stealth_mesh.h"
#include <Arduino.h>

void PowerManager::begin() {
    pinMode(StealthPins::LED_PIN, OUTPUT);
    digitalWrite(StealthPins::LED_PIN, HIGH); // LED off (active LOW on SuperMini)
    pinMode(StealthPins::VBAT_ADC, INPUT);
}

void PowerManager::enterLightDutyCycle(RadioDriver& radio, uint32_t sleep_ms) {
    radio.sleep();
    delay(sleep_ms);
    radio.startReceive();
}

uint16_t PowerManager::readBatteryMillivolts() const {
    // 100k / 100k 1:2 resistive divider on GPIO0 (ADC1_CH0)
    uint32_t half_mv = analogReadMilliVolts(StealthPins::VBAT_ADC);
    uint32_t vbat_mv = half_mv * 2U;
    if (vbat_mv < 1600U) {
        return 0U; // Powered via USB-C without battery divider attached
    }
    if (vbat_mv > 4350U) {
        vbat_mv = 4350U;
    }
    return (uint16_t)vbat_mv;
}

uint8_t PowerManager::estimateBatteryPercent(uint16_t batt_mv) const {
    if (batt_mv == 0U) {
        return 100U; // External USB-C power
    }
    if (batt_mv >= 4180U) return 100U;
    if (batt_mv <= 3250U) return 0U;
    if (batt_mv >= 3700U) {
        // 3700..4180 mV -> 50..100%
        return (uint8_t)(50U + ((uint32_t)(batt_mv - 3700U) * 50U) / 480U);
    }
    if (batt_mv >= 3450U) {
        // 3450..3700 mV -> 15..50%
        return (uint8_t)(15U + ((uint32_t)(batt_mv - 3450U) * 35U) / 250U);
    }
    // 3250..3450 mV -> 0..15%
    return (uint8_t)(((uint32_t)(batt_mv - 3250U) * 15U) / 200U);
}

int8_t PowerManager::readChipTemperatureC() const {
    float t = temperatureRead();
    if (t < -45.0f) t = -45.0f;
    if (t > 110.0f) t = 110.0f;
    return (int8_t)t;
}

bool PowerManager::isLowBattery(uint16_t batt_mv) const {
    return (batt_mv >= 2000U && batt_mv <= 3450U);
}
