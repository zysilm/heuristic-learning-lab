import os,sys,runpy,csv
from pathlib import Path
import numpy as np
import mujoco as mj
here = Path(__file__).resolve().parent
output = here.parents[2] / "data/hand/reproduction"
output.mkdir(parents=True, exist_ok=True)
root = Path(sys.argv[1]).resolve() if len(sys.argv)>1 else here.parent / "references/unitree"
os.environ['PEN_DIR']=str(root)
ev=runpy.run_path(str(root/'eval.py'))
step=mj.mj_step
scene=np.load(root/'scene.npz')
m=mj.MjModel.from_binary_path('hand.mjb',{'hand.mjb':scene['mjb'].tobytes()})
fr=scene['static'],scene['dynamic'],scene['speed'].item()
pen=int(np.flatnonzero(m.geom_bodyid==m.nbody-1)[0])
r,h=m.geom_size[pen,:2]
def record(m,d):
    t=d.time
    if t<2.001:
        p=d.qpos[22:25].copy()
        n=ev['axis'](d.qpos[25:])
    step(m,d)
    if t>=2.001:return
    names=set()
    for c in d.contact:
        if c.dist<=0 and pen in c.geom:
            other=c.geom[0] if c.geom[1]==pen else c.geom[1]
            body=m.geom_bodyid[other]
            if body:names.add(m.body(body).name.split('robot_')[-1])
    bottom=p[2]-r*np.sqrt(max(0,1-n[2]**2))-h*abs(n[2])
    rows.append([round(1000*t),*p,*n,bottom,'|'.join(sorted(names))])
mj.mj_step=record
for seed in (845239,845243):
    for k in (0,1):
        rows=[]
        os.environ['SHIFT']=str(k)
        result=ev['evaluate'](m,mj.MjData(m),fr,here / 'shift.py',seed,None)
        print(seed,k,result)
        print('initial',np.round(rows[0][1:7],4))
        print('first',next((x for x in rows if x[-1]),None))
        print('ground',next((x[0] for x in rows if x[-2]<=0),None))
        print('height',[(x[0],round(x[3],3)) for x in rows[::20][:11]])
        print('contacts',[(x[0],x[-1]) for x in rows if x[-1]][:4])
        with open(output / f'trace-{seed}-{k}.csv','w') as f:
            w=csv.writer(f);w.writerow('ms x y z nx ny nz bottom contacts'.split());w.writerows(rows)
