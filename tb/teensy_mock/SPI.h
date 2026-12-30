#pragma once
#include <stdint.h>
#include <cassert>
#define MSBFIRST 1
#define SPI_MODE0 0
struct SPISettings {
    SPISettings(unsigned frequency, unsigned order, unsigned mode) {
        assert(frequency==5000000 && order==MSBFIRST && mode==SPI_MODE0);
    }
};
struct MockSpi {
    uint32_t registers[1024]={};
    uint8_t tx[8]={};
    unsigned offset=0, writes=0;
    unsigned commits=0;
    uint32_t active[1024]={};
    void begin() {}
    void beginTransaction(SPISettings) { offset=0; }
    void endTransaction() { assert(offset==8); }
    uint8_t transfer(uint8_t byte) {
        unsigned i=offset++;
        assert(i<8);
        tx[i]=byte;
        if(i<4) return 0;
        unsigned address=tx[1]+256u*tx[2];
        assert(address<1024 && tx[3]==0);
        if(tx[0]==1) return static_cast<uint8_t>(registers[address]>>(24-8*(i-4)));
        assert(tx[0]==2 || tx[0]==3);
        if(i==7) {
            uint32_t data=(uint32_t(tx[4])<<24)|(uint32_t(tx[5])<<16)|
                          (uint32_t(tx[6])<<8)|tx[7];
            if(tx[0]==3) {
                assert(address==0 && data==0);
                for(unsigned a=0;a<1024;a++) active[a]=registers[a];
                commits++;
            } else {
                registers[address]=data;
                writes++;
            }
        }
        return 0;
    }
};
extern MockSpi SPI;
