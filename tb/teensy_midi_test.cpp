#include "teensy_mock/Arduino.h"
#include "teensy_mock/SPI.h"
#include <cstdio>
uint32_t mock_ms=0;
unsigned mock_led=0;
unsigned mock_pin[64]={};
uint32_t mock_pwm_hz[64]={}, mock_pwm_value[64]={}, mock_pwm_hz_at_high[64]={};
unsigned mock_clock_pin=3;
MockSerial Serial;
MockMidi usbMIDI;
MockSpi SPI;
#include "../mcu/synth_firmware.cpp"
#include "../mcu/teensy36/src/main.cpp"

static void cc(uint8_t channel, uint8_t control, uint8_t value) {
    usbMIDI.events.push_back({channel,control,value});
    loop();
}

int main() {
    setup();
    auto &ready=firmware->ready;
    auto &notes=firmware->notes;
    auto &tuning=firmware->tuning;
    auto &duration_ms=firmware->duration_ms;
    // The synth clock runs before reset is released.
    assert(CLOCK_PIN==mock_clock_pin && mock_pwm_hz[CLOCK_PIN]==10000000 && mock_pwm_value[CLOCK_PIN]==128);
    assert(mock_pin[RESET_PIN]==HIGH && mock_pwm_hz_at_high[RESET_PIN]==10000000);
    assert(!ready);
    cc(1,70,127);
    assert(Serial.log.find("ERR CC ignored")!=std::string::npos);
    SPI.registers[240]=0x57530500;
    SPI.registers[241]=1;
    SPI.registers[243]=31; // No shared envelope sets.
    mock_ms=1000;loop();
    assert(!ready);
    SPI.registers[243]=63;
    SPI.registers[0x210]=0x3f;
    mock_ms=2000;loop();
    assert(ready);
    assert(SPI.registers[0x210]==0 && SPI.active[16]==0);
    assert(SPI.active[8]==650 && SPI.registers[0x202]==3071);
    cc(1,22,0);cc(1,70,0);mock_ms++;loop();cc(1,22,10);
    unsigned baseline=SPI.writes;
    unsigned commits=SPI.commits;
    cc(2,70,127);cc(1,99,127);
    mock_ms++;loop();
    assert(SPI.writes==baseline);
    cc(1,70,127);
    assert(SPI.writes==baseline && duration_ms==10);
    for(unsigned ms=1;ms<=10;ms++) {
        mock_ms++;loop();
        assert(SPI.registers[0x202]==4095*ms/10);
        assert(SPI.registers[0x20a]==0); // Set B untouched.
        cc(1,70,127); // Repeated CC must not restart the ramp.
    }
    assert(SPI.writes==baseline+10);
    cc(1,22,0);cc(1,20,127);cc(1,21,0);
    mock_ms++;loop();
    assert(SPI.registers[0x206]==4095);
    for(unsigned v=0;v<6;v++) assert(SPI.registers[260+8*v]==4096); // -4096
    cc(1,21,64);mock_ms++;loop();
    for(unsigned v=0;v<6;v++) assert(SPI.registers[260+8*v]==0);
    cc(1,21,127);mock_ms++;loop();
    for(unsigned v=0;v<6;v++) assert(SPI.registers[260+8*v]==4095);
    cc(1,22,10);cc(1,71,127);
    for(unsigned ms=1;ms<=10;ms++) {
        mock_ms++;loop();
        for(unsigned v=0;v<6;v++) assert(SPI.registers[69+8*v]==4095*ms/10);
    }
    cc(1,22,20);cc(1,70,0);
    mock_ms+=5;loop();
    assert(SPI.registers[0x202]==3072);
    cc(1,70,64); // Retarget without jumping.
    assert(SPI.registers[0x202]==3072);
    mock_ms+=20;loop();
    assert(SPI.registers[0x202]==2064);
    mock_ms=UINT32_MAX-4;loop();
    cc(1,22,10);cc(1,70,0);
    mock_ms+=10;loop();
    assert(SPI.registers[0x202]==0);
    for(unsigned i=0;i<32;i++) usbMIDI.events.push_back({2,70,0});
    loop();assert(usbMIDI.events.size()==16);
    loop();assert(usbMIDI.events.empty());
    assert(SPI.commits==commits); // CC smoothing never publishes staged state.
    auto midi=[](uint8_t type,uint8_t note,uint8_t velocity,uint8_t channel=1) {
        usbMIDI.events.push_back({channel,note,velocity,type});loop();
    };
    midi(1,69,100,2);assert(notes.gates==0);
    midi(1,23,100);assert(notes.gates==0); // Unsupported range.
    midi(1,69,100);assert(notes.gates==1 && SPI.active[16]==1);
    assert(SPI.active[70]==(0x8000u|3u<<12|2793u)); // A4 nominal guess.
    midi(2,69,0);assert(notes.gates==0);
    midi(1,60,100);midi(1,60,100); // Repeated notes own separate voices.
    assert(notes.gates==6);
    midi(2,60,0);assert(notes.gates==4);
    cc(1,64,127);midi(1,60,0);assert(notes.gates==4);
    cc(1,64,0);assert(notes.gates==0);
    synth_notes_reset(&notes);
    for(uint8_t n=60;n<66;n++) midi(1,n,100);
    assert(notes.gates==63);
    midi(1,72,100);assert(notes.voice[0].note==72); // Oldest voice stolen.
    midi(2,60,0);assert(notes.gates==63); // Stolen note's off cannot kill replacement.
    midi(1,72,0);assert(notes.gates==62); // Velocity-zero note off.
    midi(1,73,100);assert(notes.voice[0].note==73); // Prefer release tail.
    cc(1,123,0);assert(notes.gates==0);
    midi(1,69,100);cc(1,64,127);midi(2,69,0);
    uint32_t release=SPI.registers[0x203];
    cc(1,120,0);assert(notes.gates==0 && !notes.pedal && SPI.registers[0x203]==release);
    // Opt-in tuning: stale, BUSY and TIMEOUT responses are never cached.
    midi(1,69,100);cc(1,23,127);
    unsigned v=0;
    while(notes.voice[v].note!=69 || !(notes.gates&(1u<<v))) v++;
    auto poll=[&]() { for(unsigned i=0;i<6;i++) { mock_ms+=2;loop(); } };
    SPI.registers[176+v]=(uint32_t(8|(tuning[v].phase^1))<<28)|727273;
    poll();assert(tuning[v].waiting);
    SPI.registers[176+v]=(uint32_t(2|tuning[v].phase)<<28)|727273;
    poll();assert(tuning[v].waiting);
    for(unsigned confirmation=0;confirmation<2;confirmation++) {
        SPI.registers[176+v]=(uint32_t(8|tuning[v].phase)<<28)|727273;
        poll();
    }
    assert(!tuning[v].waiting && notes.calibrated[v][69-24]!=0);
    cc(1,23,0);cc(1,120,0);midi(1,69,100);cc(1,23,127);
    v=0;while(notes.voice[v].note!=69 || !(notes.gates&(1u<<v))) v++;
    SPI.registers[176+v]=(uint32_t(4|tuning[v].phase)<<28);
    poll();assert(!tuning[v].waiting);
    cc(1,23,0);cc(1,120,0);midi(1,69,100);cc(1,23,127);
    v=0;while(notes.voice[v].note!=69 || !(notes.gates&(1u<<v))) v++;
    SPI.registers[176+v]=uint32_t(2|tuning[v].phase)<<28;
    mock_ms+=3500;poll();assert(!tuning[v].waiting);
    cc(1,23,0);cc(1,120,0);synth_notes_reset(&notes);
    notes.calibrated[0][69-24]=0xbad1;
    midi(1,69,100);
    assert(notes.voice[0].fine==2769 && SPI.active[70]==0xbad1);
    cc(1,23,127);
    assert(notes.calibrated[0][69-24]==0); // Retuning invalidates old calibration.
    unsigned old_fine=notes.voice[0].fine;
    SPI.registers[176]=(uint32_t(8|tuning[0].phase)<<28)|800000; // 400 Hz, needs >64 codes.
    poll();
    assert(notes.voice[0].fine==old_fine+64 && tuning[0].waiting);
    assert((SPI.active[70]&4095)==notes.voice[0].fine);
    old_fine=notes.voice[0].fine;
    unsigned old_commits=SPI.commits;
    tuning[0].attempts=31;
    SPI.registers[176]=(uint32_t(8|tuning[0].phase)<<28)|800000;
    poll();assert(!tuning[0].waiting && SPI.commits==old_commits);
    assert(notes.voice[0].fine==old_fine); // Budget exhaustion never leaves staged pitch.
    cc(1,23,0);cc(1,120,0);synth_notes_reset(&notes);
    for(unsigned i=0;i<6;i++) midi(1,60,100);
    midi(1,60,100); // Steal/retrigger the oldest of seven identical notes.
    midi(2,60,0);assert(notes.gates==63); // Oldest stolen note's off is consumed.
    for(unsigned i=0;i<6;i++) midi(2,60,0);
    assert(notes.gates==0);
    synth_notes_reset(&notes);
    midi(1,24,100);assert(SPI.active[70]==0x8000);
    midi(1,120,100);assert(SPI.active[78]==0xffff);
    midi(1,121,100);assert(notes.gates==3);
    cc(1,64,127);cc(1,123,0);assert(notes.gates==3);
    cc(1,64,0);assert(notes.gates==0);
    synth_notes_reset(&notes);
    for(uint8_t byte : {0x90,60,100,0xf8,64,100}) synth_firmware_midi_byte(firmware,byte);
    assert(notes.gates==3);
    for(uint8_t byte : {0x80,60,0,64,0}) synth_firmware_midi_byte(firmware,byte);
    assert(notes.gates==0);
    SPI.registers[243]=15;initialize();
    assert(!ready);
    synth_firmware_destroy(firmware);firmware=nullptr;
    std::puts("PASS: shared MCU firmware/Teensy adapter: notes, six voices/stealing, sustain/panic, tuning freshness/cache/timeouts, CC ramps and clock/reset");
}
