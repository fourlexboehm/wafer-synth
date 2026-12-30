# Changing voice count

Voice count is a chip-generation choice. Runtime polyphony can be lower than
the manufactured count, but firmware cannot add physical voices to a chip.
The present digital interface, host example and offline RTL/audio pipeline
are six-voice implementations; they have not become variable-count hardware.

Keep oscillator, pitch DAC/current converter, waveform selector, filter,
amplitude DAC and VCA inside a reusable single-voice boundary. Their device
dimensions and controls should not depend on the number of other voices.
Replicate verified voice blocks rather than sharing filters or analog envelope
state between voices. The DAC resistor cells, MOS banks and scalable selector
generators are independent of voice count and reusable for each instance.

Shared circuits need an explicit sizing pass when count changes:

* Reference distribution and bias generation: total DC/transient load, routing
  resistance, startup and coupling grow with the number of instances.
* Stereo mixer: generate one input-arm pair per voice. Its resistor network
  averages weighted inputs; a single voice's gain changes with count. Check
  VCA loading and intended overall gain when changing count or arm resistance.
* Output followers: there are still two, but their input network and resulting
  signal levels change. Qualify noise, distortion and external line loading.
* Digital envelopes, registers, counters and firmware allocation/calibration:
  provision one set per manufactured voice and report the count to firmware.
* Layout: repeat voice tiles, then resize shared buses, supplies and floorplan;
  matching, isolation, extraction and area checks must be repeated.

`analog/voice/build_stereo_mixer.py --voices N --output /path/mixer.spice`
generates the circuit mixer for 1..32 inputs, with the same positional output,
bias, reference and supply interface. The default remains six voices. The
generator retains the existing six-input resistor topology and physical MOS
followers. `check_stereo_mixer.py` checks nominal DC pan weights at 1/4/6/8
inputs; it does not establish full N-voice audio quality or reference capacity.
Generate alternate counts to alternate files until the entire digital/analog
integration is updated.

The current register map is not an arbitrary-count ABI. Voice registers,
measurement readbacks, pad wiring, firmware examples and tests contain six-voice
assumptions. In particular, expanding active-register ranges can collide with
measurement addresses. A count change needs a reviewed register map/capability
revision and regenerated tests, not just a loop-bound edit.

No extra external per-voice controls or components are planned: the host still
uses the shared SPI interface and the board sees stereo outputs. Actual supply
current, package/pad capacity and on-chip reference/driver implementation remain
constraints, and may force a larger slot.
