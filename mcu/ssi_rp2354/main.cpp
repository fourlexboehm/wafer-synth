#include "engine.h"
#include "hardware/adc.h"
#include "hardware/clocks.h"
#include "hardware/pio.h"
#include "hardware/regs/powman.h"
#include "hardware/spi.h"
#include "hardware/structs/powman.h"
#include "hardware/uart.h"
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
constexpr unsigned Sync = 17, Latch = 20, Oe = 13, Run = 22, Vbus = 24;
std::atomic<uint32_t> sequence{0}, words[24], wave{0};
std::atomic_flag packet_lock = ATOMIC_FLAG_INIT;
std::atomic<bool> allow_audio{false}, refresh_fault{false};
ssi::Engine engine;
synth_midi_stream uart_parser{}, usb_parser{};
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
void publish() {
  while (packet_lock.test_and_set(std::memory_order_acquire))
    tight_loop_contents();
  sequence.fetch_add(1, std::memory_order_acq_rel);
  for (unsigned i = 0; i < 24; i++)
    words[i].store(engine.controls[i], std::memory_order_relaxed);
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
  std::array<uint16_t, 24> snapshot{};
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
      for (;;)
        tight_loop_contents();
    }
    uint64_t frame = time_us_64();
    for (unsigned i = 0; i < 24; i++) {
      uint64_t start = frame + (i * 500) / 24;
      if (!ssi::refresh_slot(hal, i, snapshot[i], start)) {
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
  gpio_init(Vbus);
  gpio_set_dir(Vbus, GPIO_IN);
  gpio_pull_up(Vbus);
  gpio_init(12);
  gpio_set_dir(12, GPIO_IN);
  gpio_pull_up(12);
  spi_init(spi0, 20000000);
  gpio_set_function(18, GPIO_FUNC_SPI);
  gpio_set_function(19, GPIO_FUNC_SPI);
  spi_set_format(spi0, 8, SPI_CPOL_0, SPI_CPHA_1, SPI_MSB_FIRST);
  dac_write(4,
            0); // REF-DIV=0, BUFF-GAIN=0: internal 2.5 V reference, 0..2.5 V.
  sleep_ms(2);
  gpio_put(Oe, 0);
  uart_init(uart1, 31250);
  gpio_set_function(25, GPIO_FUNC_UART);
  uart_set_format(uart1, 8, 1, UART_PARITY_NONE);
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
  bool attached = false, shift_was = false;
  unsigned pot_index = 0;
  uint16_t filtered[16] = {}, applied[16] = {};
  bool pot_seen[16] = {};
  auto begin_calibration = [&]() {
    allow_audio.store(false);
    engine.panic();
    engine.fault = false;
    for (auto &c : engine.calibration)
      c.valid = false;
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
    bool host = !gpio_get(Vbus);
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
    for (unsigned budget = 0; budget < 32 && uart_is_readable(uart1); budget++)
      synth_midi_byte(&uart_parser, uint8_t(uart_getc(uart1)), nullptr,
                      receive);
    if (recalibrate) {
      recalibrate = false;
      begin_calibration();
    }
    if (refresh_fault.load()) {
      engine.fault = true;
      engine.panic();
      allow_audio.store(false);
    }
    bool shift = !gpio_get(12);
    if (shift && !shift_was)
      engine.panic();
    shift_was = shift;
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
        if (all) {
          if (phase == 0) {
            phase = 1;
            phase_start = now;
            for (unsigned v = 0; v < 6; v++) {
              measured[v] = false;
              clear_counter(counter[v]);
            }
          } else {
            phase = 2;
            bool ok = true;
            for (unsigned v = 0; v < 6; v++)
              ok &= engine.calibrate(v, 16384, frequency[0][v], 49152,
                                     frequency[1][v]);
            if (!ok)
              engine.fault = true;
            engine.panic();
            allow_audio.store(ok && !refresh_fault.load());
          }
        } else if (now - phase_start > 4000000) {
          phase = 2;
          engine.fault = true;
          engine.panic();
          allow_audio.store(false);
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
