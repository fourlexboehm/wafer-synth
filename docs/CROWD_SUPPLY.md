# WS180-6 campaign draft

The campaign product is the packaged synthesizer IC itself. An evaluation board
may be a development aid, but is not the planned primary product.

## Project description

WS180-6 is a six-voice analog synthesizer chip in development for makers and
instrument designers. Each voice combines an oscillator, selectable waveforms,
its own resonant filter, and digitally controlled ADSR envelopes. A shared SPI
interface lets an external microcontroller handle MIDI, editable patches and
automatic oscillator tuning. The project targets 5 V operation, stereo audio
outputs and minimal external analog components.

We plan to sell the chips directly, with circuit documentation and reference
MCU firmware to help customers build polyphonic synthesizers, embedded sound
modules and experimental instruments. The analog blocks are being designed
for reuse in future variants with different voice counts.

## Present status

There is no fabricated silicon yet. Six-voice transistor simulation has produced
a short stereo WAV, and complete routed voice/common analog macros pass local foundry DRC/LVS.
The macros include the DACs, references and line drivers; the RTL wrapper connects
their controls and oscillator feedback. Full-chip signoff, extracted verification,
fabrication, packaging and silicon testing remain. Electrical ratings and performance are
design targets until qualified on fabricated chips.

The [layout progress image](../reports/images/layout_progress.png) depicts
actual GDS geometry from completed building blocks, not a complete chip or a
die photograph. Its panels use independent scales, shown with their dimensions.
