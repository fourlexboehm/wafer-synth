// Functional check for the zw_rtl wrapper (shared envelope sets on page 2,
// live timbre, staged pitch/measurement, bursts).
#include "zw_rtl.h"
#include <cstdio>
#include <cstring>
#include <chrono>

static void put32(uint8_t* p, uint32_t w) {
    p[0] = w >> 24; p[1] = w >> 16; p[2] = w >> 8; p[3] = w;
}
static uint32_t get32(const uint8_t* p) {
    return ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) | ((uint32_t)p[2] << 8) | p[3];
}
// single-word frame
static uint32_t xfer1(ZwDut* d, uint8_t cmd, uint16_t addr, uint32_t w) {
    uint8_t tx[8] = {cmd, (uint8_t)addr, (uint8_t)(addr >> 8), 0, 0, 0, 0, 0};
    put32(tx + 4, w);
    uint8_t rx[8] = {0};
    if (!zw_transfer(d, tx, rx, 8)) { printf("XFER FAIL\n"); exit(1); }
    return get32(rx + 4);
}

int main() {
    ZwDut* d = zw_create(2000000);
    printf("clock_hz=%u\n", zw_clock_hz(d));

    // 0) protocol / capabilities / controller / generation
    uint32_t gen0 = zw_generation(d);
    printf("protocol=0x%08x caps=%u host=%u gen=%u (expect 0x57530500 63 1 %u)\n",
        xfer1(d, 1, 240, 0), xfer1(d, 1, 243, 0), xfer1(d, 1, 241, 0), gen0, gen0);

    // 1) shared envelope set A + voice sets (live, no commit)
    xfer1(d, 2, 0x200, 33547);   // amp attack
    xfer1(d, 2, 0x202, 3071);    // amp sustain
    xfer1(d, 2, 0x210, 0);       // every voice on set A
    xfer1(d, 2, 0x104, 0);       // filter amount v0 = 0
    printf("envset rdback=%u (expect 33547)\n", xfer1(d, 1, 0x200, 0));

    // 2) per-voice cutoff/timbre/resonance + gate/vol + commit
    xfer1(d, 2, 8, 2048);          // cutoff v0 (staged)
    xfer1(d, 2, 16, 0x01);         // gate v0 (staged)
    xfer1(d, 2, 17, 2048);         // vol (staged)
    xfer1(d, 2, 68, 1 | (2 << 2)); // timbre v0: saw + highpass (live)
    xfer1(d, 2, 69, 1200);         // resonance v0 (live)
    uint32_t gen1 = gen0;
    xfer1(d, 3, 0, 0);             // commit
    gen1 = zw_generation(d);
    printf("gate=%u vol=%u cutoff0=%u wave0=%u mode0=%u gen=%u (expect 1 2048 2048 1 2 gen0+1)\n",
        zw_gate(d), zw_vol(d), zw_cutoff(d, 0), zw_waveform(d, 0), zw_filter_mode(d, 0), gen1);
    printf("readback cutoff=%u (expect 2048)\n", xfer1(d, 1, 40, 0));

    // 3) burst write-commit: cutoff v1 + gate, one CS assertion
    {
        uint8_t tx[4 + 8], rx[4 + 8];
        tx[0] = 4; tx[1] = 9; tx[2] = 0; tx[3] = 0; // WRITE_COMMIT @ reg 9 (cutoff v1)
        put32(tx + 4, 1024);
        // NOTE: consecutive addresses 9,10 -> 10 unmapped, harmless
        put32(tx + 8, 0);
        memset(rx, 0, sizeof rx);
        if (!zw_transfer(d, tx, rx, 12)) { printf("BURST FAIL\n"); return 1; }
        printf("after burst-commit cutoff1=%u gate=%u (expect 1024 1)\n", zw_cutoff(d, 1), zw_gate(d));
    }

    // 4) raw pitch + measurement request path
    xfer1(d, 2, 70, 0x8000 | (3 << 12) | 2793);
    xfer1(d, 2, 71, 0x03);
    xfer1(d, 3, 0, 0);
    printf("oct0=%u fine0=%u (expect 3 2793)\n", zw_octave(d, 0), zw_fine(d, 0));
    // feed fake 440Hz feedback for a while at 2MHz clocks: period ~4545 clocks
    for (int i = 0; i < 200000; i++) {
        zw_set_osc_feedback(d, ((i / 2272) % 2));
        zw_step(d, 1);
    }
    printf("meas0=0x%08x\n", zw_measurement(d, 0));

    // 4b) EG through shared set A with instant rates: both engines track.
    xfer1(d, 2, 0x200, 0);       // amp attack rate 0 = immediate
    xfer1(d, 2, 0x203, 0);       // amp release rate 0 = immediate
    xfer1(d, 2, 0x204, 0);       // filter attack immediate
    xfer1(d, 2, 0x207, 0);       // filter release immediate
    xfer1(d, 2, 16, 0x00);       // gate off ...
    xfer1(d, 3, 0, 0);
    zw_step(d, 100);             // ... release to 0 ...
    xfer1(d, 2, 16, 0x01);       // ... gate on: retrigger attack ...
    xfer1(d, 3, 0, 0);
    zw_step(d, 100);
    uint16_t ae = zw_envelope(d, 0), fe = zw_filter_env(d, 0);
    printf("attacked amp=%u filt=%u (expect >=4090: full then default decay)\n", ae, fe);
    xfer1(d, 2, 16, 0x00);       // gate off (staged)
    xfer1(d, 3, 0, 0);           // commit
    zw_step(d, 100);
    uint16_t ae2 = zw_envelope(d, 0), fe2 = zw_filter_env(d, 0);
    printf("released amp=%u filt=%u (expect 0 0)\n", ae2, fe2);

    // 5) perf: raw clocks
    const uint64_t N = 2000000;
    auto t0 = std::chrono::steady_clock::now();
    zw_step(d, N);
    auto t1 = std::chrono::steady_clock::now();
    double s = std::chrono::duration<double>(t1 - t0).count();
    printf("clocks=%llu in %.3fs -> %.2f M/s (need 2.0 for 2MHz realtime)\n",
        (unsigned long long)N, s, N / s / 1e6);

    bool ok = zw_gate(d) == 0 && zw_cutoff(d, 0) == 2048 &&
              zw_waveform(d, 0) == 1 && zw_filter_mode(d, 0) == 2 &&
              zw_octave(d, 0) == 3 && zw_fine(d, 0) == 2793 &&
              ae >= 4090 && fe >= 4090 && ae2 == 0 && fe2 == 0 &&
              xfer1(d, 1, 240, 0) == 0x57530500 &&
              (xfer1(d, 1, 243, 0) & 0x3f) == 0x3f &&
              zw_generation(d) == gen0 + 6; // explicit + burst + pitch + 2 retrigger + gate-off commits
    printf(ok ? "WRAPPER PASS\n" : "WRAPPER FAIL\n");
    zw_destroy(d);
    return ok ? 0 : 1;
}
