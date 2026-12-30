#pragma once
#include "../shared/midi_stream.h"
#include "../shared/patch_defaults.h"
#include "../shared/voice_allocator.h"
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
namespace ssi {
constexpr unsigned Voices = 6, Controls = 24;
struct Envelope {
  enum Stage { Idle, Attack, Decay, Sustain, Release } stage = Idle;
  float level = 0;
  bool gate = false;
  void set_gate(bool g) {
    if (g != gate) {
      stage = g ? Attack : Release;
      gate = g;
    }
  }
  void tick(float dt, float a, float d, float s, float r) {
    switch (stage) {
    case Attack:
      level += a > 0 ? dt / a : 1;
      if (level >= 1) {
        level = 1;
        stage = Decay;
      }
      break;
    case Decay:
      level -= d > 0 ? dt * (1 - s) / d : 1;
      if (level <= s) {
        level = s;
        stage = Sustain;
      }
      break;
    case Sustain:
      level = s;
      break;
    case Release:
      level -= r > 0 ? dt / r : 1;
      if (level <= 0) {
        level = 0;
        stage = Idle;
      }
      break;
    default:
      level = 0;
      break;
    }
  }
};
struct Patch {
  float attack = .001f * SYNTH_PATCH_ATTACK_MS,
        decay = .001f * SYNTH_PATCH_DECAY_MS;
  float sustain = float(SYNTH_PATCH_SUSTAIN) / 4095,
        release = .001f * SYNTH_PATCH_RELEASE_MS;
  float cutoff = .5f, resonance = 0, filter_amount = 0, volume = .5f;
  float lfo_hz = 1, lfo_depth = 0, velocity_amount = 1;
  float filter_attack = .012f, filter_decay = .08f, filter_sustain = 0,
        filter_release = .12f;
  uint8_t wave = 0;
};
struct Engine {
  synth_notes notes{};
  Patch patch;
  Envelope amp[6], filter[6];
  struct Calibration {
    double code_per_oct = 0, base_log_hz = 0;
    bool valid = false;
  } calibration[6];
  std::array<uint16_t, 24> controls{};
  float lfo_phase = 0;
  float velocity[6] = {};
  uint16_t pitch[6] = {};
  uint8_t enabled = 0x3f;
  bool fault = false;
  Engine() {
    for (unsigned i = 3; i < 24; i += 4)
      controls[i] = 65535;
  }
  bool ready() const {
    if (!(enabled & 0x3f)) return false;
    for (unsigned v = 0; v < 6; ++v)
      if ((enabled & (1u << v)) && !calibration[v].valid)
        return false;
    return !fault;
  }
  bool calibrate(unsigned v, uint16_t low, double flo, uint16_t high,
                 double fhi) {
    if (v >= 6 || high <= low || !std::isfinite(flo) || !std::isfinite(fhi) ||
        flo <= 0 || fhi <= flo)
      return false;
    double slope = (high - low) / std::log2(fhi / flo);
    if (slope < 1000 || slope > 40000)
      return false;
    calibration[v] = {slope, std::log2(flo) - low / slope, true};
    return true;
  }
  bool code_for(unsigned v, uint8_t note, uint16_t &code) const {
    if (v >= 6 || !calibration[v].valid)
      return false;
    const auto &c = calibration[v];
    double hz = 440 * std::exp2((int(note) - 69) / 12.0);
    double raw = (std::log2(hz) - c.base_log_hz) * c.code_per_oct;
    if (!std::isfinite(raw) || raw < 0 || raw > 65535)
      return false;
    code = uint16_t(std::lround(raw));
    return true;
  }
  static bool gates_io(void *p, uint8_t mask) {
    auto &e = *static_cast<Engine *>(p);
    for (unsigned v = 0; v < 6; v++) {
      e.amp[v].set_gate(mask & (1 << v));
      e.filter[v].set_gate(mask & (1 << v));
    }
    return true;
  }
  static bool pitch_io(void *p, uint8_t v, uint8_t note) {
    auto &e = *static_cast<Engine *>(p);
    return e.code_for(v, note, e.pitch[v]);
  }
  synth_note_backend io() { return {this, gates_io, pitch_io}; }
  void panic() {
    notes.pedal = false;
    auto b = io();
    synth_allocate_all_off(&notes, &b);
    for (auto &a : amp) {
      a.level = 0;
      a.stage = Envelope::Idle;
    }
    for (unsigned i = 3; i < 24; i += 4)
      controls[i] = 65535;
  }
  void message(uint8_t status, uint8_t a, uint8_t b) {
    if (status == 0xff) {
      panic();
      return;
    }
    if ((status & 15) != 0)
      return;
    auto backend = io();
    if ((status & 0xf0) == 0x90 && b) {
      if (!ready())
        return;
      // A note must fit every possible allocated voice; never silently clamp
      // pitch.
      for (unsigned v = 0; v < 6; v++) {
        uint16_t code;
        if ((enabled & (1u << v)) && !code_for(v, a, code))
          return;
      }
      int v = -1;
      if (!synth_allocate_on_masked(&notes, enabled, &backend, a, b, &v)) {
        fault = true;
        panic();
        return;
      }
      if (v >= 0)
        velocity[v] = b / 127.f;
    } else if ((status & 0xf0) == 0x80 || ((status & 0xf0) == 0x90 && !b))
      synth_allocate_off(&notes, &backend, a);
    else if ((status & 0xf0) == 0xb0) {
      switch (a) {
      case 64:
        synth_allocate_sustain(&notes, &backend, b >= 64);
        break;
      case 120:
        panic();
        break;
      case 123:
        synth_allocate_all_off(&notes, &backend);
        break;
      case 74:
        patch.cutoff = b / 127.f;
        break;
      case 71:
        patch.resonance = b / 127.f;
        break;
      case 70:
        patch.sustain = b / 127.f;
        break;
      case 20:
        patch.filter_sustain = b / 127.f;
        break;
      case 21:
        patch.filter_amount = (int(b) - 64) / 64.f;
        break;
      case 7:
        patch.volume = b / 127.f;
        break;
      case 73:
        patch.attack = .001f * std::pow(2000.f, b / 127.f);
        break;
      case 75:
        patch.decay = .001f * std::pow(4000.f, b / 127.f);
        break;
      case 72:
        patch.release = .001f * std::pow(5000.f, b / 127.f);
        break;
      case 76:
        patch.wave = uint8_t((unsigned(b) * 3) / 128);
        break;
      }
    }
  }
  static uint16_t code(float normalized) {
    return uint16_t(std::lround(std::clamp(normalized, 0.f, 1.f) * 65535));
  }
  void tick(float dt) {
    lfo_phase = std::fmod(lfo_phase + dt * patch.lfo_hz, 1.f);
    float lfo = 1 - 4 * std::fabs(lfo_phase - .5f);
    for (unsigned v = 0; v < 6; v++) {
      amp[v].tick(dt, patch.attack, patch.decay, patch.sustain, patch.release);
      filter[v].tick(dt, patch.filter_attack, patch.filter_decay,
                     patch.filter_sustain, patch.filter_release);
      controls[4 * v] = pitch[v];
      controls[4 * v + 1] =
          code(patch.cutoff + patch.filter_amount * filter[v].level +
               patch.lfo_depth * lfo);
      controls[4 * v + 2] = code(patch.resonance);
      float level =
          amp[v].level *
          (1 - patch.velocity_amount + patch.velocity_amount * velocity[v]) *
          patch.volume;
      float db = level > 1e-5f ? -20 * std::log10(level) : 100;
      controls[4 * v + 3] = code(db * .033f / (2.5f * 1.32f));
    }
  }
  uint16_t wave_word() const {
    uint16_t word = 0;
    for (unsigned v = 0; v < 6; v++)
      word |= uint16_t(patch.wave & 3) << (2 * v);
    return word;
  }
  // Held-note correction is additive in log frequency for this exponential VCO.
  bool tune(unsigned v, double measured) {
    if (v >= 6 || !calibration[v].valid || !(notes.gates & (1 << v)) ||
        !std::isfinite(measured) || measured <= 0)
      return false;
    double target = 440 * std::exp2((int(notes.voice[v].note) - 69) / 12.0);
    double delta = calibration[v].code_per_oct * std::log2(target / measured);
    if (std::abs(delta) > .1 * calibration[v].code_per_oct)
      return false;
    int next = int(pitch[v]) + int(std::lround(std::clamp(delta, -64.0, 64.0)));
    if (next < 0 || next > 65535)
      return false;
    int actual = next - pitch[v];
    pitch[v] = uint16_t(next);
    calibration[v].base_log_hz -= actual / calibration[v].code_per_oct;
    return true;
  }
};
} // namespace ssi
