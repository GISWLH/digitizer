"""Two-panel evidence card: the paper figure, and the CSV redrawn over its ghost.

Everything on the right panel is drawn from data.csv pixel columns; the faded
original underneath only shows registration. Empty spans are shaded, never joined.
"""
from pathlib import Path
import numpy as np
from PIL import Image

INK='#142723';MUTED='#5f7069';LINE='#d9ded6';PAPER='#f7f6ef';PINK='#f54a8b';LIME='#d9f99d';GREY='#9aa59f'
SANS=['Avenir Next','Helvetica Neue','DejaVu Sans'];MONO=['Menlo','DejaVu Sans Mono']


def _runs(mask):
    """Contiguous True runs as (start, stop) index pairs."""
    edges=np.diff(np.r_[0,mask.astype(int),0]);return list(zip(np.flatnonzero(edges==1),np.flatnonzero(edges==-1)))


def render_card(path,original,series,exclusions,meta,score=None,reference=None,footer=''):
    """series: [(name, colour, x_pixels, y_pixels or nan)]; reference: [(x_pixel, y_pixel)] or None.

    meta: dict(tag, title, source). score: dict(value, label) or None for unscored.
    """
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyBboxPatch,Polygon,Rectangle
    import matplotlib.patheffects as pe
    image=Image.open(original).convert('RGB') if not isinstance(original,Image.Image) else original.convert('RGB')
    w,h=image.size;ghost=np.asarray(image.convert('L').convert('RGB')).astype(float);ghost=255-(255-ghost)*.22
    W=12.0;pad=.32;gap=.28;pw=(W-2*pad-gap)/2;ph=pw*h/w;head=1.18;foot=.42;H=head+ph+.62+foot
    with plt.rc_context({'font.family':'sans-serif','font.sans-serif':SANS,'font.monospace':MONO}):
        fig=plt.figure(figsize=(W,H),dpi=200,facecolor=PAPER)
        def ax_at(x,y,ww,hh):return fig.add_axes([x/W,y/H,ww/W,hh/H])
        fig.text(pad/W,1-.34/H,meta['tag'].upper(),family='monospace',fontsize=8.5,color=MUTED,va='center')
        fig.text(pad/W,1-.66/H,meta['title'],fontsize=17,fontweight='bold',color=INK,va='center')
        fig.text(pad/W,1-.96/H,meta['source'],fontsize=9.5,color=MUTED,va='center')
        # Score chip: unscored stays visibly grey rather than borrowing a number.
        # Chip drawn in inches so its corners stay round at any aspect.
        scored=score is not None and score.get('value') is not None
        good=scored and score['value']>=90;cw,ch=3.3,.82;cx,cy=W-pad-cw,H-1.06
        fig.patches.append(FancyBboxPatch((cx,cy),cw,ch,boxstyle='round,pad=0,rounding_size=.12',fc=LIME if good else '#fde7ef' if scored else '#eceee9',ec='none',transform=fig.dpi_scale_trans))
        fig.text((cx+.2)/W,(cy+ch*.6)/H,f"{score['value']:.2f}%" if scored else 'UNSCORED',fontsize=19 if scored else 15,fontweight='bold',color=INK,va='center')
        fig.text((cx+.2)/W,(cy+ch*.24)/H,(score or {}).get('label','no independent numerical reference'),fontsize=7.6,color=INK if scored else MUTED,va='center')
        top=H-head-.34
        for i,label in enumerate(['PAPER FIGURE','REBUILT FROM data.csv']):
            fig.text((pad+i*(pw+gap))/W,(top+.12)/H,f"{i+1}  {label}",family='monospace',fontsize=8.5,color=INK,fontweight='bold',va='bottom')
        left=ax_at(pad,top-ph,pw,ph);right=ax_at(pad+pw+gap,top-ph,pw,ph)
        for ax in (left,right):
            ax.set_xlim(0,w);ax.set_ylim(h,0);ax.set_xticks([]);ax.set_yticks([])
            for s in ax.spines.values():s.set_color(LINE);s.set_linewidth(1)
        left.imshow(image,extent=(0,w,h,0),interpolation='lanczos')
        right.imshow(ghost.astype(np.uint8),extent=(0,w,h,0),interpolation='lanczos')
        for ex in exclusions:
            if ex.get('type','rectangle')=='rectangle':l,t,r,b=ex['bounds'];points=[(l,t),(r,t),(r,b),(l,b)]
            else:points=[tuple(p) for p in ex['points']]
            left.add_patch(Polygon(points,closed=True,fc='none',ec=PINK,lw=1.4,ls=(0,(4,3))))
            right.add_patch(Polygon(points,closed=True,fc=(.96,.29,.55,.08),ec=PINK,lw=1.2,ls=(0,(4,3)),hatch='////'))
            label='legend masked' if 'legend' in ex.get('reason','').lower() else 'masked'
            right.text(min(p[0] for p in points),min(p[1] for p in points)-6,label,fontsize=7,color=PINK,va='bottom',fontweight='bold')
        halo=[pe.Stroke(linewidth=3.6,foreground='white'),pe.Normal()]
        gaps=0
        for name,colour,xs,ys in series:
            xs=np.asarray(xs,float);ys=np.asarray(ys,float);ok=np.isfinite(ys)
            if not ok.any():continue
            first,last=np.flatnonzero(ok)[[0,-1]]
            for a,b in _runs(~ok[first:last+1]):
                a+=first;b+=first;gaps+=1
                # Single-column dropouts already show as line breaks; shade wider spans only.
                if b-a>=4:right.axvspan(xs[a]-.5,xs[b-1]+.5,color=PINK,alpha=.16,lw=0)
            right.plot(xs,np.where(ok,ys,np.nan),color=colour,lw=1.7,solid_capstyle='round',path_effects=halo,label=name)
        if reference is not None and len(reference):
            rx,ry=np.asarray(reference,float).T
            right.scatter(rx,ry,s=11,marker='o',fc='white',ec=PINK,lw=1.1,zorder=5,label='blind expert picks')
        handles=[plt.Line2D([],[],color=c,lw=2.2) for _,c,_,_ in series];names=[n for n,_,_,_ in series]
        if reference is not None and len(reference):handles.append(plt.Line2D([],[],marker='o',ls='',mfc='white',mec=PINK,ms=4.5));names.append('blind expert picks')
        handles.append(Rectangle((0,0),1,1,fc=PINK,alpha=.25));names.append('empty by design')
        fig.legend(handles,names,loc='center left',bbox_to_anchor=((pad+pw+gap)/W,(top-ph-.22)/H),ncol=len(names),frameon=False,fontsize=8,handlelength=1.6,columnspacing=1.4,labelcolor=MUTED)
        fig.text(pad/W,(foot*.55)/H,footer,family='monospace',fontsize=7.5,color=MUTED,va='center')
        fig.text((W-pad)/W,(foot*.55)/H,'digitizer  ·  figures in, evidence out',family='monospace',fontsize=7.5,color=MUTED,va='center',ha='right')
        fig.savefig(path,facecolor=PAPER);plt.close(fig)
    return gaps
