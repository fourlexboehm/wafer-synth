"""Oscillator measurement and host-side tuning arithmetic.

No MCU-specific transport: SPIClient receives a full-duplex transfer callback.
These helpers do not own patch storage, scheduling or the global staged bank.
"""
from dataclasses import dataclass
import math
from .spi_patch import frame

PERIODS = 32
PROTOCOL_ID = 0x57530500


def _integer(value, low, high, name):
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ValueError(f'{name} must be an integer in {low}..{high}')
    return value


def raw_pitch_word(octave, fine):
    """bit15 enables raw pitch, bits14:12 octave, bits11:0 fine DAC."""
    return 0x8000 | (_integer(octave, 0, 7, 'octave') << 12) | _integer(fine, 0, 4095, 'fine')


def nominal_pitch(midi_note, waveform='triangle'):
    """Host-side MIDI-to-DAC starting guess, not a calibrated pitch mapping.

    The reset saw runs roughly an octave above the triangle, so it plays MIDI
    36..132; calibrate it with the saw selected."""
    lowest = 36 if waveform == 'saw' else 24
    if not math.isfinite(midi_note) or not lowest <= midi_note <= lowest + 96:
        raise ValueError(f'{waveform} MIDI note must be finite and in {lowest}..{lowest + 96}')
    relative = (midi_note - lowest) / 12
    octave = min(7, math.floor(relative))
    fine = min(4095, math.floor((2 ** (relative - octave) - 1) * 4096 + .5))
    return octave, fine


def measurement_control(phase, enable=True):
    return (_integer(phase, 0, 1, 'phase') << 1) | int(bool(enable))


def tuning_frames(voice, octave, fine, phase):
    """Stage raw pitch plus a fresh measurement request, then global COMMIT.

    Caller must serialize this with all other staged patch updates.
    Toggle phase on every request; changing phase clears the held result.
    """
    base = 64 + 8 * _integer(voice, 0, 5, 'voice')
    return [frame(2, base + 6, raw_pitch_word(octave, fine)),
            frame(2, base + 7, measurement_control(phase)), frame(3)]


@dataclass(frozen=True)
class Measurement:
    valid: bool
    timeout: bool
    busy: bool
    phase: int
    sequence: int
    ticks: int

    @classmethod
    def decode(cls, word):
        _integer(word, 0, 0xffffffff, 'measurement')
        return cls(bool(word & (1 << 31)), bool(word & (1 << 30)),
                   bool(word & (1 << 29)), (word >> 28) & 1,
                   (word >> 24) & 15, word & 0xffffff)

    def frequency(self, clock_hz, expected_phase):
        """Reject stale, incomplete and failed measurements before tuning."""
        _integer(expected_phase, 0, 1, 'phase')
        if self.phase != expected_phase:
            raise ValueError('stale measurement request phase')
        if self.timeout:
            raise TimeoutError('oscillator feedback missing or measurement overflow')
        if not self.valid or self.busy or self.ticks == 0:
            raise ValueError('measurement is not complete')
        if not math.isfinite(clock_hz) or clock_hz <= 0:
            raise ValueError('clock frequency must be finite and positive')
        return PERIODS * clock_hz / self.ticks


def correction(fine, measured_hz, target_hz, max_step=64):
    """Bounded nominal-linear current-DAC correction, keeping octave fixed.

    This is a first estimate, not a calibrated device transfer function.
    Remeasure after each update; use measured bracketing near the target.
    Unreachable fine codes require octave/base-current range calibration.
    """
    _integer(fine, 0, 4095, 'fine')
    _integer(max_step, 1, 4095, 'max_step')
    if any(not math.isfinite(hz) or hz <= 0 for hz in (measured_hz, target_hz)):
        raise ValueError('frequencies must be finite and positive')
    proposed = math.floor((4096 + fine) * target_hz / measured_hz - 4096 + .5)
    if not 0 <= proposed <= 4095:
        raise ValueError('fine range exhausted; use calibrated adjacent octave or bias trim')
    return fine + max(-max_step, min(max_step, proposed - fine))


class SPIClient:
    """transfer(tx: bytes)->bytes must return all eight received bytes."""
    def __init__(self, transfer):
        self.transfer = transfer

    def read(self, address):
        response = self.transfer(frame(1, address))
        if len(response) != 8:
            raise ValueError('SPI transport must return eight bytes')
        return int.from_bytes(response[4:], 'big')

    def check_protocol(self):
        if self.read(240) != PROTOCOL_ID or self.read(243) & 3 != 3 or self.read(241) != 1:
            raise ValueError('oscillator tuning requires raw pitch + measurement capabilities')

    def request(self, voice, octave, fine, phase):
        for message in tuning_frames(voice, octave, fine, phase):
            self.transfer(message)

    def measurement(self, voice):
        return Measurement.decode(self.read(176 + _integer(voice, 0, 5, 'voice')))
