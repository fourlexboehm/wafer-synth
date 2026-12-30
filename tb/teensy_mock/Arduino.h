#pragma once
#include <stdint.h>
#include <string>
#include <deque>
#define HIGH 1
#define LOW 0
#define OUTPUT 1
#define LED_BUILTIN 13
#define F_BUS 60000000
extern uint32_t mock_ms;
extern unsigned mock_led;
extern unsigned mock_pin[64];
extern uint32_t mock_pwm_hz[64], mock_pwm_value[64];
extern uint32_t mock_pwm_hz_at_high[64]; // PWM frequency of the clock pin when a pin last went high
extern unsigned mock_clock_pin;
inline uint32_t millis() { return mock_ms; }
inline void pinMode(unsigned, unsigned) {}
inline void digitalWrite(unsigned pin, unsigned value) {
    if(pin==LED_BUILTIN) mock_led=value;
    if(value && !mock_pin[pin]) mock_pwm_hz_at_high[pin]=mock_pwm_hz[mock_clock_pin];
    mock_pin[pin]=value;
}
inline void analogWriteFrequency(unsigned pin, float hz) { mock_pwm_hz[pin]=static_cast<uint32_t>(hz); }
inline void analogWrite(unsigned pin, unsigned value) { mock_pwm_value[pin]=value; }
inline void delayMicroseconds(unsigned) {}
struct MockSerial {
    std::string log;
    void begin(unsigned) {}
    void println(const char *message) { log+=message;log+='\n'; }
};
struct MockMidi {
    struct CC { uint8_t channel, control, value; uint8_t type=0; };
    std::deque<CC> events;
    void (*handler)(uint8_t,uint8_t,uint8_t)=nullptr;
    void (*on)(uint8_t,uint8_t,uint8_t)=nullptr;
    void (*off)(uint8_t,uint8_t,uint8_t)=nullptr;
    void setHandleControlChange(void (*callback)(uint8_t,uint8_t,uint8_t)) { handler=callback; }
    void setHandleNoteOn(void (*callback)(uint8_t,uint8_t,uint8_t)) { on=callback; }
    void setHandleNoteOff(void (*callback)(uint8_t,uint8_t,uint8_t)) { off=callback; }
    bool read() {
        if(events.empty()) return false;
        CC event=events.front();events.pop_front();
        auto callback=event.type==1 ? on:event.type==2 ? off:handler;
        if(callback) callback(event.channel,event.control,event.value);
        return true;
    }
};
extern MockSerial Serial;
extern MockMidi usbMIDI;
