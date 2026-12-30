import math
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from host.tuning import Measurement, SPIClient, correction, raw_pitch_word, tuning_frames, nominal_pitch

class TuningTests(unittest.TestCase):
    def test_nominal_host_pitch(self):
        self.assertEqual(nominal_pitch(69),(3,2793))
        self.assertEqual(nominal_pitch(24),(0,0))
        self.assertEqual(nominal_pitch(120),(7,4095))
        self.assertNotEqual(nominal_pitch(69.01),nominal_pitch(69))
        self.assertEqual(nominal_pitch(81,'saw'),nominal_pitch(69))
        with self.assertRaises(ValueError):nominal_pitch(24,'saw')
        for note in [23,121,float("nan")]:
            with self.assertRaises(ValueError):nominal_pitch(note)

    def test_direct_codes_and_frames(self):
        self.assertEqual(raw_pitch_word(3,2768),0xbad0)
        frames=tuning_frames(5,3,2768,1)
        self.assertEqual([m[1] for m in frames],[110,111,0])
        self.assertEqual(int.from_bytes(frames[0][4:],'big'),0xbad0)
        self.assertEqual(int.from_bytes(frames[1][4:],'big'),3)
        for octave,fine in [(8,0),(-1,1),(1,4096),(1,True)]:
            with self.assertRaises(ValueError):raw_pitch_word(octave,fine)

    def test_freshness_timeout_and_clock(self):
        ticks=round(32*10_000_000/440)
        result=Measurement.decode(0x91000000|ticks)
        self.assertAlmostEqual(result.frequency(10_000_000,1),440,delta=.001)
        with self.assertRaises(ValueError):result.frequency(10_000_000,0)
        with self.assertRaises(ValueError):result.frequency(float('nan'),1)
        for word in [0x30000000,0x90000000,0xb1001234]:
            with self.assertRaises(ValueError):Measurement.decode(word).frequency(10_000_000,1)
        with self.assertRaises(TimeoutError):Measurement.decode(0x50000000).frequency(10_000_000,1)

    def test_nominal_correction_and_thermal_drift(self):
        # Behavioural plant verifies firmware iteration; not a transistor result.
        target=440
        for thermal_gain in [.99,1,1.01]:
            fine=2700
            def hz(code):return target*(4096+code)/(4096+2769)*thermal_gain
            for _ in range(20):
                measured=hz(fine)
                updated=correction(fine,measured,target)
                self.assertLessEqual(abs(updated-fine),64)
                if updated==fine:break
                fine=updated
            self.assertLess(abs(1200*math.log2(hz(fine)/target)),.25)
        self.assertEqual(correction(2718,436.8004368,440),2768)
        for args in [(0,450,440),(4095,420,440),(1000,0,440),(1000,440,float('inf'))]:
            with self.assertRaises(ValueError):correction(*args)

    def test_spi_snapshots_and_capability_check(self):
        def transport(message):
            registers={241:1,240:0x57530500,243:3,176:0x81001000}
            word=registers.get(message[1],0)
            return b'\x00'*4+word.to_bytes(4,'big')
        client=SPIClient(transport)
        client.check_protocol()
        self.assertEqual(client.measurement(0).ticks,4096)
        with self.assertRaises(ValueError):SPIClient(lambda _:b'').read(0)
        with self.assertRaises(ValueError):SPIClient(lambda _:b'\x00'*8).check_protocol()

if __name__=='__main__':unittest.main()
