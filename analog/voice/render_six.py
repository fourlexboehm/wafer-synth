# /// script
# dependencies = ["numpy", "scipy"]
# ///
"""Actual SPI/RTL traces -> six simultaneous GF180 voices -> offline stereo WAV.

No behavioral audio sources. Supplies, references, biases and digital drivers
remain ideal characterization fixtures. Does not provide live firmware feedback.
"""
import argparse,csv,hashlib,json,math,re,subprocess,sys,time,wave
from pathlib import Path
import numpy as np
from scipy.signal import resample_poly
from render_staging import stage_linear_poly
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT))
from host.render_patch import slow_chord,NOTES,WAVES,FRAME_NS


EDGE_SECONDS=100e-9

def pwl(events,field,transform):
    points=[];last=None
    for row in events:
        value=transform(row[field]);t=row['time']
        if value==last:continue
        if last is None:points.append((0,value))
        else:points.extend([(t,last),(t+EDGE_SECONDS,value)])
        last=value
    if len(points)==1:return str(points[0][1])
    chunks=[' '.join(f'{t:.12g} {v:.12g}' for t,v in points[i:i+8]) for i in range(0,len(points),8)]
    return 'PWL(\n+ '+'\n+ '.join(chunks)+')'


def dac_sources(tag,events,field,invert=False):
    lines=[]
    get=lambda word:4095-word if invert else word
    for bit in range(12):
        lines.append(f'V{tag}b{bit} {tag}b{bit} 0 '+pwl(events,field,lambda word,b=bit:5*((get(word)>>b)&1)))
        lines.append(f'V{tag}n{bit} {tag}n{bit} 0 '+pwl(events,field,lambda word,b=bit:5*(1-((get(word)>>b)&1))))
    pins=' '.join(f'{tag}b{bit} {tag}n{bit}' for bit in range(12))
    lines.append(f'X{tag}dac {tag}voltage ref vdd 0 {pins} fine_dac12')
    return '\n'.join(lines)


def run(args):
    global EDGE_SECONDS
    mixer_ports=re.search(r'^\.subckt voice_stereo_mixer (.+)$',
                          (HERE/'stereo_mixer.spice').read_text(),re.M)
    if not mixer_ports or len(mixer_ports.group(1).split())!=12:
        raise RuntimeError('This firmware/RTL renderer requires a six-input mixer; generate alternate voice counts to separate files.')
    EDGE_SECONDS=args.logic_edge_ns*1e-9
    args.output.mkdir(parents=True,exist_ok=True)
    out=args.output.resolve()
    attack,decay,release,on,off,duration=(12,5,8,2,24,.04) if args.pilot else (250,80,250,20,400,.65)
    events,origin=slow_chord(attack_ms=attack,decay_ms=decay,release_ms=release,gate_on_ms=on,gate_off_ms=off)
    tape=out/'spi_commands.txt'
    reference_tape=''.join(f'{ns} {message.hex()}\n' for ns,message in events)
    if args.firmware=='c':
        executable=out/'spi_chord_firmware'
        subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror',str(ROOT/'mcu/spi_chord_demo.c'),'-o',str(executable)],check=True)
        recorded=subprocess.run([str(executable),*map(str,[attack,decay,release,on,off])],check=True,capture_output=True,text=True).stdout
        if recorded!=reference_tape:raise RuntimeError('C firmware tape differs from protocol reference')
        tape.write_text(recorded)
    else:tape.write_text(reference_tape)
    trace=out/'rtl_controls.csv';sim=out/'spi_sequence.vvp'
    sources=['composed_control','spi_control','voice_registers','voice_adsr','voice_tuning','osc_measure']
    subprocess.run(['iverilog','-g2012','-s','spi_sequence_tb','-o',str(sim),*[str(ROOT/'src'/f'{name}.sv') for name in sources],str(ROOT/'tb/spi_sequence_tb.sv')],check=True)
    subprocess.run(['vvp',str(sim),'+tape='+str(tape),'+trace='+str(trace),'+stop_ns='+str(origin+round(duration*1e9))],check=True)
    voices=[[] for _ in range(6)];initial=[None]*6
    with trace.open() as stream:
        for row in csv.DictReader(stream):
            row={key:int(value) for key,value in row.items()};v=row.pop('voice');ns=row.pop('time_ns')
            if ns<=origin:initial[v]=dict(row,time=0.)
            else:voices[v].append(dict(row,time=(ns-origin)*1e-9))
    for v in range(6):
        if initial[v] is None or not initial[v]['raw_enable'] or initial[v]['envelope']:
            raise RuntimeError('invalid configured/muted initial state')
        voices[v].insert(0,initial[v])
        if voices[v][-1]['envelope'] or voices[v][-1]['gate']:raise RuntimeError('release did not reach zero')
    models=args.pdk.resolve()/'libs.tech/ngspice'
    lines=[f'.include "{models/"design.ngspice"}"',f'.lib "{models/"sm141064.ngspice"}" typical',
           f'.lib "{models/"sm141064.ngspice"}" res_typical',f'.lib "{models/"sm141064.ngspice"}" mimcap_typical',
           '.param sw_stat_global=0 sw_stat_mismatch=0',
           f'.include "{HERE.parent/"dac/fine_dac12.spice"}"',f'.include "{HERE.parent/"dac/control_current.spice"}"',
           f'.include "{HERE.parent/"dac/control_current_quad.spice"}"',f'.include "{HERE.parent/"dac/pitch_current_clamped.spice"}"',
           f'.include "{HERE/"voice_vco_observed.spice"}"',f'.include "{HERE/"voice_filter.spice"}"',
           f'.include "{HERE/"voice_vca.spice"}"',f'.include "{HERE/"ota_voice_buffer.spice"}"',f'.include "{HERE/"wave_selector.spice"}"',f'.include "{HERE/"synth_common.spice"}"',
           f'.options {"klu" if args.solver=="klu" else ""} method=gear maxord=2 reltol={args.reltol} abstol=1e-12 vntol=1e-6 chgtol={args.chgtol}',
           '.temp 27','Vdd vdd 0 5','Vref ref 0 2.5',
           'Vrst rst 0 PWL(0 5 10u 5 10.1u 0)']
    saved=['v(left)','v(right)'];measures=[]
    for v,controls in enumerate(voices):
        tag=f'v{v}_'
        for name,field,invert in [('pitch','fine',False),('env','envelope',False),('cut','cutoff',False),('damp','damping',False)]:
            lines.append(dac_sources(tag+name,controls,field,invert))
            lines.append(f'I{tag}{name}bias {tag}{name}bias 0 10u')
        for o in range(8):
            lines.append(f'V{tag}o{o} {tag}o{o} 0 '+pwl(controls,'octave',lambda word,i=o:5*(word==i)))
            lines.append(f'V{tag}on{o} {tag}on{o} 0 '+pwl(controls,'octave',lambda word,i=o:5*(word!=i)))
        lines.append(f'X{tag}pitch {tag}pitchvoltage {tag}charge {tag}discharge {tag}pitchbias ref vdd 0 '+' '.join(f'{tag}o{o} {tag}on{o}' for o in range(8))+' pitch_current')
        for name,field in [('env','envelope'),('filter','cutoff')]:
            lines.append(f'V{tag}{name}en {tag}{name}en 0 '+pwl(controls,field,lambda word:5*(word>0)))
            lines.append(f'V{tag}{name}enn {tag}{name}enn 0 '+pwl(controls,field,lambda word:5*(word==0)))
        lines.extend([f'X{tag}envcurrent {tag}envvoltage {tag}amp {tag}envbias {tag}enven {tag}envenn vdd 0 control_current',
                      f'X{tag}cutcurrent {tag}cutvoltage {tag}cut1 {tag}cut2 {tag}cut3 {tag}cut4 {tag}cutbias {tag}filteren {tag}filterenn vdd 0 control_current_quad output_scale=.25',
                      f'X{tag}dampcurrent {tag}dampvoltage {tag}damping {tag}dampbias {tag}filteren {tag}filterenn vdd 0 control_current output_scale=.875',
                      f'I{tag}comp vdd {tag}comp 1u',f'I{tag}buf vdd {tag}buf 70u',f'I{tag}fbuf vdd {tag}fbuf 280u',
                      f'X{tag}osc {tag}tri low high {tag}comp {tag}charge {tag}discharge rst {tag}w1 vdd 0 {tag}q {tag}qb triangle_vco_observed'])
        for w in range(4):
            lines.append(f'V{tag}w{w} {tag}w{w} 0 '+pwl(controls,'waveform',lambda word,i=w:5*(word==i)))
            lines.append(f'V{tag}wn{w} {tag}wn{w} 0 '+pwl(controls,'waveform',lambda word,i=w:5*(word!=i)))
        lines.extend([f'X{tag}wave {tag}tri {tag}q {tag}wave ref {tag}buf vdd 0 '+' '.join(f'{tag}w{w} {tag}wn{w}' for w in range(4))+' voice_wave_selector',
                      f'X{tag}filter {tag}wave {tag}lpp {tag}lpm {tag}bpp {tag}bpm {tag}hpp {tag}hpm {tag}cut1 {tag}cut2 {tag}cut3 {tag}cut4 {tag}damping {tag}fbuf ref vdd 0 voice_filter',
                      f'X{tag}amp {tag}lpp {tag}lpm {tag}out {tag}amp ref vdd 0 voice_vca'])
        saved.extend(f'v({tag}{node})' for node in ['out','tri','wave','lpp','q'])
        measures.append(f'.meas tran voice{v}_period TRIG v({tag}tri) VAL=2.5 RISE=1 TD={duration*.4} TARG v({tag}tri) VAL=2.5 RISE=2 TD={duration*.4}')
    saved.extend(['v(low)','v(high)'])
    # Physical shared block: vref-derived VCO thresholds, bias and line outputs.
    lines.extend(['Riref iref 0 390k','Xcommon '+' '.join(f'v{v}_out' for v in range(6))+' left right iref ref low high nbias pbias vdd 0 synth_common',
                  'RloadL left ref 10k','RloadR right ref 10k',f'.save {" ".join(saved)}',
                  f'.tran {args.step_us}u {duration} 0 {args.step_us}u',*measures,
                  '.control','run','linearize '+' '.join(saved),'set wr_singlescale','set wr_vecnames','set numdgt=12',
                  'wrdata transient.txt '+' '.join(saved),'quit','.endc','.end'])
    deck=out/'six_voice.spice';deck.write_text('\n'.join(lines)+'\n')
    if not args.original_poly:
        project_paths=[Path(match[1]) for match in re.finditer(r'^\.include "([^\"]+)"$',deck.read_text(),re.M) if '/libs.tech/' not in match[1]]
        staged=stage_linear_poly(project_paths,out/'staged',models/'sm141064.ngspice')
        mapping=dict(zip(project_paths,staged[1:]));staged_lines=[]
        for line in deck.read_text().splitlines():
            match=re.match(r'^\.include "([^\"]+)"$',line)
            if match and Path(match[1]) in mapping:line=f'.include "{mapping[Path(match[1])]}"'
            staged_lines.append(line)
        staged_lines.insert(4,f'.include "{staged[0]}"')
        deck.write_text('\n'.join(staged_lines)+'\n')
    start=time.monotonic()
    with (out/'ngspice.log').open('w') as log:
        result=subprocess.run(['ngspice','-b',str(deck)],cwd=out,stdout=log,stderr=subprocess.STDOUT)
    log=(out/'ngspice.log').read_text()
    if result.returncode or re.search(r'(^Error|^Fatal|aborted|simulation interrupted)',log,re.M):
        (out/'result.json').write_text(json.dumps(dict(success=False,scope='six simultaneous transistor voices',error_tail=log[-6000:]),indent=2)+'\n')
        raise RuntimeError('transient failed; inspect '+str(out/'ngspice.log'))
    data=np.loadtxt(out/'transient.txt',skiprows=1)
    if data[-1,0]<duration-args.step_us*1e-6:raise RuntimeError('truncated transient')
    if not np.isfinite(data).all():raise RuntimeError('nonfinite circuit voltages')
    # The latch must regenerate at each threshold; a coarse step lets the
    # solver hold comparator, latch and current switch at a balance point
    # instead, which stalls the triangle at a threshold or skips periods.
    late=data[:,0]>duration*.25
    for v in range(6):
        tri=data[late,4+v*5];time_s=data[late,0];armed=False;rises=[]
        for i in range(1,len(tri)):
            if tri[i]<2.3:armed=True
            if armed and tri[i-1]<2.5<=tri[i]:
                rises.append(time_s[i-1]+(2.5-tri[i-1])/(tri[i]-tri[i-1])*(time_s[i]-time_s[i-1]));armed=False
        cycle=np.diff(rises)
        if len(cycle)<2:raise RuntimeError(f'voice {v} oscillator stalled; reduce --step-us')
        spread=1200*np.abs(np.log2(cycle/cycle.mean()))
        if spread.max()>args.max_period_cents:
            raise RuntimeError(f'voice {v} periods vary {spread.max():.1f} cents; reduce --step-us')
    periods=[]
    for v in range(6):
        match=re.search(rf'^voice{v}_period\s*=\s*([\deE.+-]+)',log,re.M)
        if not match:raise RuntimeError('missing oscillator measurement')
        periods.append(1/float(match[1]))
    stereo=data[:,1:3]
    tail=data[:,0]>duration-.004
    baseline=np.mean(stereo[tail],axis=0)
    centered=stereo-baseline
    fs=round(1e6/args.step_us);divisor=math.gcd(fs,48000)
    pcm=resample_poly(centered,48000//divisor,fs//divisor,axis=0)*args.wav_gain
    pcm=pcm[:round(duration*48000)]
    clipped=int(np.count_nonzero(np.abs(pcm)>1))
    if clipped:raise RuntimeError('WAV gain clips; reduce --wav-gain')
    if np.max(np.abs(centered))<1e-5:raise RuntimeError('rendered circuit audio is silent')
    if np.min(stereo)<.15 or np.max(stereo)>4.85:raise RuntimeError('output violates rail headroom')
    wav=out/'six_voice.wav'
    with wave.open(str(wav),'wb') as stream:
        stream.setnchannels(2);stream.setsampwidth(2);stream.setframerate(48000)
        stream.writeframes(np.rint(pcm*32767).astype('<i2').tobytes())
    voice_ranges=[{'voice':v,'note':NOTES[v],'waveform':WAVES[v],
                   'frequency_hz':periods[v],
                   'output_pp_v':float(np.ptp(data[:,3+v*5])),
                   'triangle_pp_v':float(np.ptp(data[:,4+v*5])),
                   'selected_wave_pp_v':float(np.ptp(data[:,5+v*5])),
                   'lp_tap_pp_v':float(np.ptp(data[:,6+v*5]))} for v in range(6)]
    report=dict(success=True,firmware=args.firmware,simultaneous_voices=6,pilot=args.pilot,duration_s=duration,attack_ms=attack,decay_ms=decay,release_ms=release,
                wall_seconds=time.monotonic()-start,frequency_hz=periods,voice_metrics=voice_ranges,
                threshold_peak_to_peak_v=np.ptp(data[:,-2:],axis=0).tolist(),
                stereo_peak_to_peak_v=np.ptp(stereo,axis=0).tolist(),muted_baseline_v=baseline.tolist(),
                tail_peak_to_peak_v=np.ptp(stereo[tail],axis=0).tolist(),wav_gain=args.wav_gain,wav_clipped_samples=clipped,
                solver=args.solver,exact_zero_coefficient_poly=not args.original_poly,logic_edge_ns=args.logic_edge_ns,sample_rate_hz=48000,step_us=args.step_us,reltol=args.reltol,chgtol=args.chgtol,
                deck_sha256=hashlib.sha256(deck.read_bytes()).hexdigest(),
                limitations='Actual six-voice MOS/PDK resistor/MIM signal path and physical control DACs driven by actual SPI/ADSR RTL traces, with the physical synth_common thresholds, bias generator and line amplifiers into 10 kOhm loads. Ideal supplies, reference, per-voice bias currents and digital rail drivers; no supply-domain driver design, mismatch, transient noise, PEX or live firmware feedback. Functional audio tolerances, not precision tuning signoff. Master volume fixed full scale; analog master-volume circuit not implemented.')
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report),flush=True)
    print('WAV: '+str(wav),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--firmware',choices=['c','python'],default='c')
    parser.add_argument('--pilot',action='store_true')
    parser.add_argument('--output',type=Path,default=ROOT/'build/renders/six_voice_slow_attack')
    parser.add_argument('--pdk',type=Path,default=ROOT/'pdk/gf180mcu/gf180mcuD')
    parser.add_argument('--logic-edge-ns',type=float,default=100)
    parser.add_argument('--original-poly',action='store_true')
    parser.add_argument('--solver',choices=['klu','sparse'],default='klu')
    parser.add_argument('--step-us',type=int,default=1,choices=[1,2,4,5,8,10])
    parser.add_argument('--max-period-cents',type=float,default=5)
    parser.add_argument('--reltol',type=float,default=1e-3)
    parser.add_argument('--chgtol',type=float,default=1e-14)
    parser.add_argument('--wav-gain',type=float,default=.5)
    args=parser.parse_args()
    for name in ['reltol','chgtol','wav_gain','logic_edge_ns','max_period_cents']:
        if not math.isfinite(getattr(args,name)) or getattr(args,name)<=0:parser.error(name+' must be finite and positive')
    if args.logic_edge_ns>500:parser.error('logic edge must be <=500 ns for this 10 us trace')
    run(args)
