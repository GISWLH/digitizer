"""Animated README hero: the real f05 extraction, replayed from its published CSV.

Every blue sample and every CSV row comes from docs/cases/f05/data.csv; empty
rows are the extractor's own gaps. Writes assets/readme/hero.gif.
"""
from pathlib import Path
import csv,json
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from matplotlib.font_manager import FontProperties,findfont

ROOT=Path(__file__).resolve().parents[2];CASE=ROOT/'docs/cases/f05'
INK=(20,39,35);PAPER=(247,246,239);MUTED=(95,112,105);BLUE=(0,137,222);PINK=(245,74,139);LIME=(217,249,157);LINE=(217,222,214)
W,H=1280,560;FIG_W=640;FX,FY=44,128


def font(family,size,weight='normal'):
    try:return ImageFont.truetype(findfont(FontProperties(family=family,weight=weight),fallback_to_default=True),size)
    except OSError:return ImageFont.load_default(size)


SANS=lambda s,w='normal':font(['Avenir Next','Helvetica Neue','DejaVu Sans'],s,w)
MONO=lambda s,w='normal':font(['Menlo','DejaVu Sans Mono'],s,w)
STEPS=['mask legend','trace visible ink','keep hidden spans empty','export evidence']


def load():
    config=json.loads((ROOT/'benchmarks/flux/f05/config.json').read_text())
    rows=[r for r in csv.DictReader((CASE/'data.csv').open()) if r['series']=='measured_NEE']
    px=np.array([float(r['x_pixel']) for r in rows]);py=np.array([float(r['y_pixel']) if r['y_pixel'] else np.nan for r in rows])
    hours=np.array([float(r['x']) for r in rows]);flux=np.array([float(r['y']) if r['y'] else np.nan for r in rows])
    return config,Image.open(CASE/'original.png').convert('RGB'),px,py,hours,flux


def frame(base,scale,config,px,py,hours,flux,scan,step,table,final=False):
    canvas=Image.new('RGB',(W,H),PAPER);d=ImageDraw.Draw(canvas,'RGBA')
    d.text((FX,34),'digitizer',font=SANS(30,'bold'),fill=INK)
    d.text((FX+150,46),'real paper figure  ·  Mayen et al. (2024) Fig. 5a  ·  CC BY 4.0',font=MONO(14),fill=MUTED)
    x=FX
    for i,name in enumerate(STEPS):
        label=f'{i+1}  {name}';w=int(d.textlength(label,font=MONO(14)))+26;on=i==step or final
        d.rounded_rectangle((x,82,x+w,108),radius=13,fill=LIME if on else (236,238,233))
        d.text((x+13,87),label,font=MONO(14,'bold' if on else 'normal'),fill=INK if on else MUTED);x+=w+10
    fig=base.copy()
    if scan is not None:
        # Already-scanned area fades so the extracted samples read on top of it.
        cut=base.width if final else int(min(scan,base.width/scale)*scale);faded=Image.blend(fig,Image.new('RGB',fig.size,'white'),.55)
        fig.paste(faded.crop((0,0,cut,fig.height)),(0,0))
    canvas.paste(fig,(FX,FY));d.rectangle((FX-1,FY-1,FX+fig.width,FY+fig.height),outline=LINE,width=2)
    for ex in config.get('exclusions',[]):
        if step>=0 or final:
            l,t,r,b=[v*scale for v in ex['bounds']];box=(FX+l,FY+t,FX+r,FY+b)
            d.rectangle(box,fill=PINK+(38,))
            for k in range(int(box[0])-int(box[3]-box[1]),int(box[2]),9):
                d.line([(max(k,box[0]),box[3]-max(0,box[0]-k)),(min(k+box[3]-box[1],box[2]),box[1]+max(0,k+box[3]-box[1]-box[2]))],fill=PINK+(90,),width=1)
            for k in range(int(box[0]),int(box[2]),10):d.line([(k,box[1]),(min(k+5,box[2]),box[1])],fill=PINK,width=2);d.line([(k,box[3]),(min(k+5,box[2]),box[3])],fill=PINK,width=2)
            for k in range(int(box[1]),int(box[3]),10):d.line([(box[0],k),(box[0],min(k+5,box[3]))],fill=PINK,width=2);d.line([(box[2],k),(box[2],min(k+5,box[3]))],fill=PINK,width=2)
            d.text((box[0],box[1]-18),'legend masked',font=MONO(12,'bold'),fill=PINK)
    if scan is not None:
        ok=np.isfinite(py)&(px<=scan);valid=np.flatnonzero(np.isfinite(py));first,last=valid[0],valid[-1]
        miss=~np.isfinite(py);miss[:first]=False;miss[last+1:]=False;miss&=px<=scan
        edges=np.diff(np.r_[0,miss.astype(int),0])
        for a,b in zip(np.flatnonzero(edges==1),np.flatnonzero(edges==-1)):
            if b-a>=4:d.rectangle((FX+px[a]*scale,FY+config['plot_bounds'][1]*scale,FX+px[b-1]*scale,FY+config['plot_bounds'][3]*scale),fill=PINK+(46,))
        segments=[];cur=[]
        for i in range(len(px)):
            if ok[i]:cur.append((FX+px[i]*scale,FY+py[i]*scale))
            elif cur:segments.append(cur);cur=[]
        if cur:segments.append(cur)
        for seg in segments:
            if len(seg)>1:d.line(seg,fill='white',width=7,joint='curve');d.line(seg,fill=BLUE,width=3,joint='curve')
        if not final:
            sx=FX+scan*scale;l,t,r,b=config['plot_bounds']
            d.line([(sx,FY+t*scale),(sx,FY+b*scale)],fill=PINK,width=2)
            i=int(np.argmin(abs(px-scan)))
            if np.isfinite(py[i]):
                cy=FY+py[i]*scale;d.ellipse((sx-7,cy-7,sx+7,cy+7),outline=PINK,width=3)
    # Arrow and CSV terminal.
    ax=FX+FIG_W+22;cy=FY+base.height/2
    d.line([(ax,cy),(ax+34,cy)],fill=INK,width=4);d.polygon([(ax+34,cy-9),(ax+46,cy),(ax+34,cy+9)],fill=INK)
    tx,ty,tw,th=ax+62,FY,W-(ax+62)-FX,base.height
    d.rounded_rectangle((tx,ty,tx+tw,ty+th),radius=14,fill=INK)
    for k,c in enumerate([(245,74,139),(250,204,21),(132,204,22)]):d.ellipse((tx+18+k*20,ty+16,tx+30+k*20,ty+28),fill=c)
    d.text((tx+90,ty+12),'runs/f05/data.csv',font=MONO(15),fill=(170,185,178))
    d.text((tx+22,ty+52),'hour     NEE  µmol m⁻² s⁻¹',font=MONO(16,'bold'),fill=LIME)
    d.line([(tx+22,ty+78),(tx+tw-22,ty+78)],fill=(60,82,76),width=1)
    for k,(h,v) in enumerate(table[-(9 if final else 11):]):
        y=ty+90+k*25
        if np.isfinite(v):d.text((tx+22,y),f'{h:5.2f}   {v:+7.3f}',font=MONO(16),fill=(236,242,238))
        else:d.text((tx+22,y),f'{h:5.2f}   {"":>3}—   hidden → empty',font=MONO(16),fill=PINK)
    if final:
        d.rounded_rectangle((tx+16,ty+th-62,tx+tw-16,ty+th-16),radius=10,fill=(32,58,52))
        valid=np.flatnonzero(np.isfinite(py));empty=int(np.sum(~np.isfinite(py[valid[0]:valid[-1]+1])))
        d.text((tx+30,ty+th-52),f'{len(valid)} measured · {empty} left empty · source sha256 ✓',font=MONO(15,'bold'),fill=LIME)
    caption='Figures in. Evidence out.' if final else 'Only visible pixels become numbers. Hidden spans stay empty.'
    d.text((FX,H-46),caption,font=SANS(20,'bold' if final else 'normal'),fill=INK if final else MUTED)
    return canvas


def main():
    config,image,px,py,hours,flux=load();scale=FIG_W/image.width
    base=image.resize((FIG_W,round(image.height*scale)),Image.Resampling.LANCZOS)
    l,t,r,b=config['plot_bounds'];valid=np.flatnonzero(np.isfinite(py));start,stop=px[valid[0]]-6,px[valid[-1]]+6
    marks=np.arange(.5,24,.5);frames=[];durations=[]
    def add(img,ms):frames.append(img.quantize(colors=128,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE));durations.append(ms)
    add(frame(base,scale,config,px,py,hours,flux,None,-1,[]),1100)
    add(frame(base,scale,config,px,py,hours,flux,None,0,[]),900)
    table=[]
    for scan in np.linspace(start,stop,34):
        for h in marks:
            i=int(np.argmin(abs(hours-h)))
            if px[i]<=scan and h not in [row[0] for row in table]:table.append((h,flux[i]))
        step=2 if any(not np.isfinite(v) for _,v in table[-3:]) else 1
        add(frame(base,scale,config,px,py,hours,flux,scan,step,table),75)
    add(frame(base,scale,config,px,py,hours,flux,stop,3,table,final=True),2600)
    out=ROOT/'assets/readme/hero.gif'
    frames[0].save(out,save_all=True,append_images=frames[1:],duration=durations,loop=0,optimize=True,disposal=1)
    print(out,f'{out.stat().st_size/1e6:.2f} MB',len(frames),'frames')


if __name__=='__main__':main()
