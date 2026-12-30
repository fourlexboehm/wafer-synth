#pragma once
#include <algorithm>
#include <array>
#include <cstdint>

namespace desktop {
using Frame = std::array<uint16_t, 24>;
using Owners = std::array<uint32_t, 6>;

struct VoiceTransition {
  uint32_t owner = 0;
  uint16_t attenuation = 65535;

  // Nominal 100 dB full scale. Limit large changes near unity more tightly
  // than changes near silence. Work entirely in DAC codes on the refresh core.
  static uint16_t slew(int current, int target) {
    // Cross at most one quarter of nominal linear gain per frame.
    // Boundaries correspond to 75%, 50%, 25% and silence.
    constexpr int boundaries[] = {1638, 3946, 7891, 65535};
    int lower = 0;
    for (int upper : boundaries) {
      if (target > current && current < upper)
        return std::min(target, upper);
      if (target < current && current <= upper)
        return std::max(target, lower);
      lower = upper;
    }
    return target;
  }

  void advance(Frame &output, const Frame &requested, unsigned index,
               uint32_t next, bool mute) {
    if (!mute && owner != next && attenuation != 65535) {
      // Keep the old pitch and filter until a complete muted frame has
      // reached the board. A newer steal simply replaces the pending note.
      attenuation = slew(attenuation, 65535);
    } else {
      owner = next;
      for (unsigned i = index; i < index + 3; ++i)
        output[i] = requested[i];
      attenuation = mute ? 65535 : slew(attenuation, requested[index + 3]);
    }
    output[index + 3] = attenuation;
  }
};
} // namespace desktop
