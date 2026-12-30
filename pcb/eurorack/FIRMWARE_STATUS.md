# RP2354A discrete synth firmware status — 19 October 2026

An initial RP2354A firmware target now cross-builds successfully in
`../../mcu/ssi_rp2354`. A UF2 is generated at
`../../build/ssi_rp2354/ssi_synth.uf2`. It has not been flashed or tested on this
PCB. Full feature mappings, build instructions and limitations are in
`../../mcu/ssi_rp2354/README.md`.

The silicon and SSI targets share MIDI stream parsing, six-voice allocation and
startup envelope defaults. SSI software envelopes, exponential pitch calibration,
DAC/sample-hold scheduling and board drivers are separate from the silicon SPI
register backend. Existing silicon application tests still pass.

Implemented: 2 kHz held-control refresh, six PIO frequency counters, muted
startup calibration, held-note correction, software amp/filter envelopes,
USB/UART MIDI, waveform latch, pot scanner and active-low VBUS attach handling.
Native tests and the ARM/UF2 build pass; hardware timing, actual tuning,
noise/clicks, USB and panel operation remain unqualified. Calibration is RAM-only;
flash persistence, presets, pitch bend/aftertouch and shift-menu UI are pending.

| Function | GPIO |
|---|---|
| Oscillator feedback 1–6 | 0, 1, 2, 3, 26, 5 |
| Hold mux address A0–A2 | 6, 7, 8 |
| Hold bank enables 0–2 | 9, 10, 11 |
| Waveform latch / OE active low | 20 / 13 |
| DAC80501 SYNC active low / SPI0 SCLK / MOSI | 17 / 18 / 19 |
| AUDIO_RUN | 22 |
| Pot scanner S0–S3 / ADC | 14, 15, 16, 21 / 27 (ADC1) |
| MIDI input | 25 (UART1 RX, 31250 baud, 8N1) |
| Front SHIFT button | 12, active low, enable internal pull-up |
| USB VBUS detector | 24, active low (Q2 inversion) |


DAC output is configured to 0–2.5 V. The slot protocol disables all banks,
writes the DAC, sets the address, enables one channel after the 6 µs guard and
disconnects at 20 µs. Waveform changes occur with banks disabled between frames.
Audio stays muted during startup calibration or a fault. The front SHIFT button
currently performs panic. A refresh-core deadline/heartbeat fault requires reset.
