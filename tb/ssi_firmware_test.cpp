#include "../mcu/ssi_rp2354/engine.h"
#include "../mcu/ssi_rp2354/refresh_protocol.h"
#include "../mcu/synth_notes.h"
#include <cassert>
#include <cstdio>
#include <vector>
struct Event {
  uint8_t status, a, b;
};
static void emit(void *p, uint8_t s, uint8_t a, uint8_t b) {
  static_cast<std::vector<Event> *>(p)->push_back({s, a, b});
}
struct RefreshMock {
  uint64_t clock = 0;
  bool pins[32] = {};
  unsigned writes = 0, enables = 0;
  bool slow = false;
  uint64_t now() { return clock; }
  void wait_until(uint64_t t) {
    if (clock < t)
      clock = t;
  }
  void put(unsigned pin, bool v) {
    bool address = pin >= 6 && pin <= 8;
    if (address)
      assert(!pins[9] && !pins[10] && !pins[11]);
    pins[pin] = v;
    if (pin >= 9 && pin <= 11 && v) {
      unsigned count = pins[9] + pins[10] + pins[11];
      assert(count == 1);
      enables++;
    }
  }
  void dac(uint16_t value) {
    assert(!pins[9] && !pins[10] && !pins[11]);
    auto packet = ssi::dac_packet(8, value);
    assert(packet[0] == 8 && packet[1] == (value >> 8) &&
           packet[2] == (value & 255));
    writes++;
    clock += slow ? 9 : 2;
  }
};
int main() {
  RefreshMock hardware;
  for (unsigned frame = 0; frame < 2; frame++)
    for (unsigned i = 0; i < 24; i++)
      assert(ssi::refresh_slot(hardware, i, uint16_t(i * 2000),
                               frame * 500 + i * 500 / 24));
  assert(hardware.writes == 48 && hardware.enables == 48 && !hardware.pins[9] &&
         !hardware.pins[10] && !hardware.pins[11]);
  RefreshMock late;
  late.slow = true;
  assert(!ssi::refresh_slot(late, 0, 65535, 0));
  assert(late.enables == 0);
  auto unity = ssi::dac_packet(4, 0);
  assert(unity[0] == 4 && unity[1] == 0 && unity[2] == 0);
  synth_midi_stream parser{};
  std::vector<Event> events;
  for (uint8_t b : {0x90, 60, 0xf8, 100, 62, 100, 0xf0, 1, 2, 0xf7, 64, 100,
                    0x80, 60, 0, 0xff})
    synth_midi_byte(&parser, b, &events, emit);
  assert(events.size() == 4 && events[0].a == 60 && events[1].a == 62 &&
         events.back().status == 0xff);
  ssi::Engine e;
  assert(!e.ready());
  e.message(0x90, 60, 127);
  assert(e.notes.gates == 0);
  for (unsigned v = 0; v < 6; v++)
    assert(e.calibrate(v, 16384, 110, 49152, 880));
  assert(e.ready());
  for (uint8_t n = 60; n < 67; n++)
    e.message(0x90, n, 127);
  assert(e.notes.gates == 63 && e.notes.voice[0].note == 66);
  e.message(0x80, 60, 0);
  assert(e.notes.gates == 63); // stolen-note debt
  e.message(0xb0, 64, 127);
  e.message(0x80, 66, 0);
  assert(e.notes.gates == 63);
  e.message(0xb0, 64, 0);
  assert(!(e.notes.gates & 1));
  e.tick(.02f);
  for (unsigned v = 0; v < 6; v++)
    assert(e.controls[4 * v + 2] == 0);
  e.message(0xb0, 120, 0);
  e.tick(.001f);
  for (unsigned v = 0; v < 6; v++)
    assert(e.controls[4 * v + 3] == 65535);
  synth_allocate_reset(&e.notes);
  e.message(0x90, 60, 127);
  e.tick(.012f);
  assert(e.controls[3] < 20000);
  uint16_t before = e.pitch[0];
  assert(e.tune(0, 261.625565 * std::exp2(5. / 1200)));
  assert(e.pitch[0] < before);
  e.message(0x90, 1, 100);
  assert(!e.fault); // outside calibrated range is ignored
  assert(!e.calibrate(0, 1, 100, 2, 90));
  synth_midi_stream fuzz{};
  uint32_t random = 0x21312164;
  for (unsigned i = 0; i < 100000; i++) {
    random = random * 1664525u + 1013904223u;
    synth_midi_byte(&fuzz, uint8_t(random >> 24), &e,
                    [](void *p, uint8_t st, uint8_t a, uint8_t b) {
                      static_cast<ssi::Engine *>(p)->message(st, a, b);
                    });
    if (i % 100 == 0)
      e.tick(.0005f);
  }
  ssi::Envelope env;
  env.set_gate(true);
  env.tick(.012f, .012f, .08f, .75f, .12f);
  assert(env.level == 1);
  env.set_gate(false);
  env.tick(.12f, .012f, .08f, .75f, .12f);
  assert(env.level == 0);
  puts("PASS: refresh sequencing/overrun mute contract, shared MIDI "
       "parser/allocation, SSI calibration/range, sustain/stealing, envelopes, "
       "panic and held-note correction");
}
