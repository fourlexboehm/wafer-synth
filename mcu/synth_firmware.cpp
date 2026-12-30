// Shared MCU firmware: compiled unchanged for embedded and software-twin HALs.
#include "synth_firmware.h"
#include "synth_notes.h"
#include "synth_smoothing.h"
#include <new>
#include "shared/midi_stream.h"
#include "shared/patch_defaults.h"

struct synth_firmware {
  synth_firmware_hal hal;
  synth_spi spi;
  synth_midi_stream midi{};
  unsigned tuning_cursor = 0;
  // Sustain fields edit envelope set A, which every voice uses; amount and
  // resonance are per voice, so their CCs edit all six.
  synth_smoother smoothers[SYNTH_SMOOTH_FIELD_COUNT][6]{};
  uint32_t last_ms[SYNTH_SMOOTH_FIELD_COUNT][6]{};
  bool ready = false;
  uint32_t duration_ms = SYNTH_SMOOTH_DEFAULT_MS;
  uint32_t last_init_ms = 0;
  synth_notes notes{};
  bool auto_tune = false;
  struct Tuning {
    bool waiting = false;
    uint8_t phase = 0, attempts = 0, confirmations = 0;
    int low = -1, high = 4096;
    uint32_t requested = 0, last_poll = 0, owner = 0;
  };
  Tuning tuning[6];

  explicit synth_firmware(const synth_firmware_hal &h)
      : hal(h), spi{h.transfer, h.context} {}
  uint32_t millis() const { return hal.millis(hal.context); }
  void delayMicroseconds(uint32_t us) { hal.delay_us(hal.context, us); }
  void log(const char *message) {
    if (hal.log)
      hal.log(hal.context, message);
  }
  bool request_tuning(unsigned v) {
    Tuning &t = tuning[v];
    t.phase ^= 1;
    t.requested = millis();
    t.last_poll = t.requested;
    t.owner = notes.voice[v].started;
    t.waiting = true;
    notes.calibrated[v][notes.voice[v].note - SYNTH_LOW_NOTE] = 0;
    return synth_request_measurement(&spi, static_cast<uint8_t>(v), t.phase) &&
           synth_commit(&spi);
  }

  constexpr unsigned targets(unsigned field) {
    return field == SYNTH_SMOOTH_AMP_SUSTAIN ||
                   field == SYNTH_SMOOTH_FILTER_SUSTAIN
               ? 1
               : 6;
  }

  void fault(const char *message) {
    ready = false;
    notes.gates = 0;
    synth_notes_gates(&notes, &spi);
    for (auto &t : tuning)
      t.waiting = false;
    log(message);
  }

  void initialize() {
    midi = {};
    ready = false;
    last_init_ms = millis();
    uint32_t identifier;
    if (!synth_read(&spi, 240, &identifier) || identifier != 0x57530500) {
      fault("ERR discovery: check synth power, clock, reset and SPI wiring");
      return;
    }
    uint32_t capabilities, mode;
    if (!synth_read(&spi, 243, &capabilities) || (capabilities & 63) != 63 ||
        !synth_read(&spi, 241, &mode) || mode != 1) {
      fault("ERR capabilities: host mode, raw pitch, measurement and live "
            "controls required");
      return;
    }
    // Deterministic triangle/low-pass patch. Gate mute precedes live patch
    // edits.
    synth_notes_reset(&notes);
    for (auto &t : tuning)
      t = Tuning{};
    if (!synth_notes_gates(&notes, &spi)) {
      fault("ERR mute");
      return;
    }
    const uint32_t amp[4] = {synth_rate_ms(SYNTH_PATCH_ATTACK_MS, 4095),
                             synth_rate_ms(SYNTH_PATCH_DECAY_MS, 1024),
                             SYNTH_PATCH_SUSTAIN,
                             synth_rate_ms(SYNTH_PATCH_RELEASE_MS, 4095)};
    const uint32_t filter[4] = {synth_rate_ms(SYNTH_PATCH_ATTACK_MS, 4095),
                                synth_rate_ms(SYNTH_PATCH_DECAY_MS, 4095), 0,
                                synth_rate_ms(SYNTH_PATCH_RELEASE_MS, 4095)};
    for (uint8_t f = 0; f < 4; f++)
      if (!synth_envelope_set(&spi, 0, f, amp[f]) ||
          !synth_envelope_set(&spi, 0, f + 4, filter[f])) {
        fault("ERR patch envelopes");
        return;
      }
    for (uint8_t v = 0; v < 6; v++)
      if (!synth_stage(&spi, 8 + v, 650) || !synth_stage(&spi, 68 + 8 * v, 0) ||
          !synth_stage(&spi, 69 + 8 * v, 0) ||
          !synth_filter_envelope(&spi, v, 0) ||
          !synth_stage(&spi, 71 + 8 * v, 0)) {
        fault("ERR patch voice");
        return;
      }
    if (!synth_stage(&spi, 17, 4095) || !synth_commit(&spi)) {
      fault("ERR patch commit");
      return;
    }
    for (unsigned f = 0; f < SYNTH_SMOOTH_FIELD_COUNT; f++)
      for (unsigned t = 0; t < targets(f); t++) {
        if (!synth_smooth_init(&smoothers[f][t], &spi, t,
                               static_cast<synth_smooth_field>(f))) {
          fault("ERR init: host mode, live-envelope/timbre and envelope-set "
                "capabilities required");
          return;
        }
        last_ms[f][t] = millis();
      }
    if (!synth_voice_sets(&spi, 0)) { // every voice on set A
      fault("ERR init: envelope set assignment");
      return;
    }
    ready = true;
    log("OK ready");
  }

  void note_off(uint8_t channel, uint8_t note, uint8_t) {
    if (channel != 1 || !ready)
      return;
    if (!synth_notes_off(&notes, &spi, note))
      fault("ERR note off");
  }

  void note_on(uint8_t channel, uint8_t note, uint8_t velocity) {
    if (channel != 1 || !ready)
      return;
    int v = -1;
    if (!synth_notes_on(&notes, &spi, note, velocity, &v)) {
      fault("ERR note on");
      return;
    }
    if (v >= 0) {
      // Keep request phase across reuse; stale responses cannot tune a new
      // owner.
      uint8_t phase = tuning[v].phase;
      tuning[v] = Tuning{};
      tuning[v].phase = phase;
      if (auto_tune && !request_tuning(static_cast<unsigned>(v)))
        fault("ERR tuning request");
    }
  }

  void service_tuning() {
    if (!ready || !auto_tune)
      return;
    unsigned v = tuning_cursor++ % 6;
    Tuning &t = tuning[v];
    if (!(notes.gates & (1u << v)) || t.owner != notes.voice[v].started) {
      t.waiting = false;
      return;
    }
    if (!t.waiting)
      return;
    if (static_cast<uint32_t>(millis() - t.requested) >= 3500) {
      t.waiting = false;
      log("ERR tuning deadline");
      return;
    }
    if (static_cast<uint32_t>(millis() - t.last_poll) < 2)
      return;
    t.last_poll = millis();
    uint32_t response, ticks;
    if (!synth_read(&spi, 176 + v, &response)) {
      fault("ERR tuning read");
      return;
    }
    if (((response >> 28) & 1) != t.phase)
      return;
    if (response & (1u << 30)) {
      t.waiting = false;
      log("ERR oscillator feedback timeout");
      return;
    }
    if (!synth_measurement_ticks(response, t.phase, &ticks))
      return;
    auto &voice = notes.voice[v];
    double target =
        440.0 * pow(2.0, (static_cast<int>(voice.note) - 69) / 12.0);
    double measured = 32.0 * hal.clock_hz / ticks;
    double cents = 1200.0 * ::log(measured / target) / ::log(2.0);
    t.waiting = false;
    if (++t.attempts >= 32) {
      log("ERR tuning iteration limit");
      return;
    }
    if (fabs(cents) <= 0.5) {
      if (++t.confirmations >= 2) {
        notes.calibrated[v][voice.note - SYNTH_LOW_NOTE] =
            static_cast<uint16_t>(0x8000u | (voice.octave << 12) | voice.fine);
        return;
      }
    } else {
      t.confirmations = 0;
      if (cents < 0)
        t.low = voice.fine;
      else
        t.high = voice.fine;
      if (t.high - t.low <= 1) {
        log("ERR tuning resolution/range");
        return;
      }
      int proposed = static_cast<int>(
          floor((4096 + voice.fine) * target / measured - 4096 + 0.5));
      int delta = proposed - static_cast<int>(voice.fine);
      if (delta > 64)
        delta = 64;
      if (delta < -64)
        delta = -64;
      proposed = voice.fine + delta;
      if (proposed <= t.low || proposed >= t.high)
        proposed = (t.low + t.high) / 2;
      // Bracket fallback must obey the same step bound as nominal correction.
      if (proposed > voice.fine + 64)
        proposed = voice.fine + 64;
      if (proposed < static_cast<int>(voice.fine) - 64)
        proposed = voice.fine - 64;
      if (proposed < 0 || proposed > 4095 || proposed == voice.fine) {
        log("ERR tuning resolution/range");
        return;
      }
      voice.fine = static_cast<uint16_t>(proposed);
      if (!synth_raw_pitch(&spi, static_cast<uint8_t>(v), voice.octave,
                           voice.fine)) {
        fault("ERR tuning pitch");
        return;
      }
    }
    if (!request_tuning(v))
      fault("ERR tuning request");
  }

  void control_change(uint8_t channel, uint8_t control, uint8_t value) {
    if (channel != 1)
      return;
    if (control == 23) {
      auto_tune = value >= 64;
      for (unsigned v = 0; v < 6; v++) {
        uint8_t phase = tuning[v].phase;
        tuning[v] = Tuning{};
        tuning[v].phase = phase;
        if (ready && auto_tune && (notes.gates & (1u << v)) &&
            !request_tuning(v)) {
          fault("ERR tuning request");
          return;
        }
      }
      return;
    }
    if (control == 64 || control == 123 || control == 120) {
      if (!ready)
        return;
      if (control == 64) {
        if (!synth_notes_sustain(&notes, &spi, value >= 64))
          fault("ERR sustain");
      } else if (control == 123) {
        if (!synth_notes_all_off(&notes, &spi))
          fault("ERR all notes off");
      } else {
        // Zero release clears every amplitude envelope on the next 10 us tick.
        uint32_t release;
        if (!synth_read(&spi, 0x203, &release) ||
            !synth_envelope_set(&spi, 0, 3, 0)) {
          fault("ERR panic release");
          return;
        }
        notes.pedal = false;
        if (!synth_notes_all_off(&notes, &spi)) {
          fault("ERR panic gates");
          return;
        }
        delayMicroseconds(30);
        if (!synth_envelope_set(&spi, 0, 3, release))
          fault("ERR restore release");
      }
      return;
    }
    if (control == 22) {
      duration_ms = value;
      return;
    }
    int field = control == 70   ? SYNTH_SMOOTH_AMP_SUSTAIN
                : control == 20 ? SYNTH_SMOOTH_FILTER_SUSTAIN
                : control == 21 ? SYNTH_SMOOTH_FILTER_AMOUNT
                : control == 71 ? SYNTH_SMOOTH_RESONANCE
                                : -1;
    if (field < 0)
      return;
    if (!ready) {
      log("ERR CC ignored: synth not initialized");
      return;
    }
    // Preserve both signed endpoints and an exact zero at MIDI value 64.
    int32_t target =
        field != 2    ? (static_cast<int32_t>(value) * 4095 + 63) / 127
        : value <= 64 ? (static_cast<int32_t>(value) - 64) * 64
                      : ((static_cast<int32_t>(value) - 64) * 4095 + 31) / 63;
    uint32_t now = millis();
    for (unsigned t = 0; t < targets(field); t++) {
      if (smoothers[field][t].target == target)
        continue;
      if (!synth_smooth_target(&smoothers[field][t], target, duration_ms)) {
        fault("ERR smoothing target");
        return;
      }
      last_ms[field][t] = now;
    }
  }

  void service() {
    if (!ready)
      return;
    uint32_t now = millis();
    for (unsigned f = 0; f < SYNTH_SMOOTH_FIELD_COUNT; f++)
      for (unsigned t = 0; t < targets(f); t++) {
        uint32_t elapsed =
            now - last_ms[f][t]; // Unsigned subtraction handles millis wrap.
        if (elapsed == 0)
          continue;
        if (!synth_smooth_tick(&smoothers[f][t], &spi, elapsed)) {
          fault("ERR SPI; retrying initialization");
          return;
        }
        last_ms[f][t] = now;
      }
  }
  void tick() {
    service();
    service_tuning();
    if (!ready && static_cast<uint32_t>(millis() - last_init_ms) >= 1000)
      initialize();
  }
};

extern "C" {
synth_firmware *synth_firmware_create(const synth_firmware_hal *hal) {
  if (!hal || !hal->transfer || !hal->millis || !hal->delay_us ||
      !hal->clock_hz)
    return nullptr;
  return new (std::nothrow) synth_firmware(*hal);
}
void synth_firmware_destroy(synth_firmware *fw) { delete fw; }
void synth_firmware_start(synth_firmware *fw) { fw->initialize(); }
void synth_firmware_tick(synth_firmware *fw) { fw->tick(); }
void synth_firmware_note_on(synth_firmware *fw, uint8_t channel, uint8_t note,
                            uint8_t velocity) {
  fw->note_on(channel, note, velocity);
}
void synth_firmware_note_off(synth_firmware *fw, uint8_t channel, uint8_t note,
                             uint8_t velocity) {
  fw->note_off(channel, note, velocity);
}
void synth_firmware_cc(synth_firmware *fw, uint8_t channel, uint8_t control,
                       uint8_t value) {
  fw->control_change(channel, control, value);
}
void synth_firmware_midi_byte(synth_firmware *fw, uint8_t byte) {
  if (!fw)
    return;
  synth_midi_byte(&fw->midi, byte, fw,
                  [](void *context, uint8_t status, uint8_t a, uint8_t b) {
                    auto *f = static_cast<synth_firmware *>(context);
                    uint8_t ch = (status & 15) + 1;
                    switch (status & 0xf0) {
                    case 0x80:
                      f->note_off(ch, a, b);
                      break;
                    case 0x90:
                      f->note_on(ch, a, b);
                      break;
                    case 0xb0:
                      f->control_change(ch, a, b);
                      break;
                    default:
                      if (status == 0xff)
                        f->control_change(1, 120, 0);
                      break;
                    }
                  });
}
bool synth_firmware_ready(const synth_firmware *fw) { return fw && fw->ready; }
uint16_t synth_firmware_calibrated(const synth_firmware *fw, uint8_t voice,
                                   uint8_t note) {
  if (!fw || voice >= 6 || note < 24 || note > 120)
    return 0;
  return fw->notes.calibrated[voice][note - 24];
}
}
