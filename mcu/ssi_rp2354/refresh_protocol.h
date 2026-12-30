#pragma once
#include <array>
#include <cstdint>
namespace ssi {
constexpr unsigned HoldEn[3] = {9, 10, 11}, HoldAddress[3] = {6, 7, 8};
inline std::array<uint8_t, 3> dac_packet(uint8_t address, uint16_t value) {
  return {address, uint8_t(value >> 8), uint8_t(value)};
}
// HAL now()/wait_until() are absolute microseconds; no blocking on the UI core.
// Every return path disconnects banks. The caller keeps master mute on a fault.
template <class Hal>
bool refresh_slot(Hal &h, unsigned slot, uint16_t code, uint64_t start) {
  auto off = [&]() {
    for (auto pin : HoldEn)
      h.put(pin, false);
  };
  off();
  h.wait_until(start);
  if (slot >= 24 || h.now() > start + 2)
    return false;
  h.dac(code);
  for (unsigned bit = 0; bit < 3; bit++)
    h.put(HoldAddress[bit], (slot >> bit) & 1);
  h.wait_until(start + 6);
  if (h.now() > start + 7)
    return false;
  h.put(HoldEn[slot / 8], true);
  h.wait_until(start + 20);
  off();
  return h.now() <= start + 22;
}
} // namespace ssi
