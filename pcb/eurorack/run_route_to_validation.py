#!/usr/bin/env python3
"""Run exactly one router, save its session, then import and run native DRC.
Uses persistent runtime/artifacts; never interrupts or kills the router.
"""
import hashlib,json,os,subprocess,sys,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parent;WORK=ROOT/'routing';CACHE=Path.home()/'.cache'/'hardware-routing'
PYTHON='/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3'
CLI='/Applications/KiCad.app/Contents/MacOS/kicad-cli'
STATUS=WORK/'router-process.json';LOG=WORK/'complete-route.log';SES=WORK/'completed-layout.ses'
def status(**kw):
 old=json.loads(STATUS.read_text()) if STATUS.exists() else {};old.update(kw);STATUS.write_text(json.dumps(old,indent=2)+'\n')
def run(args,log):
 result=subprocess.run(args,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
 if result.returncode:raise RuntimeError('Command failed: '+str(args)+' exit '+str(result.returncode))
try:
 env=os.environ.copy();env['FREEROUTING__ROUTER__OPTIMIZER__ENABLED']='false'
 args=[str(CACHE/'java25/Contents/Home/bin/java'),'-Xmx4g','-jar',str(CACHE/'freerouting-2.5.0.jar'),'-de',str(WORK/'discrete.dsn'),'-do',str(SES),'-mp','20','-mt','0','--router.optimizer.enabled=false','--gui.enabled=false']
 with LOG.open('w') as out:
  p=subprocess.Popen(args,cwd=WORK,env=env,stdout=out,stderr=subprocess.STDOUT)
  status(pid=p.pid,supervisor_pid=os.getpid(),status='routing; optimization disabled; final session saved automatically',log=str(LOG),output=str(SES),command=args)
  code=p.wait()
  if code:raise RuntimeError('Router exited '+str(code))
  if not SES.exists() or SES.stat().st_size<100:raise RuntimeError('Router did not save a session')
  status(status='session saved; importing into KiCad',session_sha256=hashlib.sha256(SES.read_bytes()).hexdigest())
 with (WORK/'native-validation.log').open('w') as out:
  run([PYTHON,str(ROOT/'route.py'),'finish','--session',str(SES)],out)
  run([CLI,'pcb','drc',str(ROOT/'discrete.kicad_pcb'),'--schematic-parity','--format','json','-o',str(WORK/'drc.json')],out)
  d=json.loads((WORK/'drc.json').read_text())
  status(status='imported; native validation complete',violations=len(d['violations']),unconnected_items=len(d['unconnected_items']),schematic_parity=len(d.get('schematic_parity',[])))
except Exception as e:
 status(status='needs attention',error=str(e))
 with (WORK/'run-error.log').open('a') as out:traceback.print_exc(file=out)
 sys.exit(1)
