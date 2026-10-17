#pragma once

#include <stdint.h>

namespace Config {
// Original GLYPH C6 wiring. L/R selects the microphone's left slot.
constexpr int MIC_LR = 16;
constexpr int MIC_WS = 17;
constexpr int MIC_SD = 23;
constexpr int MIC_SCK = 22;
constexpr int STATUS_LED = 14;
constexpr int RECORD_BUTTON = 9;  // Onboard BOOT, active low.
// Assumes a conventional active-high LED; set false for an active-low board LED.
constexpr bool STATUS_LED_ACTIVE_HIGH = true;

constexpr uint16_t PORT = 8080;
constexpr char AUDIO_PATH[] = "/audio";

// Philips I2S, two 32-bit slots, 24-bit signed samples MSB aligned.
// Keep the microphone's working 48 kHz WS / 3.072 MHz SCK mode.
// Low-pass filter and decimate its left slot to 16 kHz before transmission.
constexpr uint32_t I2S_SAMPLE_RATE = 48000;
constexpr uint32_t SAMPLE_RATE = 16000; // Actual PCM rate advertised to the phone.
// Capture every 10 ms; group four reads per 40 ms / 1280-byte message.
// Packets are still sent immediately; this is capacity, NOT a fixed audio delay.
constexpr unsigned CAPTURE_FRAMES = I2S_SAMPLE_RATE / 100; // 10 ms, 3840-byte DMA block.
constexpr unsigned PCM_FRAMES_PER_READ = SAMPLE_RATE / 100; // 160 mono output samples.
constexpr unsigned FRAMES_PER_PACKET = SAMPLE_RATE / 25; // 1280-byte PCM payload, 40 ms.
// Preserve C6's tolerance for the previously observed 4104 ms network stalls.
constexpr unsigned DMA_DESCRIPTORS = 12;     // 120 ms capture headroom.
constexpr unsigned QUEUE_PACKETS = 128;      // 5040 ms network headroom after control slots.
constexpr unsigned QUEUE_MEMORY_BUDGET = 170 * 1024;
constexpr unsigned MIN_NETWORK_HEADROOM_MS = 5000;
constexpr unsigned CAPTURE_TASK_PRIORITY = 5; // Above loop, below Wi-Fi/lwIP tasks.
constexpr unsigned SEND_BATCH_PACKETS = 8;   // Catch up recovered links, then service controls.
constexpr uint32_t DEBOUNCE_MS = 25;
constexpr uint32_t MIC_SETTLE_MS = 100;
constexpr int PCM_GAIN = 2;  // +6.02 dB digital gain; saturation prevents overflow.
static_assert(PCM_GAIN >= 1 && PCM_GAIN <= 16, "Gain must be between 1 and 16");
static_assert(CAPTURE_FRAMES * 8 < 4092, "I2S DMA block is too large");
static_assert(I2S_SAMPLE_RATE == 48000 && SAMPLE_RATE == 16000,
              "The fixed anti-alias filter is designed for 48 kHz to 16 kHz");
static_assert(CAPTURE_FRAMES == PCM_FRAMES_PER_READ * 3, "Expected 3:1 decimation");
static_assert(FRAMES_PER_PACKET % PCM_FRAMES_PER_READ == 0, "Packets must contain whole output blocks");
static_assert(FRAMES_PER_PACKET * 2 <= 16384, "Packet exceeds phone protocol limit");
static_assert(FRAMES_PER_PACKET * 2 + 4 <= 1460, "Keep frames below typical TCP MSS");
static_assert(QUEUE_PACKETS > 2, "Reserve space for start and end controls");
static_assert((QUEUE_PACKETS - 2) * FRAMES_PER_PACKET * 1000 / SAMPLE_RATE >= MIN_NETWORK_HEADROOM_MS,
              "Reserve C6 network headroom plus control slots");
}  // namespace Config
