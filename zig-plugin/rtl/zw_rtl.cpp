// See zw_rtl.h. Pin timings mirror tb/spi_tb.sv conventions:
// CS setup/hold 8 clocks, 3 clocks per SCLK phase (SCLK = clk/6).
#include "zw_rtl.h"
#include "Vcomposed_control.h"
#include "Vcomposed_control___024root.h"
#include "verilated.h"
#include <cstdlib>
#include <cstring>
#include <cstdio>
#ifndef ZW_CLOCK_HZ
#error "Build wrapper with the same ZW_CLOCK_HZ as the Verilated model"
#endif

struct ZwDut {
    Vcomposed_control* m;
    uint32_t clock_hz;
    uint64_t cycles;
    void (*callback)(void*);
    void* context;
};

// Verilator time stub (no SystemC): model has no $time use.
double sc_time_stamp() { return 0; }

static void step_clk(ZwDut* d, uint32_t n) {
    auto* m=d->m;
    for (uint32_t i = 0; i < n; i++) {
        m->clk = 0; m->eval();
        m->clk = 1; m->eval();
        ++d->cycles;
        if(d->callback) d->callback(d->context);
    }
}

// 12-bit voice field packed at [v*12 +: 12] inside a VlWide vector.
static uint16_t wide12(const VlWide<3>& w, int v) {
    unsigned off = (unsigned)v * 12;
    unsigned wi = off / 32, sh = off % 32;
    uint32_t lo = w.at(wi) >> sh;
    if (sh > 20) lo |= (uint32_t)(w.at(wi + 1) << (32 - sh));
    return (uint16_t)(lo & 0xfff);
}

extern "C" {

ZwDut* zw_create(uint32_t clock_hz) {
    if(clock_hz!=ZW_CLOCK_HZ) return nullptr;
    ZwDut* d = (ZwDut*)calloc(1, sizeof(ZwDut));
    if(!d) return nullptr;
    d->m = new Vcomposed_control;
    d->clock_hz = clock_hz;
    d->m->clk = 0; d->m->rst = 1;
    d->m->spi_cs_n = 1; d->m->spi_sclk = 0; d->m->spi_mosi = 0;
    d->m->osc_feedback = 0;
    d->m->eval();
    zw_reset(d);
    return d;
}

void zw_destroy(ZwDut* d) { delete d->m; free(d); }

void zw_reset(ZwDut* d) {
    d->m->rst = 1;
    step_clk(d, 20);
    d->m->rst = 0;
    step_clk(d, 10);
}

uint32_t zw_clock_hz(const ZwDut* d) { return d->clock_hz; }
uint64_t zw_cycles(const ZwDut* d) { return d->cycles; }
void zw_set_clock_callback(ZwDut* d, void (*callback)(void*), void* context) {
    d->callback=callback;d->context=context;
}
void zw_step(ZwDut* d, uint32_t n) { step_clk(d, n); }

bool zw_transfer(ZwDut* d, const uint8_t* tx, uint8_t* rx, size_t len) {
    // SCLK-domain shift register, SCLK <= clk. Run SCLK at
    // clk/6 (3 clocks per phase); CS-high gap 8 clocks; drain 24 clocks after
    // CS rises so the toggle handshake + 2-clock commit delay resolve.
    if (len < 4 or (len % 4) != 0) return false;
    auto* m = d->m;
    memset(rx, 0, len);
    m->spi_cs_n = 0; m->spi_sclk = 0; m->spi_mosi = 0;
    step_clk(d, 8);
    for (size_t byte = 0; byte < len; byte++) {
        for (int bit = 7; bit >= 0; bit--) {
            m->spi_mosi = (tx[byte] >> bit) & 1;
            step_clk(d, 2);
            m->spi_sclk = 1; step_clk(d, 1);
            rx[byte] = (uint8_t)((rx[byte] << 1) | (m->spi_miso & 1));
            step_clk(d, 1);
            m->spi_sclk = 0; step_clk(d, 2);
        }
    }
    step_clk(d, 8);
    m->spi_cs_n = 1;
    step_clk(d, 24);
    return true;
}

uint8_t zw_gate(const ZwDut* d) { return d->m->gate; }
uint16_t zw_vol(const ZwDut* d) { return d->m->vol; }
uint16_t zw_cutoff(const ZwDut* d, int v) {
    switch (v) {
        case 0: return d->m->vcf_cv0; case 1: return d->m->vcf_cv1;
        case 2: return d->m->vcf_cv2; case 3: return d->m->vcf_cv3;
        case 4: return d->m->vcf_cv4; default: return d->m->vcf_cv5;
    }
}
uint16_t zw_envelope(const ZwDut* d, int v) { return wide12(d->m->envelope, v); }
uint16_t zw_filter_env(ZwDut* d, int v) {
    // Same engine, same tick, same state as the chip's filter path: slots 6-11
    // of voice_adsr's level bank, probed testbench-style (no RTL change, no
    // time advance; call after zw_step). Hierarchy names pinned to Verilator
    // 5.052 output; re-check after any Verilator upgrade.
    uint32_t lv = d->m->rootp->composed_control__DOT__envelopes__DOT__level[v + 6];
    return (uint16_t)((lv >> 12) & 0xfff);
}
uint16_t zw_resonance(const ZwDut* d, int v) { return wide12(d->m->resonance, v); }
uint8_t zw_waveform(const ZwDut* d, int v) { return (d->m->waveform >> (v * 2)) & 3; }
uint8_t zw_filter_mode(const ZwDut* d, int v) { return (d->m->filter_mode >> (v * 2)) & 3; }
uint8_t zw_octave(const ZwDut* d, int v) { return (d->m->pitch_octave >> (v * 3)) & 7; }
uint16_t zw_fine(const ZwDut* d, int v) { return wide12(d->m->pitch_fine, v); }
uint32_t zw_measurement(ZwDut* d, int v) {
    // measurement_status is internal to voice_tuning; like the MCU, read
    // the held snapshot via SPI (register 176+v). Advances model time by one
    // frame (~100 clocks) — same cost the hardware path pays.
    uint8_t tx[8] = {1, (uint8_t)(176 + v), 0, 0, 0, 0, 0, 0};
    uint8_t rx[8] = {0};
    if (!zw_transfer(d, tx, rx, 8)) return 0;
    return ((uint32_t)rx[4] << 24) | ((uint32_t)rx[5] << 16) |
           ((uint32_t)rx[6] << 8) | rx[7];
}
uint32_t zw_generation(ZwDut* d) {
    // Generation counter at page-0 index 242, via SPI like the MCU.
    uint8_t tx[8] = {1, 242, 0, 0, 0, 0, 0, 0};
    uint8_t rx[8] = {0};
    if (!zw_transfer(d, tx, rx, 8)) return 0;
    return ((uint32_t)rx[4] << 24) | ((uint32_t)rx[5] << 16) |
           ((uint32_t)rx[6] << 8) | rx[7];
}
void zw_set_osc_feedback(ZwDut* d, uint8_t bits) { d->m->osc_feedback = bits; }

static bool mcu_transfer(void* context,const uint8_t* tx,uint8_t* rx) {
    return zw_transfer(static_cast<ZwDut*>(context),tx,rx,8);
}
static uint32_t mcu_millis(void* context) {
    auto* d=static_cast<ZwDut*>(context);
    return static_cast<uint32_t>(d->cycles*1000/d->clock_hz);
}
static void mcu_delay(void* context,uint32_t us) {
    auto* d=static_cast<ZwDut*>(context);
    zw_step(d,static_cast<uint32_t>((uint64_t(us)*d->clock_hz+999999)/1000000));
}
static void mcu_log(void*,const char* message) { std::fprintf(stderr,"MCU: %s\n",message); }
synth_firmware* zw_mcu_create(ZwDut* d) {
    const synth_firmware_hal hal={d,mcu_transfer,mcu_millis,mcu_delay,mcu_log,d->clock_hz};
    return synth_firmware_create(&hal);
}

} // extern "C"
