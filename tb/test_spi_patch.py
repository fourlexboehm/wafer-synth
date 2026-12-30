import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from host.spi_patch import (voice_patch, envelope_set, voice_sets, slope, frame, burst, FULL_Q12,
                             filter_resonance_word, filter_envelope)

class PatchTests(unittest.TestCase):
    def test_time_quantization(self):
        for ms in (0.01,1,5,100,10000):
            rate=slope(ms)
            actual=FULL_Q12/rate/100
            self.assertLessEqual(actual,ms)
            # Ceiling rate reduces time by at most one rate quantum.
            self.assertGreater(actual,FULL_Q12/(rate+1)/100)
        self.assertEqual(slope(0),0)
        for ms in (-1,float('nan'),float('inf'),0.001,200000):
            with self.assertRaises(ValueError):slope(ms)

    def test_patch_addresses(self):
        messages=voice_patch(5,waveform='pulse',resonance=1234,cutoff=900)
        self.assertEqual([m[1] for m in messages],[13,108,109,0])
        self.assertTrue(all(len(m)==8 and m[2:4]==b'\0\0' for m in messages))
        self.assertEqual([int.from_bytes(m[4:],'big') for m in messages],[900,2,1234,0])
        self.assertEqual(messages[-1],bytes.fromhex('0300000000000000'))
        with self.assertRaises(ValueError):voice_patch(6)
        with self.assertRaises(ValueError):voice_patch(0,waveform='unknown')
        with self.assertRaises(ValueError):voice_patch(0,filter_mode='notch')
        self.assertEqual(int.from_bytes(voice_patch(0,waveform='saw',filter_mode='highpass')[1][4:],'big'),0b1001)
        with self.assertRaises(ValueError):frame(3,1)

    def test_envelope_sets(self):
        messages=envelope_set(1,amp=dict(sustain=2048,decay_ms=100),filter=dict(attack_ms=0,sustain=4095))
        self.assertEqual([m[1] for m in messages],list(range(8,16)))
        self.assertTrue(all(m[0]==2 and m[2]==2 and m[3]==0 for m in messages))
        words=[int.from_bytes(m[4:],'big') for m in messages]
        self.assertEqual(words[0],slope(5))
        self.assertAlmostEqual(((4095-2048)<<12)/words[1]/100,100,delta=0.2)
        self.assertEqual(words[2:4],[2048,slope(10)])
        self.assertEqual(words[4:8],[0,0,4095,slope(10)])  # decay to full sustain is immediate
        self.assertEqual([m[1] for m in envelope_set(0,filter={})],[4,5,6,7])
        self.assertEqual(envelope_set(0),[])
        for args,kwargs in (((2,),{}),((0,),dict(amp=dict(sustain=4096)))):
            with self.assertRaises(ValueError):envelope_set(*args,**kwargs)
        self.assertEqual(voice_sets(0b101010),[bytes.fromhex('021002000000002a')])
        for mask in (-1,64,True,1.0):
            with self.assertRaises(ValueError):voice_sets(mask)

    def test_filter_amount_page(self):
        messages=filter_envelope(5,amount=-2048)
        self.assertEqual(messages,[bytes.fromhex('022c010000001800')])
        self.assertEqual(frame(1,0x180),bytes.fromhex('0180010000000000'))
        for kwargs in (dict(voice=6,amount=0),dict(voice=0,amount=4096),dict(voice=0,amount=-4097),dict(voice=0,amount=1.5)):
            with self.assertRaises(ValueError):filter_envelope(kwargs.pop('voice'),**kwargs)
        with self.assertRaises(ValueError):frame(2,0x10000)

    def test_burst_frames(self):
        self.assertEqual(burst(4,8,[1,2]),bytes.fromhex('04080000'+'00000001'+'00000002'))
        self.assertEqual(burst(2,0x100,[7])[:4],bytes.fromhex('02000100'))
        # A one-word write burst is the original 64-bit frame.
        self.assertEqual(burst(2,8,[650]),frame(2,8,650))
        for args in ((3,0,[0]),(2,8,[]),(2,0xffff,[1,2]),(2,8,[1<<32])):
            with self.assertRaises(ValueError):burst(*args)

    def test_filter_resonance_mapping(self):
        self.assertEqual(filter_resonance_word(0),0)
        self.assertEqual(filter_resonance_word(.6),702)
        self.assertEqual(filter_resonance_word(2.5),2926)
        self.assertEqual(filter_resonance_word(3.5),4095)
        for ratio in (-.1,3.6,float('nan'),True,'1'):
            with self.assertRaises(ValueError):filter_resonance_word(ratio)

if __name__=='__main__':unittest.main()
