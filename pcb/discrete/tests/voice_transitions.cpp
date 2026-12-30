// Host diagnostic. Convert each published VCA code to nominal linear gain
// using the desktop 1.32x buffer and the firmware's 33 mV/dB assumption.
#include "../../../mcu/ssi_rp2354/engine.h"
#include "../firmware/voice_transition.h"
#include <cassert>
#include <cstdio>

static double gain(const ssi::Engine &engine, unsigned voice) {
  double voltage = engine.controls[4 * voice + 3] * 2.5 * 1.32 / 65536;
  return std::pow(10., -voltage / (.033 * 20));
}

int main() {
  for (int code = 0; code <= 65535; ++code) {
    for (int target : {0, 1638, 3946, 7891, 65535}) {
      int current = code;
      for (int frame = 0; frame < 4; ++frame) {
        int next = desktop::VoiceTransition::slew(current, target);
        assert(next >= std::min(current, target));
        assert(next <= std::max(current, target));
        double change = std::pow(10., -next / 13107.2) -
                        std::pow(10., -current / 13107.2);
        assert(std::abs(change) < .251);
        current = next;
      }
      assert(current == target);
    }
  }
  for (unsigned count : {1u, 6u}) {
    for (unsigned velocity : {127u, 32u}) {
      ssi::Engine engine;
      engine.enabled = (1u << count) - 1;
      for (unsigned v = 0; v < count; ++v)
        assert(engine.calibrate(v, 16384, 110, 49152, 880));
      engine.patch.sustain = 1;
      engine.patch.volume = 1;
      engine.patch.attack = .001f;
      for (unsigned v = 0; v < count; ++v)
        engine.message(0x90, 60 + v, 127);
      engine.tick(.0005f);
      double attack = gain(engine, 0);
      engine.tick(.0005f);
      desktop::VoiceTransition voices[6]{};
      desktop::Frame output{};
      auto refresh = [&](bool mute = false) {
        for (unsigned v = 0; v < 6; ++v)
          voices[v].advance(output, engine.controls, 4 * v,
                            engine.notes.voice[v].started, mute);
      };
      for (int i = 0; i < 4; ++i)
        refresh();
      assert(output == engine.controls);
      auto before = output;
      engine.message(0x90, 72, velocity);
      engine.tick(.0005f);
      unsigned stolen = 0;
      while (stolen < count && before[4 * stolen] == engine.controls[4 * stolen])
        ++stolen;
      assert(stolen < count);
      unsigned pitch = 4 * stolen, amp = pitch + 3;
      for (int frame = 1; frame <= 4; ++frame) {
        auto previous = output;
        refresh();
        assert(output[pitch] == before[pitch]);
        assert(output[amp] > previous[amp]);
        for (unsigned v = count; v < 6; ++v)
          assert(output[4 * v + 3] == 65535);
      }
      assert(output[amp] == 65535);
      refresh();
      assert(output[pitch] == engine.controls[pitch]);
      assert(output[amp] >= 7891);
      for (int i = 0; i < 3; ++i)
        refresh();
      assert(output == engine.controls);
      if (count == 1) {
        engine.message(0x90, 65, 127);
        engine.tick(.0005f);
        refresh();
        engine.message(0x90, 67, 127);
        engine.tick(.0005f);
        for (int i = 0; i < 8; ++i)
          refresh();
        assert(output == engine.controls);
      }
      refresh(true);
      for (unsigned v = 0; v < 6; ++v)
        assert(output[4 * v + 3] == 65535);
      std::printf("%u voices, velocity %u, raw first attack %.4f, fade passed\n",
                  count, velocity, attack);
    }
  }
}
