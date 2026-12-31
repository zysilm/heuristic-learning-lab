"""Render numeric traces only. No imports from the research directory."""
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from PIL import Image, ImageDraw, ImageFont

def render(work,out):
    path = work/'replay.json'
    if path.is_symlink() or not path.is_file():
        return
    try:
        with path.open('rb') as f:
            data = json.loads(f.read(1024 * 1024))
        L,frames,status = data['length'],data['frames'],data['status']
        if not (5.6<=L<=7.6 and isinstance(frames,list) and 1<=len(frames)<=1801
                and status in ('success','timeout','collision','invalid','error','running')
                and all(isinstance(p,list) and len(p)==5 and
                        all(type(k) in (float,int) and -600<k<600 for k in p) for p in frames)):
            return
    except (OSError,ValueError,TypeError,KeyError,RecursionError):
        return
    quality = data.get('quality')
    out.mkdir(parents=True,exist_ok=True)
    target = out/'parking.mp4'
    font = ImageFont.load_default(size=20)
    left = min(-5.4,min(p[0] for p in frames)-4)
    right = max(L+5.4,max(p[0] for p in frames)+4)
    top = max(6,max(p[1] for p in frames)+4)
    scale = min(932/(right-left),425/top)
    def xy(x,y):
        return (480+(x-(right+left)/2)*scale,490-y*scale)
    base = Image.new('RGB',(960,540),'#202d3f')
    draw = ImageDraw.Draw(base)
    draw.rectangle((0,490,960,540),'#64748b')
    draw.line((0,490,960,490),'#f8fafc',4)
    draw.rectangle([xy(0,2.5),xy(L,0)],'#194e4c','#5eead4',3)
    for x in (-4.6,L):
        draw.rounded_rectangle([xy(x,2.02),xy(x+4.6,.18)],8,'#94a3b8','#cbd5e1',2)
        draw.rounded_rectangle([xy(x+.8,1.88),xy(x+3.45,.32)],5,'#475569')
    draw.text((20,502),f'CURB     /     BAY   {L:.2f} x 2.50 m',font=font,fill='white')
    trail = []
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        movie = Path(tmp)/'video.mp4'
        cmd = ['ffmpeg','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s','960x540',
               '-r','10','-i','-','-c:v','libx264','-preset','veryfast','-pix_fmt','yuv420p',
               '-movflags','+faststart',str(movie)]
        with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
            for i,(x,y,h,v,d) in enumerate(frames):
                im = base.copy()
                pen = ImageDraw.Draw(im)
                trail.append(xy(x,y))
                if i:
                    pen.line(trail,'#fbbf24',3)
                def box(a,b,length,width,color,angle=0):
                    pts = []
                    for j,k in ((1,1),(1,-1),(-1,-1),(-1,1)):
                        u,w = j*length/2,k*width/2
                        A = a+u*math.cos(angle)-w*math.sin(angle)
                        B = b+u*math.sin(angle)+w*math.cos(angle)
                        pts.append(xy(x+A*math.cos(h)-B*math.sin(h),y+A*math.sin(h)+B*math.cos(h)))
                    pen.polygon(pts,fill=color)
                box(1.35,0,4.6,1.84,'#38bdf8')
                box(1.15,0,2.45,1.24,'#123354')
                box(1.1,0,1.25,1.18,'#60cdf9')
                for side in (-1,1):
                    box(3.54,.56*side,.14,.45,'#fef9c3')
                    for axle,angle in ((0,0),(2.7,d)):
                        box(axle,.76*side,.73,.32,'#07101c',angle)
                        box(axle,.76*side,.58,.055,'#ffffff',angle)
                label = status.upper() if i==len(frames)-1 else 'REPLAY'
                pen.text((20,18),f'{label}     {i/10:04.1f} s      {v:+.2f} m/s      STEER {math.degrees(d):+.1f} deg',
                         font=font,fill='#f8fafc')
                if isinstance(quality, dict) and quality.get('score_version') == 2:
                    c, s = math.cos(h), math.sin(h)
                    front, rear = y+3.65*s-.92*c, y-.95*s-.92*c
                    pen.text((380,502),f'Curb gap F / R   {front:.2f} / {rear:.2f} m',
                             font=font,fill='white')
                    score = quality.get('score')
                    if i == len(frames)-1 and type(score) in (float,int) and 0<=score<=100:
                        pen.text((750,18),f'{score:.1f} / 100',font=font,fill='#5eead4')
                proc.stdin.write(im.tobytes())
            proc.stdin.close()
            if proc.wait():
                raise RuntimeError('ffmpeg failed')
        os.replace(movie,target)

if __name__=='__main__':
    render(*map(Path,sys.argv[1:]))
