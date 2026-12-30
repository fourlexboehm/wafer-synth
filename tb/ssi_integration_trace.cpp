// Native fixture: production parser, control engine and refresh sequencing.
// Calibrated oscillator frequencies and two-microsecond SPI are fixture inputs.
#include "../mcu/ssi_rp2354/engine.h"
#include "../mcu/ssi_rp2354/refresh_protocol.h"
#include <cassert>
#include <cstdio>
struct Trace {
  uint64_t clock = 0;
  unsigned address = 0;
  bool enabled[3] = {};
  uint64_t now() { return clock; }
  void wait_until(uint64_t t) { if (clock < t) clock = t; }
  void put(unsigned p, bool v) {
    if (p >= 6 && p <= 8) {
      assert(!enabled[0] && !enabled[1] && !enabled[2]);
      address = (address & ~(1u << (p-6))) | (unsigned(v) << (p-6));
    }
    if (p >= 9 && p <= 11) {
      if (enabled[p-9] != v)
        std::printf("%llu,G,%u,%u\n", (unsigned long long)clock,
                    (p-9)*8+address, unsigned(v));
      enabled[p-9] = v;
      assert(unsigned(enabled[0])+enabled[1]+enabled[2] <= 1);
    }
  }
  void dac(uint16_t code) {
    assert(!enabled[0] && !enabled[1] && !enabled[2]);
    auto bytes = ssi::dac_packet(8, code);
    clock += 2;
    std::printf("%llu,D,0,%u\n", (unsigned long long)clock,
                (unsigned(bytes[1]) << 8) | bytes[2]);
  }
};
static void emit(void *p, uint8_t s, uint8_t a, uint8_t b) {
  static_cast<ssi::Engine *>(p)->message(s,a,b);
}
int main() {
  ssi::Engine engine;
  synth_midi_stream parser{};
  Trace trace;
  for (unsigned v=0; v<6; v++)
    assert(engine.calibrate(v,16384,110,49152,880));
  auto byte = [&](uint8_t b) { synth_midi_byte(&parser,b,&engine,emit); };
  for (unsigned frame=0; frame<200; frame++) {
    if (frame == 8) {
      byte(0xb0); byte(72); byte(55); // ~40 ms release
      byte(0x90);
      for (uint8_t note : {60,64,67,72,76,79}) {
        byte(note); byte(0xf8); byte(100); // running status + realtime
      }
      assert(engine.notes.gates == 63);
    }
    if (frame == 80) {
      byte(0x80);
      for (uint8_t note : {60,64,67,72,76,79}) { byte(note); byte(0); }
      assert(engine.notes.gates == 0);
    }
    engine.tick(.0005f);
    for (unsigned v=0; v<6; v++)
      std::printf("%u,E,%u,%u\n",frame*500,4*v+3,engine.controls[4*v+3]);
    for (unsigned slot=0; slot<24; slot++)
      assert(ssi::refresh_slot(trace,slot,engine.controls[slot],
                              frame*500+slot*500/24));
  }
  for (auto &env : engine.amp) assert(env.stage == ssi::Envelope::Idle);
}
