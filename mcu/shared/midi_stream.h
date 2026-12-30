/* Bounded MIDI byte-stream parser. One instance per transport. Realtime bytes
 * may occur between data bytes; SysEx/system-common cancel running status. */
#ifndef SYNTH_MIDI_STREAM_H
#define SYNTH_MIDI_STREAM_H
#include <stdint.h>
typedef void (*synth_midi_message)(void *, uint8_t, uint8_t, uint8_t);
typedef struct {
  uint8_t status, data[2], used, needed;
} synth_midi_stream;
static inline void synth_midi_byte(synth_midi_stream *p, uint8_t b, void *ctx,
                                   synth_midi_message emit) {
  if (b >= 0xf8) {
    if (b == 0xff) {
      p->status = p->used = p->needed = 0;
      emit(ctx, b, 0, 0);
    }
    return;
  }
  if (b & 0x80) {
    p->used = 0;
    if (b >= 0xf0) {
      p->status = p->needed = 0;
      return;
    }
    p->status = b;
    p->needed = ((b & 0xe0) == 0xc0) ? 1 : 2;
    return;
  }
  if (!p->status)
    return;
  p->data[p->used++] = b;
  if (p->used == p->needed) {
    emit(ctx, p->status, p->data[0], p->needed == 2 ? p->data[1] : 0);
    p->used = 0;
  }
}
#endif
