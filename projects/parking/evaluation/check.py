"""Run only inside an isolated offline evaluation environment."""
import argparse
import json
import os
from pathlib import Path
import random
import select
import subprocess
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'workspace'))
from parking import episode, summary

WORKER = """
import json,sys
scope={'__name__':'policy'}
exec(compile(open(sys.argv[1],'rb').read(),'policy.py','exec'),scope)
act=scope['act']
for line in sys.stdin:
    obs=json.loads(line)
    obs['cars']=tuple(map(tuple,obs['cars']))
    for k in ('slot','state'):
        obs[k]=tuple(obs[k])
    a=act(obs)
    if type(a) not in (tuple,list) or len(a)!=2 or any(type(x) not in (float,int) for x in a):
        a=None
    print(json.dumps(a),flush=True)
"""


def evaluate(path,seed):
    with subprocess.Popen([sys.executable,'-I','-B','-c',WORKER,str(path)],
                          stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL,bufsize=0) as proc:
        deadline = time.monotonic()+5
        def ask(obs):
            proc.stdin.write((json.dumps(obs)+'\n').encode())
            data = b''
            while not data.endswith(b'\n'):
                if len(data)>256 or not select.select([proc.stdout],[],[],max(0,deadline-time.monotonic()))[0]:
                    raise TimeoutError
                chunk = os.read(proc.stdout.fileno(),257)
                if not chunk:
                    raise EOFError
                data += chunk
            if len(data)>256:
                raise ValueError
            return json.loads(data)
        try:
            return episode(ask,seed)
        finally:
            proc.kill()


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('directory',type=Path)
    parser.add_argument('--seed',type=int,required=True)
    parser.add_argument('--count',type=int,default=1000)
    args = parser.parse_args()
    folder = args.directory.resolve()
    file = folder/'policy.py'
    if (args.count<1 or list(folder.iterdir())!=[file] or file.is_symlink()
        or not file.is_file()):
        parser.error('expected only policy.py and a positive count')
    size = file.stat().st_size
    rng = random.Random(args.seed)
    rows = []
    for _ in range(args.count):
        row = evaluate(file,rng.getrandbits(64))
        print(json.dumps(row),flush=True)
        rows.append(row)
    print(json.dumps(dict(summary(rows),bytes=size)))
