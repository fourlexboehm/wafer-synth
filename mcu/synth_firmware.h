/* MCU firmware ABI. One instance per synth; all calls serialized by the HAL.
 * The same implementation drives embedded hardware and the software twin.
 */
#ifndef WAFER_SYNTH_FIRMWARE_H
#define WAFER_SYNTH_FIRMWARE_H
#include <stdbool.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
typedef struct synth_firmware synth_firmware;
typedef struct {
  void *context;
  bool (*transfer)(void *, const uint8_t tx[8], uint8_t rx[8]);
  uint32_t (*millis)(void *);
  void (*delay_us)(void *, uint32_t);
  void (*log)(void *, const char *); /* optional */
  uint32_t clock_hz; /* actual synth reference, not CPU or SPI rate */
} synth_firmware_hal;
synth_firmware *synth_firmware_create(const synth_firmware_hal *hal);
void synth_firmware_destroy(synth_firmware *fw);
void synth_firmware_start(synth_firmware *fw);
void synth_firmware_tick(synth_firmware *fw);
void synth_firmware_note_on(synth_firmware *fw, uint8_t channel, uint8_t note,
                            uint8_t velocity);
void synth_firmware_note_off(synth_firmware *fw, uint8_t channel, uint8_t note,
                             uint8_t velocity);
void synth_firmware_cc(synth_firmware *fw, uint8_t channel, uint8_t control,
                       uint8_t value);
void synth_firmware_midi_byte(synth_firmware *fw, uint8_t byte);
bool synth_firmware_ready(const synth_firmware *fw);
uint16_t synth_firmware_calibrated(const synth_firmware *fw, uint8_t voice,
                                   uint8_t note);
#ifdef __cplusplus
}
#endif
#endif
