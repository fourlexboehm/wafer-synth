/* Shared six-voice allocation policy, independent of chip registers/GPIO.
 * octave/fine/calibrated are retained backend storage for the existing C ABI;
 * allocation itself does not read them. Serialize calls per instance.
 */
#ifndef SYNTH_VOICE_ALLOCATOR_H
#define SYNTH_VOICE_ALLOCATOR_H
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
typedef struct {
  void *context;
  bool (*gates)(void *, uint8_t);
  bool (*pitch)(void *, uint8_t, uint8_t);
} synth_note_backend;
enum { SYNTH_LOW_NOTE = 24, SYNTH_HIGH_NOTE = 120, SYNTH_NOTE_COUNT = 97 };
typedef struct {
  uint8_t note, octave;
  uint16_t fine;
  bool assigned, key_down;
  uint32_t started;
} synth_note_voice;
typedef struct {
  synth_note_voice voice[6];
  uint16_t calibrated[6][SYNTH_NOTE_COUNT]; /* raw pitch word, zero = unknown */
  uint16_t
      stolen_offs[SYNTH_NOTE_COUNT]; /* FIFO note-offs owed by stolen keys */
  uint32_t serial;
  uint8_t gates;
  bool pedal;
} synth_notes;

static inline void synth_allocate_reset(synth_notes *notes) {
  memset(notes, 0, sizeof(*notes));
}
static inline bool synth_allocate_gates(synth_notes *notes,
                                        const synth_note_backend *io) {
  return io->gates(io->context, notes->gates);
}
static inline bool synth_allocate_off(synth_notes *notes,
                                      const synth_note_backend *io,
                                      uint8_t note) {
  if (note < SYNTH_LOW_NOTE || note > SYNTH_HIGH_NOTE)
    return true;
  uint16_t *owed = &notes->stolen_offs[note - SYNTH_LOW_NOTE];
  if (*owed) {
    --*owed;
    return true;
  }
  int found = -1;
  for (int v = 0; v < 6; v++) {
    synth_note_voice *voice = &notes->voice[v];
    if (voice->assigned && voice->key_down && voice->note == note &&
        (found < 0 ||
         (uint32_t)(notes->serial - voice->started) >
             (uint32_t)(notes->serial - notes->voice[found].started)))
      found = v;
  }
  if (found < 0)
    return true;
  notes->voice[found].key_down = false;
  if (!notes->pedal)
    notes->gates &= (uint8_t)~(1u << found);
  return synth_allocate_gates(notes, io);
}
static inline bool synth_allocate_on_masked(synth_notes *notes, uint8_t enabled,
                                     const synth_note_backend *io, uint8_t note,
                                     uint8_t velocity, int *allocated) {
  if (allocated)
    *allocated = -1;
  if (!velocity)
    return synth_allocate_off(notes, io, note);
  if (note < SYNTH_LOW_NOTE || note > SYNTH_HIGH_NOTE)
    return true;
  int chosen = -1;
  for (int v = 0; v < 6; v++)
    if ((enabled & (1u << v)) && !notes->voice[v].assigned) {
      chosen = v;
      break;
    }
  if (chosen < 0) {
    // Prefer the oldest release tail, then steal the oldest sounding voice.
    for (int pass = 0; pass < 2 && chosen < 0; pass++)
      for (int v = 0; v < 6; v++) {
        if (!(enabled & (1u << v))) continue;
        if (pass == 0 && (notes->gates & (1u << v)))
          continue;
        if (chosen < 0 ||
            (uint32_t)(notes->serial - notes->voice[v].started) >
                (uint32_t)(notes->serial - notes->voice[chosen].started))
          chosen = v;
      }
  }
  if (chosen < 0) return false;
  synth_note_voice *voice = &notes->voice[chosen];
  if (voice->assigned && voice->key_down) {
    uint16_t *owed = &notes->stolen_offs[voice->note - SYNTH_LOW_NOTE];
    if (*owed < UINT16_MAX)
      ++*owed;
  }
  // Ensure an actual falling/rising gate edge even when stealing/retriggering.
  notes->gates &= (uint8_t)~(1u << chosen);
  if (!synth_allocate_gates(notes, io))
    return false;
  voice->note = note;
  voice->assigned = true;
  voice->key_down = true;
  voice->started = ++notes->serial;
  if (!io->pitch(io->context, (uint8_t)chosen, note))
    return false;
  notes->gates |= (uint8_t)(1u << chosen);
  if (!synth_allocate_gates(notes, io))
    return false;
  if (allocated)
    *allocated = chosen;
  return true;
}
static inline bool synth_allocate_on(synth_notes *notes,
                                     const synth_note_backend *io, uint8_t note,
                                     uint8_t velocity, int *allocated) {
  return synth_allocate_on_masked(notes, 0x3f, io, note, velocity, allocated);
}
static inline bool synth_allocate_sustain(synth_notes *notes,
                                          const synth_note_backend *io,
                                          bool down) {
  notes->pedal = down;
  if (!down)
    for (int v = 0; v < 6; v++)
      if (!notes->voice[v].key_down)
        notes->gates &= (uint8_t)~(1u << v);
  return synth_allocate_gates(notes, io);
}
static inline bool synth_allocate_all_off(synth_notes *notes,
                                          const synth_note_backend *io) {
  for (int v = 0; v < 6; v++)
    notes->voice[v].key_down = false;
  memset(notes->stolen_offs, 0, sizeof(notes->stolen_offs));
  if (!notes->pedal)
    notes->gates = 0;
  return synth_allocate_gates(notes, io);
}

#endif
