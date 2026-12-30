/* Portable MCU protocol driver. Supply a real SPI HAL or simulator bridge.
 * Serialize writes and COMMIT with all patch/tuning callers.
 * Capability bit3: envelope set and filter amount writes are live, not staged.
 * Capability bit4: waveform/filter mode and resonance writes are live.
 * Capability bit5: voices share envelope sets A/B on page 2.
 */
#ifndef WAFER_SYNTH_SPI_H
#define WAFER_SYNTH_SPI_H
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>

typedef bool (*synth_transfer_fn)(void *context, const uint8_t tx[8], uint8_t rx[8]);
/* Commands. A frame is a 4-byte header then 4-byte words at consecutive
 * addresses; SYNTH_WRITE_COMMIT commits when CS rises after the last word. */
enum { SYNTH_READ=1, SYNTH_WRITE=2, SYNTH_COMMIT=3, SYNTH_WRITE_COMMIT=4 };
typedef struct { synth_transfer_fn transfer; void *context; } synth_spi;

/* Register address = page<<8 | index; page 1 holds the per-voice filter
 * amounts, page 2 the shared envelope sets and the voice-to-set mask. */
#define SYNTH_FILTER_PAGE 0x100u
#define SYNTH_ENVELOPE_PAGE 0x200u
#define SYNTH_VOICE_SETS 0x210u
static inline bool synth_transaction(synth_spi *spi, uint8_t command,
                                    uint16_t address, uint32_t data, uint32_t *response) {
    uint8_t tx[8] = {command,(uint8_t)address,(uint8_t)(address>>8),0,
                    (uint8_t)(data>>24),(uint8_t)(data>>16),
                    (uint8_t)(data>>8),(uint8_t)data};
    uint8_t rx[8] = {0};
    if (!spi->transfer(spi->context,tx,rx)) return false;
    if (response) *response=((uint32_t)rx[4]<<24)|((uint32_t)rx[5]<<16)|
                            ((uint32_t)rx[6]<<8)|rx[7];
    return true;
}
/* Build a burst into buf (4 + 4*count bytes); send it under one CS. */
static inline size_t synth_burst(uint8_t *buf,uint8_t command,uint16_t address,
                                 const uint32_t *words,size_t count) {
    buf[0]=command; buf[1]=(uint8_t)address; buf[2]=(uint8_t)(address>>8); buf[3]=0;
    for(size_t i=0;i<count;i++) for(int b=0;b<4;b++)
        buf[4+4*i+b]=(uint8_t)(words[i]>>(24-8*b));
    return 4+4*count;
}
/* Historical name: live addresses (capability bits 3/4) do not wait for COMMIT. */
static inline bool synth_stage(synth_spi *spi,uint16_t address,uint32_t data) {
    return synth_transaction(spi,2,address,data,NULL);
}
static inline bool synth_commit(synth_spi *spi) {
    return synth_transaction(spi,3,0,0,NULL);
}
static inline bool synth_read(synth_spi *spi,uint16_t address,uint32_t *response) {
    return response && synth_transaction(spi,1,address,0,response);
}
static inline bool synth_raw_pitch(synth_spi *spi,uint8_t voice,uint8_t octave,uint16_t fine) {
    if(voice>=6 || octave>=8 || fine>4095) return false;
    return synth_stage(spi,(uint8_t)(70+8*voice),0x8000u|((uint32_t)octave<<12)|fine);
}
static inline bool synth_request_measurement(synth_spi *spi,uint8_t voice,uint8_t phase) {
    if(voice>=6 || phase>1) return false;
    return synth_stage(spi,(uint8_t)(71+8*voice),1u|((uint32_t)phase<<1));
}
/* Envelope set 0 (A) or 1 (B): fields 0-3 amp attack, decay, sustain, release;
 * 4-7 the filter envelope. Rates are 24-bit Q12, sustain 12-bit. Live. */
static inline bool synth_envelope_set(synth_spi *spi,uint8_t set,uint8_t field,uint32_t value) {
    if(set>1 || field>7 || value>((field&3)==2 ? 0xfffu:0xffffffu)) return false;
    return synth_stage(spi,(uint16_t)(SYNTH_ENVELOPE_PAGE+8u*set+field),value);
}
/* Bit v = 1 puts voice v's amp and filter envelopes on set B. Live. */
static inline bool synth_voice_sets(synth_spi *spi,uint8_t mask) {
    if(mask>63) return false;
    return synth_stage(spi,SYNTH_VOICE_SETS,mask);
}
/* Signed filter-envelope amount, -4096..4095: cutoff += amount*level/4096. */
static inline bool synth_filter_envelope(synth_spi *spi,uint8_t voice,int32_t amount) {
    if(voice>=6 || amount< -4096 || amount>4095) return false;
    return synth_stage(spi,(uint16_t)(SYNTH_FILTER_PAGE+8u*voice+4u),(uint32_t)amount&0x1fffu);
}
static inline bool synth_measurement_ticks(uint32_t response,uint8_t phase,uint32_t *ticks) {
    if(!ticks || phase>1 || (response>>28)!=((uint32_t)8|phase) || !(response&0xffffffu)) return false;
    *ticks=response&0xffffffu;
    return true;
}
static inline uint32_t synth_rate_ms(uint32_t milliseconds,uint16_t distance) {
    if(!milliseconds || !distance) return 0;
    uint64_t denominator=(uint64_t)milliseconds*100;
    return (uint32_t)(((uint64_t)distance*4096+denominator-1)/denominator);
}
#endif
