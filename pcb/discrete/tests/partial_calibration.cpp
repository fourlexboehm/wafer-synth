#include "../../../mcu/ssi_rp2354/engine.h"
#include <cassert>

int main() {
  for (unsigned mask = 0; mask < 64; ++mask) {
    ssi::Engine engine;
    engine.enabled = mask;
    for (unsigned v = 0; v < 6; ++v)
      if (mask & (1u << v))
        assert(engine.calibrate(v, 16384, 110, 49152, 880));
    assert(engine.ready() == (mask != 0));
    for (unsigned note = 60; note < 76; ++note) {
      engine.message(0x90, note, 100);
      engine.tick(.001f);
      assert(!(engine.notes.gates & ~mask));
      for (unsigned v = 0; v < 6; ++v)
        if (!(mask & (1u << v)))
          assert(engine.controls[4 * v + 3] == 65535);
    }
    assert(engine.notes.gates == mask);
    engine.panic();
    assert(!engine.notes.gates);
  }
}
