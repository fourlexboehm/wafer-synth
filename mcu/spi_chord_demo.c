/* Native-host build of an MCU-style SPI chord program. The recorder HAL writes
 * exact transactions; no oscillator/filter/audio computation happens here.
 * Replace record_transfer and scheduling with your MCU SPI/timer HAL.
 * This write-only example is not a closed-loop tuning firmware demonstration.
 */
#include "synth_spi.h"
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>

typedef struct { uint64_t time_ns; } recorder;
static bool record_transfer(void *context,const uint8_t tx[8],uint8_t rx[8]) {
    recorder *state=context;
    if(tx[0]==1) return false; /* Recorded command tape has no live read response. */
    printf("%" PRIu64 " ",state->time_ns);
    for(int i=0;i<8;i++) { printf("%02x",tx[i]);rx[i]=0; }
    putchar('\n');state->time_ns+=110000;
    return !ferror(stdout);
}
static bool wait_until(recorder *state,uint64_t time_ns) {
    if(state->time_ns>time_ns) return false;
    state->time_ns=time_ns;return true;
}
int main(int argc,char **argv) {
    if(argc!=6) { fputs("attack_ms decay_ms release_ms gate_on_ms gate_off_ms required\n",stderr);return 2; }
    uint32_t values[5];
    for(int i=0;i<5;i++) {
        char *end=NULL;unsigned long value=strtoul(argv[i+1],&end,10);
        if(!end || *end || value>10000) return 2;
        values[i]=(uint32_t)value;
    }
    recorder state={1000};synth_spi spi={record_transfer,&state};
    /* Voice 2's saw runs an octave above its VCO: C4 is VCO octave 2. */
    const uint8_t octave[6]={2,2,2,3,3,4},waveform[6]={0,0,1,0,2,0};
    const uint16_t fine[6]={0,2041,0,1065,2041,0};
    const uint32_t amp[4]={synth_rate_ms(values[0],4095),synth_rate_ms(values[1],1024),
                           3071,synth_rate_ms(values[2],4095)};
    for(uint8_t field=0;field<4;field++)
        if(!synth_envelope_set(&spi,0,field,amp[field])) return 1;
    if(!synth_voice_sets(&spi,0)) return 1; /* every voice on set A */
    for(uint8_t voice=0;voice<6;voice++) {
        if(!synth_stage(&spi,(uint8_t)(8+voice),650) ||
           !synth_stage(&spi,(uint8_t)(68+8*voice),waveform[voice]) ||
           !synth_stage(&spi,(uint8_t)(69+8*voice),702) || /* resonance ratio .6 */
           !synth_raw_pitch(&spi,voice,octave[voice],fine[voice])) return 1;
    }
    if(!synth_stage(&spi,16,0) || !synth_stage(&spi,17,4095) || !synth_commit(&spi)) return 1;
    if(state.time_ns>=12000000) return 1;
    for(int stage=0;stage<2;stage++) {
        uint64_t due=12000000+(uint64_t)values[3+stage]*1000000;
        if(!wait_until(&state,due) || !synth_stage(&spi,16,stage==0 ? 63:0) || !synth_commit(&spi)) return 1;
    }
    return 0;
}
