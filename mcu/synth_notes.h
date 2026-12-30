/* Silicon-register adapter for the shared allocator. */
#ifndef WAFER_SYNTH_NOTES_H
#define WAFER_SYNTH_NOTES_H
#include "shared/voice_allocator.h"
#include "synth_spi.h"
#include <math.h>
typedef struct {
  synth_notes *notes;
  synth_spi *spi;
} synth_chip_note_context;
static inline bool synth_chip_gates(void *ctx, uint8_t gates) {
  synth_chip_note_context *c = (synth_chip_note_context *)ctx;
  return synth_stage(c->spi, 16, gates) && synth_commit(c->spi);
}
static inline bool synth_chip_pitch(void *ctx, uint8_t v, uint8_t note) {
  synth_chip_note_context *c = (synth_chip_note_context *)ctx;
  unsigned relative = note - SYNTH_LOW_NOTE;
  uint8_t octave = (uint8_t)(relative / 12);
  if (octave > 7)
    octave = 7;
  unsigned fine = (unsigned)floor(
      (pow(2.0, (double)relative / 12.0 - octave) - 1) * 4096 + 0.5);
  if (fine > 4095)
    fine = 4095;
  uint16_t saved = c->notes->calibrated[v][relative];
  if (saved) {
    octave = (saved >> 12) & 7;
    fine = saved & 4095;
  }
  c->notes->voice[v].octave = octave;
  c->notes->voice[v].fine = (uint16_t)fine;
  return synth_raw_pitch(c->spi, v, octave, (uint16_t)fine);
}
static inline void synth_notes_reset(synth_notes *n) {
  synth_allocate_reset(n);
}
static inline bool synth_notes_gates(synth_notes *n, synth_spi *s) {
  return synth_stage(s, 16, n->gates) && synth_commit(s);
}
static inline bool synth_notes_on(synth_notes *n, synth_spi *s, uint8_t note,
                                  uint8_t vel, int *v) {
  synth_chip_note_context c = {n, s};
  synth_note_backend io = {&c, synth_chip_gates, synth_chip_pitch};
  return synth_allocate_on(n, &io, note, vel, v);
}
static inline bool synth_notes_off(synth_notes *n, synth_spi *s, uint8_t note) {
  synth_chip_note_context c = {n, s};
  synth_note_backend io = {&c, synth_chip_gates, synth_chip_pitch};
  return synth_allocate_off(n, &io, note);
}
static inline bool synth_notes_sustain(synth_notes *n, synth_spi *s,
                                       bool down) {
  synth_chip_note_context c = {n, s};
  synth_note_backend io = {&c, synth_chip_gates, synth_chip_pitch};
  return synth_allocate_sustain(n, &io, down);
}
static inline bool synth_notes_all_off(synth_notes *n, synth_spi *s) {
  synth_chip_note_context c = {n, s};
  synth_note_backend io = {&c, synth_chip_gates, synth_chip_pitch};
  return synth_allocate_all_off(n, &io);
}
#endif
