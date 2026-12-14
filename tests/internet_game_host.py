# ROM stays in the private local host directory and is never sent to the guest.
import contextlib
import importlib.util
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

if len(sys.argv)!=3 or sys.argv[1] not in ('local','remote'):
    raise SystemExit('usage: python3 tests/internet_game_host.py <local|remote> <numeric-test-id>')
mode=sys.argv[1]
test_id=sys.argv[2]
base=Path('/tmp/sonic-inet-game')
repo=Path(__file__).resolve().parents[1]
sys.dont_write_bytecode=True
spec=importlib.util.spec_from_file_location("probe",repo/'tests/internet_direct_probe.py')
probe=importlib.util.module_from_spec(spec);spec.loader.exec_module(probe)
with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as check:
    check.bind(("",0));check.settimeout(.25)
    public_ip,_=probe.discover(check)
for name in ('peer-endpoint','host-port'): (base/name).unlink(missing_ok=True)

def lines():
    return (base/'game/host.log').read_text(errors='replace').splitlines()

with contextlib.ExitStack() as stack:
    def launch(args,**kwargs):
        process=subprocess.Popen(args,**kwargs)
        def stop():
            if process.poll() is None:
                process.terminate()
                try: process.wait(4)
                except subprocess.TimeoutExpired: process.kill();process.wait()
        stack.callback(stop)
        return process

    launch(['Xvfb',':133','-screen','0','1000x600x24','-nolisten','tcp'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    for _ in range(40):
        if subprocess.run(['xdpyinfo','-display',':133'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0: break
        time.sleep(.1)
    else: raise RuntimeError('Display unavailable')
    d=base/'game'
    env={**os.environ,'DISPLAY':':133','XDG_DATA_HOME':str(d/'share'),
         'XDG_CONFIG_HOME':str(d/'config'),'SDL_AUDIODRIVER':'dummy','S3_INET_HOST':'1'}
    with (d/'host.log').open('w') as log:
        game=launch(['./sonic3air_linux'],cwd=d,env=env,stdout=log,stderr=log)
    deadline=time.monotonic()+60
    while time.monotonic()<deadline:
        if game.poll() is not None: raise RuntimeError('Game exited before opening host')
        if 'TEST_HOST_OPEN 1' in lines() and (base/'host-port').exists(): break
        time.sleep(.2)
    else: raise TimeoutError('Game could not open or discover its UDP socket')
    print('Actual game host ready and discovered its UDP endpoint',flush=True)
    if mode=='local':
        local_port=int((base/'host-port').read_text())
        assert local_port==28840,'Public port differs from expected hairpin fixture'
        output=(base/'guest.log').open('w')
        stack.callback(output.close)
        guest=launch([sys.executable,str(repo/'tests/internet_game_guest.py'),test_id,'--local-host',public_ip,
                      '--endpoint-file',str(base/'peer-endpoint')],cwd=repo,stdout=output,stderr=output)
    else:
        guest=None
    host_name='AIRtest-'+test_id+'-H';guest_name='AIRtest-'+test_id+'-G'
    end=time.monotonic()+150
    last_announce=last_lookup=0
    moved=False
    started_at=None
    while time.monotonic()<end:
        if game.poll() is not None: raise RuntimeError('Game exited during test')
        if mode!='local':
            now=time.monotonic()
            if now-last_announce>=6:
                port_text=(base/'host-port').read_text().strip()
                if port_text:
                    probe.announce(host_name,int(port_text))
                    last_announce=time.monotonic()
            if now-last_lookup>=2:
                endpoint=probe.lookup(guest_name,host_name)
                last_lookup=time.monotonic()
                if endpoint:
                    (base/'peer-endpoint').write_text(f'{endpoint[0]} {endpoint[1]}')
        log=lines()
        if 'TEST_GAME_STARTED' in log:
            if started_at is None:
                started_at=time.monotonic()
            samples=[]
            for line in log:
                if line.startswith('TEST_FRAME '):
                    try:
                        vals=tuple(map(int,line.split()[1:]))
                        if len(vals)==5 and vals[1]==12 and vals[2]&8: samples.append(vals)
                    except ValueError: pass
            if not moved and len(samples)>150 and len({v[3] for v in samples[-300:]})>8:
                print('Actual game received remote player-two input and Tails moved.',flush=True)
                moved=True
            # The remote guest must observe frames for 35 seconds before exiting.
            if moved and (mode=='local' or time.monotonic()-started_at>=40):
                break
        if guest is not None and guest.poll() is not None and guest.returncode!=0:
            raise RuntimeError('Local synthetic guest exited before input was verified')
        time.sleep(.2)
    if not moved: raise TimeoutError('Host could not verify remote-controlled gameplay')
    if guest is not None:
        if guest.wait(timeout=20)!=0: raise RuntimeError('Local synthetic guest failed')
        print('Guest also confirmed echoed game inputs.',flush=True)
