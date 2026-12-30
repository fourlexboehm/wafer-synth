#pragma once
// Custom board: RP2354A, 2 MiB in-package flash, 12 MHz crystal, external 1.1
// V.
pico_board_cmake_set(PICO_PLATFORM, rp2350)
#define PICO_RP2350A 1
#define PICO_FLASH_SIZE_BYTES (2 * 1024 * 1024)
    pico_board_cmake_set_default(PICO_FLASH_SIZE_BYTES, (2 * 1024 * 1024))
#define XOSC_HZ 12000000
#define SYS_CLK_HZ 125000000
#define SYS_CLK_VREG_VOLTAGE_AUTO_ADJUST 0
#define PICO_BOOT_STAGE2_CHOOSE_GENERIC_03H 1
#define PICO_FLASH_SPI_CLKDIV 4
#define PICO_RP2350_A2_SUPPORTED 1
