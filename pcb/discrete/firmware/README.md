# Desktop RP2354A target (not the Eurorack UF2)

This target matches `pcb/discrete`: the controller is powered only from USB,
GPIO24 has **no VBUS detector**, GPIO25 has no MIDI receiver and GPIO12 has no
SHIFT switch. USB therefore attaches without polling unconnected GPIO24.
Descriptors identify a bus-powered device requesting 250 mA (a provisional
budget to verify by current measurement). Analog rails are external and must
also be supplied; this is not a standalone rack-powered board.

`main.cpp` is an explicit desktop adaptation of the current
`mcu/ssi_rp2354/main.cpp`. Engine, refresh protocol, PIO program, TinyUSB config
and shared allocator/MIDI code are reused from that directory. The two main
loops must be kept in sync when upstream fixes land. No Eurorack files were
modified. The external 1.1 V core-regulator startup setting is retained.

With Pico SDK 2.3.1 and its TinyUSB submodule:

```
PICO_SDK_PATH=/path/to/pico-sdk cmake -S pcb/discrete/firmware \
  -B build/ssi_desktop -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/ssi_desktop
```

Flash `ssi_desktop.uf2`, not `ssi_synth.uf2`. BOOTSEL/SWD bring-up, USB
enumeration, timing, calibration and audio still require hardware tests.
The example VID/PID is for local prototype use, not a production allocation.
USB current and behavior before configuration/suspend need measurement; do not
claim USB compliance from a successful build. Power/reset sequencing with
analog-only or USB-only power remains a qualification item.

### Recovery and reduced polyphony

Send MIDI channel 1 CC119 value 127 to retry after analog power settles or
after a refresh fault. Output stays muted during calibration. Each measurement
phase allows four seconds. Only voices passing both measurements participate
in allocation and stealing. With no valid voices the output stays muted.
A refresh deadline miss disconnects the hold banks and mutes until a retry.
Inspect calibration_failures (bit 0 = voice 1) and refresh_failures (cumulative
count) via SWD. Repeated failures need timing or hardware investigation.

From pcb/discrete, run the host allocator regression with
`clang++ -std=c++17 tests/partial_calibration.cpp -o /tmp/desktop-mask && /tmp/desktop-mask`.
Run `python3 tests/verify_electrical.py` for nominal analog checks.

### Desktop voice transitions

The refresh core limits gain changes using the nominal 33 mV/dB law.
On a change of voice owner it retains pitch, cutoff and resonance while
closing the old VCA. A full-scale steal takes four refresh frames to mute
(about 2 ms at 2 kHz). The next frame writes pitch before reopening the
VCA. New requests during the fade replace the pending target. CC120 and
system reset bypass the fade. The limiter also affects very fast envelopes
and volume changes. Envelope time continues during the fade, so a short
transient can be reduced. Waveform selection is global and switches directly.

Run the host regression from wafer-synth with

    c++ -std=c++17 pcb/discrete/tests/voice_transitions.cpp -o /tmp/revd-transition
    /tmp/revd-transition

For bench verification, capture HOLD_AMP_1, HOLD_PITCH_1 and line output
while stealing a full-level sustained voice with alternating velocities
127 and 32. Check for a muted interval before pitch changes and compare
the transient against an ordinary note onset at the same velocity.
