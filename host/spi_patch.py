"""SPI frame helpers. Caller supplies SPI transport and patch storage."""
import math

WAVEFORMS = {'triangle': 0, 'saw': 1, 'pulse': 2, 'mute': 3}
FILTER_MODES = {'lowpass': 0, 'bandpass': 1, 'highpass': 2}
FULL_Q12 = 4095 << 12


def slope(milliseconds, distance_q12=FULL_Q12):
    """Q12 codes/10 us. Zero duration means immediate; reject unrepresentable times."""
    if not math.isfinite(milliseconds) or milliseconds < 0:
        raise ValueError('duration must be finite and nonnegative')
    if milliseconds == 0 or distance_q12 == 0:
        return 0
    if milliseconds > distance_q12 / 100:
        raise ValueError('duration outside envelope rate range')
    value = math.ceil(distance_q12 / (milliseconds * 100))
    if not 1 <= value <= 0xffffff:
        raise ValueError('duration outside envelope rate range')
    return value


FILTER_PAGE = 0x100
ENVELOPE_PAGE = 0x200  # set s at ENVELOPE_PAGE+8*s: amp offsets 0-3, filter 4-7
VOICE_SETS = 0x210


def frame(command, address=0, data=0):
    """address is {page, index}: page 0 main map, 1 filter amounts, 2 envelope sets."""
    if command not in (1, 2, 3) or not 0 <= address <= 0xffff or not 0 <= data <= 0xffffffff:
        raise ValueError('invalid SPI command, address or data')
    if command == 3 and (address or data):
        raise ValueError('commit has no address/data')
    return bytes((command, address & 0xff, address >> 8, 0)) + data.to_bytes(4, 'big')


def burst(command, address, words):
    """One CS frame: header then words at address, address+1, ...

    command 1 reads len(words) registers (send zeros), 2 writes them, 4 writes
    them and commits when CS rises. With capability bit3, envelope words are
    live; bit4 also makes waveform/filter mode and resonance live.
    """
    words = list(words)
    if command not in (1, 2, 4) or not words or not 0 <= address <= 0xffff - (len(words) - 1):
        raise ValueError('invalid burst command, address or length')
    if any(not 0 <= w <= 0xffffffff for w in words):
        raise ValueError('burst words must be 32-bit')
    return bytes((command, address & 0xff, address >> 8, 0)) + b''.join(w.to_bytes(4, 'big') for w in words)


def _envelope_words(attack_ms=5, decay_ms=100, sustain=3071, release_ms=10):
    if not 0 <= sustain <= 4095:
        raise ValueError('sustain outside 12-bit range')
    return [slope(attack_ms), slope(decay_ms, (4095-sustain) << 12), sustain, slope(release_ms)]


def envelope_set(s, *, amp=None, filter=None):
    """Write shared envelope set s (0 = A, 1 = B); writes are live.

    amp and filter are dicts of attack_ms, decay_ms, sustain and release_ms
    (defaults 5, 100, 3071, 10); None leaves that envelope unchanged.
    Decay time is peak-to-sustain; release from 75% sustain takes 75% of
    release_ms. Retrigger ramps from the current level. Times are quantized
    to 10 us and Q12 slope precision. Every voice on the set follows edits.
    """
    if s not in (0, 1):
        raise ValueError('envelope set must be 0 (A) or 1 (B)')
    messages = []
    for offset, envelope in ((0, amp), (4, filter)):
        if envelope is not None:
            messages += [frame(2, ENVELOPE_PAGE+8*s+offset+i, value)
                         for i, value in enumerate(_envelope_words(**envelope))]
    return messages


def voice_sets(mask):
    """Assign voices to envelope sets: bit v = 1 puts voice v on set B. Live."""
    if isinstance(mask, bool) or not isinstance(mask, int) or not 0 <= mask <= 63:
        raise ValueError('set mask must be a 6-bit integer')
    return [frame(2, VOICE_SETS, mask)]


def voice_patch(voice, *, waveform='triangle', cutoff=2048, resonance=0,
                filter_mode='lowpass'):
    """Write one voice's cutoff and timbre and commit.

    Envelopes come from the voice's shared set; see envelope_set/voice_sets.
    With capability bit4, waveform/filter mode and resonance writes are
    immediate. This frame builder does not smooth them; use the MCU smoother
    for live resonance edits. Resonance/cutoff are raw codes.
    """
    if not 0 <= voice < 6 or any(not 0 <= value <= 4095 for value in (cutoff, resonance)):
        raise ValueError('voice or 12-bit setting outside range')
    if waveform not in WAVEFORMS or filter_mode not in FILTER_MODES:
        raise ValueError('unknown waveform or filter mode')
    timbre = WAVEFORMS[waveform] | FILTER_MODES[filter_mode] << 2
    return [frame(2, 8+voice, cutoff), frame(2, 68+8*voice, timbre),
            frame(2, 69+8*voice, resonance), frame(3)]


def filter_envelope(voice, *, amount):
    """Write one voice's filter-envelope amount (page 1, live).

    Cutoff = cutoff register + amount*level/4096, clamped to 0..4095, with
    amount a signed code in -4096..4095 and level from the voice's set.
    """
    if not 0 <= voice < 6:
        raise ValueError('voice outside range')
    if isinstance(amount, bool) or not isinstance(amount, int) or not -4096 <= amount <= 4095:
        raise ValueError('amount must be an integer in -4096..4095')
    return [frame(2, FILTER_PAGE+8*voice+4, amount & 0x1fff)]


RESONANCE_FULL_SCALE_RATIO = 3.5


def filter_resonance_word(ratio):
    """Resonance code for a resonance/cutoff current ratio, 0..3.5.

    The RTL scales this code by the modulated cutoff, so the ratio, and with
    it the ladder's feedback gain, holds as the cutoff sweeps. Nominal: ~1
    gives a +7 dB peak and self-oscillation starts near 2.5; not calibrated Q.
    """
    if isinstance(ratio, bool) or not isinstance(ratio, (int, float)) or not math.isfinite(ratio) \
            or not 0 <= ratio <= RESONANCE_FULL_SCALE_RATIO:
        raise ValueError('resonance ratio must be finite and in 0..3.5')
    return min(4095, math.floor(ratio*4096/RESONANCE_FULL_SCALE_RATIO + .5))
