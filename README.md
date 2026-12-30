# wafer-synth

An open-source **six-voice polyphonic analog synthesizer**: a custom
mixed-signal chip on the open GF180MCU 180 nm process, and the boards,
firmware and simulation models to turn it into an instrument.

<p align="center">
  <img src="pcb/eurorack/faceplate/preview.png" alt="26 HP Eurorack faceplate: sixteen knobs for wave, filter, two envelopes, LFO, velocity and volume, with stereo out, MIDI in and USB" width="640">
</p>

Every voice is a real analog signal chain:

```
MIDI ─▶ MCU ─SPI─▶ pitch DAC ─▶ VCO ─▶ waveform ─▶ resonant ─▶ VCA ─▶ stereo mix ─▶ out
                   cutoff DAC ──────▶   select       4-pole VCF    ▲
                   gate ─▶ ADSR ───────────────────────────────────┘
```

- **6 voices**: triangle-core VCO with triangle / saw / pulse outputs, its
  own resonant filter (4-pole lowpass, bandpass or highpass) and its own VCA.
- **Digital control, analog sound**: amp and filter envelopes, tuning
  measurement and staged, atomic parameter updates run in on-chip logic. An
  external microcontroller handles MIDI, patches and tuning over a simple SPI
  register map.
- **5 V, few external parts**: stereo line outputs need only DC-blocking
  capacitors; a 2.5 V reference and one bias resistor complete the analog side.

Two ways to build it share the same firmware:

| Path | Directory | What it is |
|---|---|---|
| **Integrated version** | `src/`, `analog/`, `librelane/` | The WS180-6 die for a wafer.space half-height (1 × 0.5) slot: six transistor-level voice macros and a shared analog macro beside the digital controller. |
| **Discrete version** | `pcb/discrete/`, `pcb/eurorack/` | The same six-voice architecture built today from off-the-shelf Sound Semiconductor analog chips (SSI2131 VCO, SSI2144 filter, SSI2164 VCA) and an RP2354A MCU. |

## Hardware

<table>
  <tr>
    <td width="50%"><img src="docs/img/discrete-eurorack.jpg" alt="3D render of the discrete Eurorack module, component side"></td>
    <td width="50%"><img src="docs/img/discrete-desktop.jpg" alt="3D render of the discrete 190 mm desktop board"></td>
  </tr>
  <tr>
    <td align="center">Discrete version, Eurorack</td>
    <td align="center">Discrete version, desktop</td>
  </tr>
</table>

| Board | Directory | Status |
|---|---|---|
| **Discrete, desktop**: 190 × 190 mm, 4-layer, 16 pots, USB-C MIDI, SSI chips | [`pcb/discrete`](pcb/discrete/DESKTOP_REV_D.md) | Routed; clean DRC/ERC; Gerbers in `fabrication/`. Assembly BOM still needs part numbers. Not yet built. |
| **Discrete, Eurorack**: 26 HP module, rack ±12 V, MIDI in, SSI chips | [`pcb/eurorack`](pcb/eurorack/README.md) | Routed electrical prototype with PCB faceplate. Not yet built. |
| **Integrated, Eurorack**: the same module around the custom chip's chip-on-board package | [`pcb/eurorack-chip`](pcb/eurorack-chip/README.md) | Engineering draft; waits for silicon. |
| **Chip motherboards**: Teensy 3.6 / RP2040 bring-up boards | [`pcb/kicad`](pcb/kicad/README.md) | Unrouted drafts. |

All boards are KiCad 9 projects. Each directory's `VALIDATION.md` and
`FABRICATION.md` say what has been checked and what has not.

## The chip

<p align="center">
  <img src="docs/img/chip-layout.jpg" alt="Full WS180-6 die layout: six voice macros in two rows of three, with the shared analog block and digital controller in the middle strip, inside the pad ring" width="820">
</p>

The WS180-6 die (3.93 × 2.53 mm): six analog voice macros, three above and
three below, with the shared analog block and digital controller in the
middle strip, inside the wafer.space pad ring. See [docs/CHIP.md](docs/CHIP.md)
and [analog/voice](analog/voice/README.md).

## Status

This is an **engineering prototype, not a finished instrument**. No board has
been built and no silicon has been fabricated yet.

- Chip: the voice and shared analog macros are routed and pass local foundry
  DRC/LVS. A six-voice transistor-level simulation renders audio. Full-chip DRC,
  LVS and mixed-signal signoff are still open; see [docs/CHIP.md](docs/CHIP.md).
- Boards: copper, connectivity and limited SPICE checks pass. Bench bring-up,
  tuning, noise and mechanical fit are not yet tested.

## Repository layout

| Directory | Contents |
|---|---|
| `src/` | Chip RTL (SystemVerilog): SPI register bank, ADSR engine, tuning counter, pad ring |
| `analog/` | Transistor-level voice, DAC and shared-block design, ngspice checks and layout generators (`analog/discrete_ssi/` models the SSI boards) |
| `librelane/`, `scripts/` | LibreLane RTL-to-GDS flow configuration, floorplan and pad ring |
| `tb/` | RTL, firmware and protocol testbenches |
| `mcu/` | Firmware: shared MIDI, voice allocation and patch code; Teensy 3.6 chip host; RP2354A firmware for the SSI boards (`ssi_rp2354/`) |
| `pcb/` | KiCad boards (above); desktop firmware in `pcb/discrete/firmware/` |
| `host/` | Python SPI frame builders and tuning arithmetic |
| `zig-plugin/` | Real-time software twin: Verilated RTL, the real firmware and a modelled analog voice, for listening before tape-out |
| `reports/` | Retained characterization results and images |
| `docs/` | Chip and SPI reference ([CHIP.md](docs/CHIP.md)), MCU tuning, rendering, voice scaling |

## Getting started

The toolchain is provided by Nix (`nix develop`, or `nix-shell`). It includes
LibreLane, Yosys, Icarus Verilog, Verilator and ngspice.

```sh
make help              # list targets
make sim-spi lint-spi  # SPI register bank simulation and lint
make sim-adsr          # envelope engine
make sim-mcu-firmware  # shared firmware against the SPI model
python3 tb/test_spi_patch.py

make clone-pdk         # fetch the GF180MCU PDK into ./pdk (several GB)
make render-six-pilot  # firmware -> RTL -> six transistor voices -> WAV
```

Board firmware builds with the Pico SDK; see
[`pcb/discrete/firmware`](pcb/discrete/firmware/README.md) and
[`mcu/ssi_rp2354`](mcu/ssi_rp2354/README.md). Board scripts run under KiCad's
bundled Python; each board's README shows the commands.

## License

Apache-2.0: see [LICENSE](LICENSE). Third-party material (the wafer.space
template, LibreLane configuration, KiCad footprints) is listed in
[NOTICE](NOTICE).
