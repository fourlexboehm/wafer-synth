// Verilator wrapper around composed_control (same .sv as tapeout).
// CLOCK_HZ is an elaboration parameter (2MHz realtime, 10MHz offline
// conformance). ADSR tick is always 10us by construction
// (TICK_CYCLES = CLOCK_HZ/100000); tuning divides by clock_hz so Hz is exact.
// Register map: page 0 main (cutoff 8-13, gate 16, vol 17, live timbre
// 68/69 per voice, staged pitch/meas 70/71, measurement 176-181, protocol
// 240, controller 241, generation 242, caps 243), page 1 filter amounts,
// page 2 shared envelope sets + voice-set mask. See src/voice_registers.sv.
#pragma once
#include <stdint.h>
#include <stddef.h>
#include <stdbool.h>
#include "synth_firmware.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef struct ZwDut ZwDut;

// clock_hz: 2000000 (realtime) or 10000000 (offline). Must match the -G used
// at verilate time; stored for tuning math.
ZwDut* zw_create(uint32_t clock_hz);
void zw_destroy(ZwDut* d);
void zw_reset(ZwDut* d);
uint32_t zw_clock_hz(const ZwDut* d);
uint64_t zw_cycles(const ZwDut* d);
// Called once after each RTL clock, including clocks spent in SPI and delays.
// Callback may sample outputs/set feedback, but must not advance clocks/reenter SPI.
void zw_set_clock_callback(ZwDut* d, void (*callback)(void*), void* context);
// Native adapter: same MCU application linked into both twin and Teensy builds.
synth_firmware* zw_mcu_create(ZwDut* d);

// Advance n model clocks.
void zw_step(ZwDut* d, uint32_t n);

// One variable-length SPI transaction: 4-byte header + 4 bytes per word,
// all under one CS assertion (burst; SYNTH_WRITE_COMMIT commits on CS rise).
// tx_len = 4 + 4*words, rx_len same. Returns false on internal error.
bool zw_transfer(ZwDut* d, const uint8_t* tx, uint8_t* rx, size_t len);

// Digital outputs (sampled without advancing time).
uint8_t zw_gate(const ZwDut* d);
uint16_t zw_vol(const ZwDut* d);
uint16_t zw_cutoff(const ZwDut* d, int voice);      // modulated vcf_cv (base + amount*filter_env/4096)
uint16_t zw_envelope(const ZwDut* d, int voice);    // amp ADSR level 12b (port)
// zw_filter_env probes the Verilated hierarchy (level[voice+6]); same state
// as tape, no RTL change. Hierarchy names pinned to Verilator 5.052.
uint16_t zw_filter_env(ZwDut* d, int voice);
uint16_t zw_resonance(const ZwDut* d, int voice);
uint8_t zw_waveform(const ZwDut* d, int voice);
uint8_t zw_filter_mode(const ZwDut* d, int voice); // 0=LP 1=BP 2=HP 3=LP
uint8_t zw_octave(const ZwDut* d, int voice);
uint16_t zw_fine(const ZwDut* d, int voice);
uint32_t zw_measurement(ZwDut* d, int voice); // raw 176+v status word (via SPI)
uint32_t zw_generation(ZwDut* d);             // commit counter at 242 (via SPI)

// Analog feedback into the model: VCO comparator square per voice.
void zw_set_osc_feedback(ZwDut* d, uint8_t bits);

#ifdef __cplusplus
}
#endif
