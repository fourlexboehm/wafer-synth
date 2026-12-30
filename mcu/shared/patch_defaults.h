#ifndef SYNTH_PATCH_DEFAULTS_H
#define SYNTH_PATCH_DEFAULTS_H
/* Same initial envelope patch for silicon RTL and discrete software envelopes.
 */
enum {
  SYNTH_PATCH_ATTACK_MS = 12,
  SYNTH_PATCH_DECAY_MS = 80,
  SYNTH_PATCH_RELEASE_MS = 120,
  SYNTH_PATCH_SUSTAIN = 3071
};
#endif
