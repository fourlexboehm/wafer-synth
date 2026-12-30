# Assembly cost review — 2026-10-12

User quote: PCB $47.30; Economic PCBA $319.30; total $366.60 before any other charges. Quote covers five bare PCBs, of which two receive assembly; currency is unconfirmed. Total divided across the two assembled boards is $183.30 each, including the three extra bare PCBs. Extended setup fees therefore contribute $66.17 per assembled unit at this quantity. Components $171.08 and extended-component fees $132.33 together account for $303.41, or 95.0% of PCBA. SMT placement itself is only $5.24. Prioritize reducing unique extended part numbers and component costs, rather than reducing solder joints.

1. Audit every ordinary resistor, decoupling capacitor, transistor and switch against stocked Basic/Preferred parts. Consolidate compatible voltage ratings and resistor values; use a common supplier code for identical parts. Precision control networks and timing/filter C0G caps must be reviewed separately.
2. Investigate the six OPA4192 hold buffers and three TMUX1108 hold switches. Historical listed costs per board are $43.63 and $9.87 respectively, plus $2.21 for two OPA2192 buffers. Cheaper replacements must be checked for supply voltage, input/output range, bias current, leakage over temperature, settling and stability with hold capacitors. No lower-cost replacement approved yet.
3. Review non-critical 0.1% resistors for 1% Basic substitutions, especially input-bias compensation. Keep pitch scaling precise or explicitly budget firmware calibration. Filter pole matching remains a separate issue from cutoff calibration.
4. Headers and SSI chips may be hand assembled as requested. Retain the complete BOM/CPL for now; generate a separate assembly subset when selections are finalized. Do not charge JLC setup for manually fitted parts.
5. Reducing the 190x190mm board or placing controls on it is a separate layout revision and should follow the electrical cost audit.

SW2 RESET lacked a supplier mapping despite being included in BOM/CPL. Corrected to the same TL3342F160QG / C2886898 used for SW1. USB J3 is TYPE-C-31-M-12 / C165948 at native rotation 0 degrees. User confirmed the JLC USB preview is upside down. Applied a +180 degree J3 placement rotation offset; PCB footprint and Gerbers unchanged. Corrected JLC model alignment still requires preview verification. No Gerber changes were made by this sourcing review.

Fee source: https://jlcpcb.com/help/article/pcb-assembly-price
Orientation source: https://github.com/JLCPCB/JLCPCB-SMT-Assembly-Components-orientation-fix

## First confirmed Basic mappings

Mapped ordinary 10kΩ (14 placements, C25804), 100kΩ (10 placements, C25803), 20kΩ (5 placements, C4184) resistors and 100nF non-C0G decoupling capacitors (84 placements, C14663). Total 113 placements across four Basic part numbers. No 0.1% resistors or C0G capacitors were relaxed. Actual quote savings depend on the parts previously selected in JLC; no revised quote has been obtained. No copper, footprint or Gerber changes.

Sources: https://jlcpcb.com/partdetail/C25804 ; https://jlcpcb.com/partdetail/C25803 ; https://jlcpcb.com/partdetail/C4184 ; https://jlcpcb.com/partdetail/YAGEO-CC0603KRX7R9BB104/C14663
