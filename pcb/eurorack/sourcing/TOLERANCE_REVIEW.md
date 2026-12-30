# Prototype sourcing changes — 2026-10-12

The eighteen 6.8nF filter capacitors now specify 0603 C0G ±5%, 50V, KEMET C0603X682J5GAC7867 (C3830378). This accepts greater pole spread between voices. Cutoff calibration cannot fully correct pole mismatch or resonance response; measure these on the prototype. Retain the six 3.9nF oscillator timing caps at ±2% because an exact part is identified; C0G stability matters more than initial tolerance here.

The six oscillator EXPO_SCALE resistors change from 26.5kΩ to 26.7kΩ ±0.1%, Yageo RT0603BRD0726K7L (C728587). Scale current is reduced by 0.7491%; nominal voltage-per-octave increases by 0.7547%. Per-voice firmware pitch calibration must fit slope and offset over multiple octaves, with high-frequency tracking checked separately. This is a calibration requirement, not a claim that firmware has been implemented or tested.

Retain ±0.1% for the pitch and cutoff control resistor networks, including the sourced 499kΩ and 50kΩ parts. Ordinary audio and bias resistors do not universally need ±0.1%, but relaxing all control resistors gives no demonstrated sourcing benefit yet and increases calibration variation.

No footprint or connectivity changes are required by these two substitutions. Gerbers remain pending completion of existing controller routing and validation. Headers and SSI chips are intended for user hand assembly; retain them in the complete BOM/CPL until the user requests an assembly-only subset.

Sources: https://www.soundsemiconductor.com/downloads/ssi2131datasheet.pdf ; https://www.soundsemiconductor.com/downloads/ssi2144datasheet.pdf ; https://jlcpcb.com/partdetail/KEMET-C0603X682J5GAC7867/C3830378 ; https://jlcpcb.com/partdetail/YAGEO-RT0603BRD0726K7L/C728587
