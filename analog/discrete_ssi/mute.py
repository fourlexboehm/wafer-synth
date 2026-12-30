#!/usr/bin/env python3
"""Loaded SSI2164 mute divider: DC corners, power and reset-release proxy.
These checks qualify model margins, not actual mute leakage/pop performance.
"""
import itertools
from circuit import *

pullup=R('+5V_A','MASTER_MUTE_CV'); pulldown=R('MASTER_MUTE_CV','GND')
q=next(x for x in manifest if x['ref']=='Q1')
assert q['val']=='AO3400A hardware mute'
assert q['pins']=={'1':'AUDIO_RUN','2':'GND','3':'MASTER_MUTE_CV'}
assert R('AUDIO_RUN','GND')==10000
assert pullup==560 and pulldown==20000
sources=['https://www.soundsemiconductor.com/downloads/ssi2164datasheet.pdf',
         'https://www.aosmd.com/res/data_sheets/AO3400A.pdf',
         'https://jlcpcb.com/partdetail/0603WAF5600T5E/C23204',
         'https://jlcpcb.com/partdetail/Alpha_OmegaSemicon-AO3400A/C20917']
checks=[]; corners=[]
for rail,temp,vc,up_sign,down_sign in itertools.product(
    (4.787,5.133),(-20,25,85),(7500,12500),(-1,1),(-1,1)):
 # VC impedance expanded to +/-25% as sensitivity; datasheet at its test
 # conditions gives 9..11k. TCR signs deliberately chosen independently.
 up=pullup*(1+up_sign*(.01+.0001*abs(temp-25)))
 down=pulldown*(1+down_sign*(.05+.0002*abs(temp-25)))
 conductance=1/up+1/down+2/vc
 # 5uA off leakage is an explicit proxy (AO3400A specifies this at 55C,
 # not a guaranteed 85C limit). Larger unknown leakage remains a bench item.
 cv=(rail/up-5e-6)/conductance
 required=3.3*(1+.0033*(temp-25))
 on_cv=(rail/up)/(conductance+1/.1) # doubled 25C maximum Ron proxy
 corners.append({'rail_v':rail,'temperature_c':temp,'control_impedance_each_ohm':vc,
                 'pullup_ohm':up,'pulldown_ohm':down,'muted_cv_v':cv,
                 'cv_needed_for_100db_typical_law_v':required,
                 'cv_margin_v':cv-required,'run_loss_db_typical_law':on_cv/(required/100),
                 'pullup_run_power_w':(rail-on_cv)**2/up,
                 'pullup_run_current_a':(rail-on_cv)/up})
worst=min(corners,key=lambda x:x['cv_margin_v'])
checks += [{'test':'all 48 corner combinations exceed 100dB typical-law control target',
            'minimum_margin_v':worst['cv_margin_v'],'pass':worst['cv_margin_v']>0},
           {'test':'run-state modeled attenuation below 0.05dB',
            'maximum_db':max(x['run_loss_db_typical_law'] for x in corners),
            'pass':max(x['run_loss_db_typical_law'] for x in corners)<.05},
           {'test':'pullup dissipation below 60mW engineering budget for 100mW resistor',
            'maximum_w':max(x['pullup_run_power_w'] for x in corners),
            'pass':max(x['pullup_run_power_w'] for x in corners)<.06}]
body=f'''Vrail rail 0 5
Rup rail mute {pullup}
Rdown mute 0 {pulldown}
RvcL mute 0 10k
RvcR mute 0 10k
'''
dc=simulate('mute_nominal',body,'tran 1u 10u\nmeas tran nominal_v FIND v(mute) AT=9u')['nominal_v']
checks.append({'test':'ngspice nominal loaded divider matches equation','voltage_v':dc,
               'pass':abs(dc-5/(1+pullup/pulldown+2*pullup/10000))<1e-5})
# Drive gate normally, then release GPIO to high impedance (reset). Existing
# 10k pulldown discharges assumed 1nF gate capacitance. A 5nF mute-node proxy
# includes unknown SSI input capacitance. Voltage-controlled switch is a
# functional replacement, not a vendor MOSFET transient model.
reset=simulate('mute_reset_release',body+'''
Vgpio gpio 0 3.3
Vdrive drive 0 PULSE(3.3 0 100u 1n 1n 200u 400u)
Sgpio gpio gate drive 0 driver
.model driver SW(Ron=50 Roff=1e15 Vt=1.5 Vh=.01)
Rgate gate 0 10k
Cgate gate 0 1n
Smute mute 0 gate 0 fet
.model fet SW(Ron=.1 Roff=1e15 Vt=.65 Vh=.01)
Cmute mute 0 5n
''','tran 100n 250u\nmeas tran running_cv FIND v(mute) AT=90u\n'
 'meas tran reset_cv FIND v(mute) AT=200u\n'
 'meas tran gate_reset_v FIND v(gate) AT=200u')
checks.append({'test':'reset returns modeled mute within 100us of GPIO release',**reset,
               'pass':reset['reset_cv']>=3.3 and reset['running_cv']<.002 and reset['gate_reset_v']<.01})
# Preserve evidence that this check rejects the former 10k pullup.
legacy=5/(1+10000/pulldown+2*10000/10000)
checks.append({'test':'old divider rejected','legacy_cv_v':legacy,'pass':legacy<3.3})
record={'manifest_sha256':hashlib.sha256((PCB/'component_manifest.json').read_bytes()).hexdigest(),
        'nominal_muted_cv_v':dc,'corner_count':len(corners),'worst_mute_corner':worst,
        'maximum_run_current_a':max(x['pullup_run_current_a'] for x in corners),
        'checks':checks,'passed':sum(x['pass'] for x in checks),'failed':sum(not x['pass'] for x in checks),
        'assumptions':'Static 4.787..5.133V feedback tolerance range excludes ripple/startup. -20..85C; VC impedance 7.5..12.5k is deliberate sensitivity beyond datasheet 9..11k at specified conditions. 33mV/dB and +0.33%/C magnitude are typical, not guaranteed attenuation. Pullup 1%/100ppm, pulldown expanded 5%/200ppm; FET off leakage 5uA and hot Ron .1 ohm are proxies, not 85C guarantees. AO3400A specifies max .048 ohm at VGS=2.5V/25C; GPIO high must exceed 2.5V. Reset simulation uses assumed capacitances and ideal switches; fast rail-ramp gate coupling, power sequencing, SSI mute floor/feedthrough and audible pops require bench tests. No >100dB physical attenuation claimed.',
        'sources':sources}
(HERE/'mute_results.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(record,indent=2))
assert not record['failed'], 'Mute model checks failed'
