#include "tusb.h"
#include <string.h>
// TinyUSB example VID/PID for local prototype development, not a production ID.
static const tusb_desc_device_t device = {.bLength = sizeof(tusb_desc_device_t),
                                          .bDescriptorType = TUSB_DESC_DEVICE,
                                          .bcdUSB = 0x0200,
                                          .bMaxPacketSize0 = 64,
                                          .idVendor = 0xcafe,
                                          .idProduct = 0x4010,
                                          .bcdDevice = 0x0100,
                                          .iManufacturer = 1,
                                          .iProduct = 2,
                                          .iSerialNumber = 0,
                                          .bNumConfigurations = 1};
uint8_t const *tud_descriptor_device_cb(void) {
  return (uint8_t const *)&device;
}
enum { ITF_AUDIO, ITF_MIDI, ITF_COUNT };
static const uint8_t configuration[] = {
    TUD_CONFIG_DESCRIPTOR(1, ITF_COUNT, 0,
                          TUD_CONFIG_DESC_LEN + TUD_MIDI_DESC_LEN,
                          TUSB_DESC_CONFIG_ATT_SELF_POWERED, 0),
    TUD_MIDI_DESCRIPTOR(ITF_AUDIO, 0, 0x01, 0x81, 64)};
uint8_t const *tud_descriptor_configuration_cb(uint8_t index) {
  (void)index;
  return configuration;
}
uint16_t const *tud_descriptor_string_cb(uint8_t index, uint16_t langid) {
  (void)langid;
  static uint16_t str[32];
  if (index == 0) {
    str[0] = (TUSB_DESC_STRING << 8) | 4;
    str[1] = 0x0409;
    return str;
  }
  const char *s = index == 1   ? "Wafer Synth"
                  : index == 2 ? "SSI Eurorack prototype"
                               : 0;
  if (!s)
    return 0;
  unsigned n = strlen(s);
  if (n > 31)
    n = 31;
  for (unsigned i = 0; i < n; i++)
    str[i + 1] = (uint8_t)s[i];
  str[0] = (uint16_t)((TUSB_DESC_STRING << 8) | (2 * n + 2));
  return str;
}
