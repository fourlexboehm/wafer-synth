#include "../mcu/synth_smoothing.h"
#include <assert.h>
#include <limits.h>
#include <stdio.h>

typedef struct {
    uint32_t registers[1024];
    unsigned writes;
    bool fail;
} mock;

static bool transfer(void *context, const uint8_t tx[8], uint8_t rx[8]) {
    mock *m=context;
    if(m->fail) return false;
    uint16_t address=(uint16_t)(tx[1]|((uint16_t)tx[2]<<8));
    assert(address<1024 && tx[3]==0);
    uint32_t value;
    if(tx[0]==SYNTH_READ) value=m->registers[address];
    else {
        assert(tx[0]==SYNTH_WRITE); /* Never commits unrelated staged settings. */
        value=((uint32_t)tx[4]<<24)|((uint32_t)tx[5]<<16)|((uint32_t)tx[6]<<8)|tx[7];
        m->registers[address]=value;
        m->writes++;
    }
    for(unsigned i=0;i<4;i++) { rx[i]=0;rx[4+i]=(uint8_t)(value>>(24-8*i)); }
    return true;
}

int main(void) {
    mock m={0};
    synth_spi spi={transfer,&m};
    synth_smoother s;
    assert(!synth_smooth_init(&s,&spi,0,SYNTH_SMOOTH_AMP_SUSTAIN));
    m.registers[243]=15;
    assert(!synth_smooth_init(&s,&spi,0,SYNTH_SMOOTH_AMP_SUSTAIN));
    m.registers[241]=1;
    assert(!synth_smooth_init(&s,&spi,6,SYNTH_SMOOTH_AMP_SUSTAIN));
    assert(!synth_smooth_init(&s,&spi,0,SYNTH_SMOOTH_FIELD_COUNT));
    assert(!synth_smooth_init(&s,&spi,0,SYNTH_SMOOTH_RESONANCE));
    m.registers[243]=31; /* Sustain lives in the shared sets (bit5). */
    assert(!synth_smooth_init(&s,&spi,0,SYNTH_SMOOTH_AMP_SUSTAIN));
    assert(!synth_smooth_init(&s,&spi,0,SYNTH_SMOOTH_FILTER_SUSTAIN));
    assert(synth_smooth_init(&s,&spi,0,SYNTH_SMOOTH_FILTER_AMOUNT));
    m.registers[243]=63;
    assert(!synth_smooth_init(&s,&spi,2,SYNTH_SMOOTH_AMP_SUSTAIN));
    assert(!synth_smooth_init(&s,&spi,2,SYNTH_SMOOTH_FILTER_SUSTAIN));
    assert(!synth_smooth_init(&s,&spi,6,SYNTH_SMOOTH_FILTER_AMOUNT));
    for(unsigned field=0;field<SYNTH_SMOOTH_FIELD_COUNT;field++) {
        /* Sustain targets are sets A/B; amount and resonance are voices. */
        for(unsigned target=0;target<(field<2 ? 2u:6u);target++) {
            uint16_t address=(uint16_t)(field==3 ? 69+8*target :
                field==2 ? 260+8*target:512+8*target+(field==0 ? 2:6));
            m.registers[address]=field==2 ? 0x1000:0;
            assert(synth_smooth_init(&s,&spi,(uint8_t)target,(synth_smooth_field)field));
            assert(s.address==address && s.current==(field==2 ? -4096:0));
            assert(s.duration_ms==10);
            assert(!synth_smooth_target(&s,4096,10));
            assert(!synth_smooth_target(&s,field==2 ? -4097:-1,10));
            assert(synth_smooth_target(&s,4095,SYNTH_SMOOTH_DEFAULT_MS));
            int32_t previous=s.current;
            for(unsigned ms=1;ms<=10;ms++) {
                assert(synth_smooth_tick(&s,&spi,1));
                assert(s.current>previous && s.current<=4095);
                assert(s.current==(field==2 ? -4096:0)+(int32_t)((field==2 ? 8191:4095)*ms/10));
                previous=s.current;
            }
            assert(m.registers[address]==4095);
            unsigned writes=m.writes;
            assert(synth_smooth_tick(&s,&spi,1) && m.writes==writes);
        }
    }
    assert(synth_smooth_init(&s,&spi,5,SYNTH_SMOOTH_FILTER_AMOUNT));
    assert(synth_smooth_target(&s,-4096,10));
    assert(synth_smooth_tick(&s,&spi,3) && s.current==1638);
    assert(synth_smooth_target(&s,-100,20)); /* Retarget without a jump. */
    assert(s.current==1638 && s.start==1638);
    m.fail=true;
    assert(!synth_smooth_tick(&s,&spi,5));
    assert(s.current==1638 && s.elapsed_ms==0);
    m.fail=false;
    assert(synth_smooth_tick(&s,&spi,5) && s.current==1204);
    assert(synth_smooth_tick(&s,&spi,UINT32_MAX) && s.current==-100);
    assert(m.registers[s.address]==(8192u-100));
    assert(synth_smooth_target(&s,-4096,0));
    assert(synth_smooth_tick(&s,&spi,0) && s.current==-4096);
    assert(m.registers[s.address]==4096);
    assert(synth_smooth_target(&s,4095,UINT32_MAX));
    assert(synth_smooth_tick(&s,&spi,UINT32_MAX) && s.current==4095);
    assert(synth_smooth_target(&s,4094,10));
    unsigned writes=m.writes;
    assert(synth_smooth_tick(&s,&spi,9) && s.current==4095 && m.writes==writes);
    assert(synth_smooth_tick(&s,&spi,1) && s.current==4094);
    m.fail=true;
    assert(!synth_smooth_init(&s,&spi,0,SYNTH_SMOOTH_AMP_SUSTAIN));
    puts("PASS: live envelope smoothing, both sets, all voices, retargeting, timing and transport failure");
    return 0;
}
