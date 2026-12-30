/* Nonblocking ramps for live envelope controls. Serialize with all SPI writers. */
#ifndef WAFER_SYNTH_SMOOTHING_H
#define WAFER_SYNTH_SMOOTHING_H
#include "synth_spi.h"

#define SYNTH_SMOOTH_DEFAULT_MS 10u
typedef enum {
    SYNTH_SMOOTH_AMP_SUSTAIN,
    SYNTH_SMOOTH_FILTER_SUSTAIN,
    SYNTH_SMOOTH_FILTER_AMOUNT,
    SYNTH_SMOOTH_RESONANCE,
    SYNTH_SMOOTH_FIELD_COUNT
} synth_smooth_field;

typedef struct {
    uint16_t address;
    int32_t current, start, target;
    uint32_t elapsed_ms, duration_ms;
} synth_smoother;

static inline bool synth_smooth_is_amount(uint16_t address) {
    return (address>>8)==1 && (address&7u)==4;
}

/* Initialize from hardware, including signed amount. Sustain fields belong to
 * envelope set `target` (0 = A, 1 = B); amount and resonance to voice `target`.
 * Requires live envelopes/timbre and shared sets. On failure the caller must
 * not use this smoother until init succeeds. */
static inline bool synth_smooth_init(synth_smoother *s, synth_spi *spi,
                                     uint8_t target, synth_smooth_field field) {
    bool sustain=field==SYNTH_SMOOTH_AMP_SUSTAIN || field==SYNTH_SMOOTH_FILTER_SUSTAIN;
    if(field<SYNTH_SMOOTH_AMP_SUSTAIN || field>=SYNTH_SMOOTH_FIELD_COUNT || target>=(sustain ? 2:6))
        return false;
    uint16_t address=(uint16_t)(field==SYNTH_SMOOTH_RESONANCE ? 69u+8u*target :
        field==SYNTH_SMOOTH_FILTER_AMOUNT ? SYNTH_FILTER_PAGE+8u*target+4u :
        SYNTH_ENVELOPE_PAGE+8u*target+(field==SYNTH_SMOOTH_AMP_SUSTAIN ? 2u:6u));
    uint32_t capabilities, host, value;
    uint32_t required=field==SYNTH_SMOOTH_RESONANCE ? 16u:sustain ? 40u:8u;
    if(!synth_read(spi,243,&capabilities) || (capabilities&required)!=required ||
       !synth_read(spi,241,&host) || host!=1 ||
       !synth_read(spi,address,&value)) return false;
    int32_t current=(int32_t)(value&0xfffu);
    if(field==SYNTH_SMOOTH_FILTER_AMOUNT) {
        current=(int32_t)(value&0x1fffu);
        if(current>=4096) current-=8192;
    }
    synth_smoother initial={address,current,current,current,0,SYNTH_SMOOTH_DEFAULT_MS};
    *s=initial;
    return true;
}

/* Retarget from the last successfully written value. Zero duration applies on
 * the next tick. Use SYNTH_SMOOTH_DEFAULT_MS for the normal 10 ms transition. */
static inline bool synth_smooth_target(synth_smoother *s, int32_t target,
                                       uint32_t duration_ms) {
    bool amount=synth_smooth_is_amount(s->address);
    if(target<(amount ? -4096:0) || target>4095) return false;
    s->start=s->current;
    s->target=target;
    s->elapsed_ms=0;
    s->duration_ms=duration_ms;
    return true;
}

/* Call about every 1 ms with elapsed time, including scheduler jitter.
 * No COMMIT is issued. A failed transfer leaves progress unchanged; propagate
 * false to the application. Reinitialize after chip reset or external writes. */
static inline bool synth_smooth_tick(synth_smoother *s, synth_spi *spi,
                                     uint32_t elapsed_ms) {
    if(s->current==s->target) return true;
    uint32_t remaining=s->duration_ms-s->elapsed_ms;
    uint32_t elapsed=elapsed_ms>=remaining ? s->duration_ms:s->elapsed_ms+elapsed_ms;
    int32_t next=s->duration_ms==0 ? s->target :
        s->start+(int32_t)(((int64_t)s->target-s->start)*elapsed/s->duration_ms);
    uint32_t mask=synth_smooth_is_amount(s->address) ? 0x1fffu:0xfffu;
    if(next!=s->current && !synth_stage(spi,s->address,(uint32_t)next&mask)) return false;
    s->current=next;
    s->elapsed_ms=elapsed;
    return true;
}
#endif
