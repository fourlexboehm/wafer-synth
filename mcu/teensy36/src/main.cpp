// Teensy hardware adapter for the shared MCU firmware.
#include <Arduino.h>
#include <SPI.h>
#include "../../synth_firmware.h"

namespace {
constexpr uint8_t CS_PIN=10, CLOCK_PIN=3, RESET_PIN=9;
constexpr uint32_t SYNTH_CLOCK_HZ=10000000, SPI_HZ=5000000;
static_assert(F_BUS%SYNTH_CLOCK_HZ==0,"an exact 10 MHz clock needs F_BUS to be a multiple of 10 MHz");
synth_firmware *firmware=nullptr;
bool transfer(void *, const uint8_t tx[8], uint8_t rx[8]) {
    SPI.beginTransaction(SPISettings(SPI_HZ,MSBFIRST,SPI_MODE0));
    digitalWrite(CS_PIN,LOW);
    for(unsigned i=0;i<8;i++) rx[i]=SPI.transfer(tx[i]);
    digitalWrite(CS_PIN,HIGH);
    delayMicroseconds(1); // Exceeds the synth's 400 ns minimum CS-high gap.
    SPI.endTransaction();
    // SPI has no acknowledgement; discovery/readback detects connection errors.
    return true;
}

uint32_t now(void *) { return millis(); }
void wait_us(void *,uint32_t us) { delayMicroseconds(us); }
void print(void *,const char *message) { Serial.println(message); }
void control_change(uint8_t channel,uint8_t control,uint8_t value) {
    synth_firmware_cc(firmware,channel,control,value);
}
void note_on(uint8_t channel,uint8_t note,uint8_t velocity) {
    synth_firmware_note_on(firmware,channel,note,velocity);
}
void note_off(uint8_t channel,uint8_t note,uint8_t velocity) {
    synth_firmware_note_off(firmware,channel,note,velocity);
}
void initialize() { synth_firmware_start(firmware); }
}

void setup() {
    digitalWrite(RESET_PIN,LOW);pinMode(RESET_PIN,OUTPUT);
    digitalWrite(CS_PIN,HIGH);pinMode(CS_PIN,OUTPUT);
    analogWriteFrequency(CLOCK_PIN,SYNTH_CLOCK_HZ);
    analogWrite(CLOCK_PIN,128);
    delayMicroseconds(10);
    digitalWrite(RESET_PIN,HIGH);
    SPI.begin();Serial.begin(115200);
    const synth_firmware_hal hal={nullptr,transfer,now,wait_us,print,SYNTH_CLOCK_HZ};
    firmware=synth_firmware_create(&hal);
    if(!firmware) { Serial.println("ERR MCU firmware allocation");return; }
    usbMIDI.setHandleControlChange(control_change);
    usbMIDI.setHandleNoteOn(note_on);usbMIDI.setHandleNoteOff(note_off);
    initialize();
}

void loop() {
    if(!firmware) return;
    synth_firmware_tick(firmware);
    for(unsigned budget=0;budget<16 && usbMIDI.read();budget++) {}
}
