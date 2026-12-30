"""MCU-side example: produce timed SPI transactions for an offline circuit test.

Uses the same protocol helpers as hardware firmware. This is a command recorder,
not an analog/audio model and not an interactive frequency-measurement bridge.
"""
from .spi_patch import frame,envelope_set,voice_sets,voice_patch,filter_resonance_word
from .tuning import nominal_pitch,raw_pitch_word

NOTES=(48,55,60,64,67,72)
WAVES=('triangle','triangle','saw','triangle','pulse','triangle')
FRAME_NS=110_000  # > 64*16+24 reference cycles at 10 MHz
ORIGIN_NS=12_000_000


def slow_chord(*,attack_ms=250,decay_ms=80,release_ms=250,
               gate_on_ms=20,gate_off_ms=400,cutoff=650):
    """Return (scheduled-ns, 8-byte SPI frame) events and render origin.

    Init occurs before analog time0 so initial DC uses configured pitches.
    These are nominal pitch guesses, not calibrated frequencies.
    """
    events=[]
    cursor=1_000
    def send(message):
        nonlocal cursor
        events.append((cursor,message));cursor+=FRAME_NS
    resonance=filter_resonance_word(.6)
    amp=dict(attack_ms=attack_ms,decay_ms=decay_ms,release_ms=release_ms)
    for message in envelope_set(0,amp=amp)+voice_sets(0):send(message)
    for voice,(note,wave) in enumerate(zip(NOTES,WAVES)):
        for message in voice_patch(voice,waveform=wave,cutoff=cutoff,
                                   resonance=resonance)[:-1]:send(message)
        octave,fine=nominal_pitch(note,wave)
        send(frame(2,70+8*voice,raw_pitch_word(octave,fine)))
    send(frame(2,16,0));send(frame(2,17,4095));send(frame(3))
    if cursor>=ORIGIN_NS:raise ValueError('initialization exceeds render origin')
    for milliseconds,gates in [(gate_on_ms,63),(gate_off_ms,0)]:
        due=ORIGIN_NS+round(milliseconds*1e6)
        if due<cursor:raise ValueError('gate transactions overlap')
        cursor=due;send(frame(2,16,gates));send(frame(3))
    return events,ORIGIN_NS
