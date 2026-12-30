// Desktop adaptation of mcu/ssi_rp2354/main.cpp. See README.md for scope.
#include "engine.h"
#include "voice_transition.h"
#include "hardware/adc.h"
#include "hardware/clocks.h"
#include "hardware/pio.h"
#include "hardware/regs/powman.h"
#include "hardware/spi.h"
#include "hardware/structs/powman.h"
#include "period.pio.h"
#include "pico/multicore.h"
#include "pico/runtime_init.h"
#include "pico/stdlib.h"
#include "refresh_protocol.h"
#include "tusb.h"
#include <atomic>
namespace {
// Set before SDK clocks: the PCB supplies the core from an external 1.1 V LDO.
void external_core_supply() {
  hw_set_bits(&powman_hw->vreg_ctrl,
              POWMAN_PASSWORD_BITS | POWMAN_VREG_CTRL_UNLOCK_BITS);
  hw_set_bits(&powman_hw->vreg, POWMAN_PASSWORD_BITS | POWMAN_VREG_HIZ_BITS);
}
PICO_RUNTIME_INIT_FUNC_HW(external_core_supply, "00060");
constexpr auto &En = ssi::HoldEn;
constexpr unsigned Tune[6] = {0, 1, 2, 3, 26, 5};
constexpr unsigned PotAddr[4] = {14, 15, 16, 21};
constexpr unsigned Sync = 17, Latch = 20, Oe = 13, Run = 22;
std::atomic<uint32_t> sequence{0}, words[24], wave{0};
std::atomic_flag packet_lock = ATOMIC_FLAG_INIT;
std::atomic<bool> allow_audio{false}, refresh_fault{false};
ssi::Engine engine;
synth_midi_stream usb_parser{};
// Debugger diagnostics. Bit zero corresponds to voice one.
std::atomic<uint32_t> calibration_failures{0}, refresh_failures{0};
bool tune_enabled = true, recalibrate = false;
void banks_off() {
  for (auto pin : En)
    gpio_put(pin, 0);
}
void dac_write(uint8_t address, uint16_t value) {
  auto bytes = ssi::dac_packet(address, value);
  gpio_put(Sync, 0);
  spi_write_blocking(spi0, bytes.data(), bytes.size());
  gpio_put(Sync, 1);
}
// Copied under packet_lock with the corresponding DAC values.
desktop::Owners published_owners{};
uint32_t panic_generation = 0, published_panic = 0;
void publish() {
  while (packet_lock.test_and_set(std::memory_order_acquire))
    tight_loop_contents();
  sequence.fetch_add(1, std::memory_order_acq_rel);
  for (unsigned i = 0; i < 24; i++)
    words[i].store(engine.controls[i], std::memory_order_relaxed);
  for (unsigned v = 0; v < 6; ++v)
    published_owners[v] = engine.notes.voice[v].started;
  published_panic = panic_generation;
  wave.store(engine.wave_word(), std::memory_order_relaxed);
  sequence.fetch_add(1, std::memory_order_release);
  packet_lock.clear(std::memory_order_release);
}
struct RefreshHal {
  uint64_t now() { return time_us_64(); }
  void wait_until(uint64_t t) {
    while (time_us_64() < t)
      tight_loop_contents();
  }
  void put(unsigned pin, bool value) { gpio_put(pin, value); }
  void dac(uint16_t value) { dac_write(8, value); }
};
void __not_in_flash_func(refresh)() {
  RefreshHal hal;
  save_and_disable_interrupts();
  desktop::Frame snapshot{}, output{};
  desktop::Owners owners{};
  desktop::VoiceTransition voices[6]{};
  uint32_t panic = 0, applied_panic = 0;
  uint32_t last_seq = 0;
  uint16_t last_wave = 0xffff;
  uint64_t fresh = time_us_64();
  for (;;) {
    uint32_t before = sequence.load(std::memory_order_acquire);
    if (!packet_lock.test_and_set(std::memory_order_acquire)) {
      before = sequence.load(std::memory_order_relaxed);
      std::array<uint16_t, 24> candidate{};
      for (unsigned i = 0; i < 24; i++)
        candidate[i] = uint16_t(words[i].load(std::memory_order_relaxed));
      owners = published_owners;
      panic = published_panic;
      uint16_t next_wave = uint16_t(wave.load(std::memory_order_relaxed));
      packet_lock.clear(std::memory_order_release);
      {
        snapshot = candidate;
        if (before != last_seq) {
          last_seq = before;
          fresh = time_us_64();
        }
        if (next_wave != last_wave) {
          banks_off();
          spi_set_format(spi0, 8, SPI_CPOL_0, SPI_CPHA_0, SPI_MSB_FIRST);
          uint8_t bytes[2] = {uint8_t(next_wave >> 8), uint8_t(next_wave)};
          spi_write_blocking(spi0, bytes, 2);
          gpio_put(Latch, 1);
          busy_wait_us_32(1);
          gpio_put(Latch, 0);
          spi_set_format(spi0, 8, SPI_CPOL_0, SPI_CPHA_1, SPI_MSB_FIRST);
          last_wave = next_wave;
        }
      }
    }
    if (time_us_64() - fresh > 50000)
      refresh_fault.store(true);
    if (refresh_fault.load()) {
      banks_off();
      gpio_put(Run, 0);
      refresh_failures.fetch_add(1);
      while (refresh_fault.load())
        tight_loop_contents();
      fresh = time_us_64();
      continue;
    }
    bool mute = !allow_audio.load() || panic != applied_panic;
    applied_panic = panic;
    for (unsigned v = 0; v < 6; ++v)
      voices[v].advance(output, snapshot, 4 * v, owners[v], mute);
    uint64_t frame = time_us_64();
    for (unsigned i = 0; i < 24; i++) {
      uint64_t start = frame + (i * 500) / 24;
      if (!ssi::refresh_slot(hal, i, output[i], start)) {
        refresh_fault.store(true);
        break;
      }
    }
    gpio_put(Run, allow_audio.load() && !refresh_fault.load());
    while (time_us_64() < frame + 500)
      tight_loop_contents();
  }
}
struct Counter {
  PIO pio;
  unsigned sm;
  uint64_t sum = 0;
  unsigned count = 0;
  uint32_t owner = 0;
  uint64_t settle = 0;
};
Counter counter[6];
void clear_counter(Counter &c) {
  c.sum = 0;
  c.count = 0;
  pio_sm_clear_fifos(c.pio, c.sm);
}
void counters_init() {
  unsigned offsets[2] = {unsigned(pio_add_program(pio0, &ssi_period_program)),
                         unsigned(pio_add_program(pio1, &ssi_period_program))};
  for (unsigned v = 0; v < 6; v++) {
    PIO p = v < 4 ? pio0 : pio1;
    unsigned sm = pio_claim_unused_sm(p, true);
    counter[v].pio = p;
    counter[v].sm = sm;
    pio_gpio_init(p, Tune[v]);
    pio_sm_set_consecutive_pindirs(p, sm, Tune[v], 1, false);
    auto c = ssi_period_program_get_default_config(offsets[v < 4 ? 0 : 1]);
    sm_config_set_in_pins(&c, Tune[v]);
    sm_config_set_jmp_pin(&c, Tune[v]);
    sm_config_set_fifo_join(&c, PIO_FIFO_JOIN_RX);
    pio_sm_init(p, sm, offsets[v < 4 ? 0 : 1], &c);
    pio_sm_set_enabled(p, sm, true);
  }
}
void receive(void *, uint8_t status, uint8_t a, uint8_t b) {
  if ((status & 0xff) == 0xb0 && a == 23) {
    tune_enabled = b >= 64;
    return;
  }
  if (status == 0xb0 && a == 119 && b == 127) {
    recalibrate = true;
    return;
  }
  if (status == 0xff || (status == 0xb0 && a == 120))
    ++panic_generation;
  engine.message(status, a, b);
}
void pot(unsigned i, uint16_t raw) {
  float x = raw / 4095.f;
  auto &p = engine.patch;
  auto ms = [&](float maximum) { return .001f * std::pow(maximum, x); };
  switch (i) {
  case 0:
    p.wave = std::min(2u, unsigned(raw) * 3 / 4096);
    break;
  case 1:
    p.cutoff = x;
    break;
  case 2:
    p.resonance = x;
    break;
  case 3:
    p.filter_amount = 2 * x - 1;
    break;
  case 4:
    p.attack = ms(2000);
    break;
  case 5:
    p.decay = ms(4000);
    break;
  case 6:
    p.sustain = x;
    break;
  case 7:
    p.release = ms(5000);
    break;
  case 8:
    p.filter_attack = ms(2000);
    break;
  case 9:
    p.filter_decay = ms(4000);
    break;
  case 10:
    p.filter_sustain = x;
    break;
  case 11:
    p.filter_release = ms(5000);
    break;
  case 12:
    p.lfo_hz = .05f * std::pow(400.f, x);
    break;
  case 13:
    p.lfo_depth = x * .5f;
    break;
  case 14:
    p.velocity_amount = x;
    break;
  case 15:
    p.volume = x;
    break;
  }
}
} // namespace
int main() {
  for (unsigned pin :
       {Sync, Latch, Oe, Run, 6u, 7u, 8u, 9u, 10u, 11u, 14u, 15u, 16u, 21u}) {
    gpio_init(pin);
    gpio_put(pin, pin == Sync || pin == Oe);
    gpio_set_dir(pin, GPIO_OUT);
  }
  spi_init(spi0, 20000000);
  gpio_set_function(18, GPIO_FUNC_SPI);
  gpio_set_function(19, GPIO_FUNC_SPI);
  spi_set_format(spi0, 8, SPI_CPOL_0, SPI_CPHA_1, SPI_MSB_FIRST);
  dac_write(4,
            0); // REF-DIV=0, BUFF-GAIN=0: internal 2.5 V reference, 0..2.5 V.
  sleep_ms(2);
  gpio_put(Oe, 0);
  adc_init();
  adc_gpio_init(27);
  adc_select_input(1);
  counters_init();
  tusb_init();
  tud_disconnect();
  publish();
  multicore_launch_core1(refresh);
  uint64_t tick = time_us_64(), last_pot = tick, phase_start = tick;
  unsigned phase = 0;
  double frequency[2][6]{};
  bool measured[6] = {};
  bool attached = false;
  unsigned pot_index = 0;
  uint16_t filtered[16] = {}, applied[16] = {};
  bool pot_seen[16] = {};
  auto begin_calibration = [&]() {
    allow_audio.store(false);
    engine.panic();
    engine.fault = false;
    for (auto &c : engine.calibration)
      c.valid = false;
    engine.enabled = 0;
    calibration_failures.store(0);
    phase = 0;
    phase_start = time_us_64();
    for (unsigned v = 0; v < 6; v++) {
      measured[v] = false;
      clear_counter(counter[v]);
    }
  };
  begin_calibration();
  for (;;) {
    uint64_t now = time_us_64();
    // MCU supply is USB-only: executing here establishes that VBUS is present.
    constexpr bool host = true;
    if (host != attached) {
      if (host)
        tud_connect();
      else {
        tud_disconnect();
        engine.panic();
        usb_parser = {};
      }
      attached = host;
    }
    tud_task();
    uint8_t bytes[48];
    unsigned n = tud_midi_stream_read(bytes, sizeof(bytes));
    for (unsigned i = 0; i < n; i++)
      synth_midi_byte(&usb_parser, bytes[i], nullptr, receive);
    if (recalibrate) {
      recalibrate = false;
      begin_calibration();
      // Audio is inhibited before releasing the refresh core.
      refresh_fault.store(false);
      now = time_us_64();
      tick = now;
      continue;
    }
    if (refresh_fault.load()) {
      engine.fault = true;
      engine.panic();
      allow_audio.store(false);
    }
    for (unsigned v = 0; v < 6; v++) {
      auto &c = counter[v];
      if (phase < 2 && now - phase_start < 20000) {
        clear_counter(c);
        continue;
      }
      if (phase >= 2 &&
          (c.owner != engine.notes.voice[v].started || now < c.settle)) {
        if (c.owner != engine.notes.voice[v].started) {
          c.owner = engine.notes.voice[v].started;
          c.settle = now + 20000;
        }
        clear_counter(c);
        continue;
      }
      while (!pio_sm_is_rx_fifo_empty(c.pio, c.sm)) {
        uint32_t periods = ~pio_sm_get(c.pio, c.sm);
        if (periods > 0) {
          c.sum += uint64_t(periods) * 3;
          c.count++;
        }
      }
      unsigned required = phase < 2 ? 8 : 32;
      if (c.count >= required && c.sum) {
        double hz = double(clock_get_hz(clk_sys)) * c.count / c.sum;
        if (phase < 2) {
          frequency[phase][v] = hz;
          measured[v] = true;
        } else if (tune_enabled && engine.tune(v, hz))
          c.settle = now + 20000;
        clear_counter(c);
      }
    }
    if (now - tick >= 500) {
      float dt = float(now - tick) * 1e-6f;
      tick = now;
      if (dt > .02f) {
        engine.fault = true;
        engine.panic();
        allow_audio.store(false);
      }
      if (phase < 2) {
        bool all = true;
        for (bool m : measured)
          all &= m;
        if (all || now - phase_start > 4000000) {
          uint32_t failed = calibration_failures.load();
          for (unsigned v = 0; v < 6; ++v)
            if (!measured[v])
              failed |= 1u << v;
          if (phase == 0 && failed != 0x3f) {
            phase = 1;
            phase_start = now;
            for (unsigned v = 0; v < 6; v++) {
              measured[v] = (failed & (1u << v)) != 0;
              clear_counter(counter[v]);
            }
          } else {
            phase = 2;
            for (unsigned v = 0; v < 6; v++)
              if (!(failed & (1u << v)) &&
                  !engine.calibrate(v, 16384, frequency[0][v], 49152,
                                    frequency[1][v]))
                failed |= 1u << v;
            engine.enabled = 0x3f & ~failed;
            engine.panic();
            if (!engine.enabled)
              engine.fault = true;
            allow_audio.store(engine.ready() && !refresh_fault.load());
          }
          calibration_failures.store(failed);
        }
        for (unsigned v = 0; v < 6; v++) {
          engine.controls[4 * v] = phase == 0 ? 16384 : 49152;
          engine.controls[4 * v + 3] = 65535;
        }
      } else
        engine.tick(std::min(dt, .02f));
      publish();
    }
    if (now - last_pot >= 1000) {
      last_pot = now;
      for (unsigned b = 0; b < 4; b++)
        gpio_put(PotAddr[b], (pot_index >> b) & 1);
      busy_wait_us_32(50);
      uint16_t raw = adc_read();
      unsigned i = pot_index;
      if (!pot_seen[i]) {
        filtered[i] = raw;
        applied[i] = raw;
        pot_seen[i] = true;
      } else {
        filtered[i] = uint16_t((7 * unsigned(filtered[i]) + raw) / 8);
        if (std::abs(int(filtered[i]) - applied[i]) >= 16) {
          applied[i] = filtered[i];
          pot(i, filtered[i]);
        }
      }
      pot_index = (pot_index + 1) % 16;
    }
  }
}
