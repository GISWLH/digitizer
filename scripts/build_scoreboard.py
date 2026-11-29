"""README scoreboard: every published score, grouped by what it was checked against.

Reads the frozen result files; failing cases are drawn, not dropped. Run after
the validators and build_showcase.py. Writes assets/readme/scoreboard.png.
"""
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[1]
INK='#142723';MUTED='#5f7069';PAPER='#f7f6ef';PASS='#0089de';SOFT='#a9d4f0';RULE='#d9ded6'
# Held-out stress means from references/robustness.md (seeds 3-4); no result file is committed.
STRESS=[('Default reviewed config',28.3),('Opt-in robust options',87.1)]


def rows():
    load=lambda p:json.loads((ROOT/p).read_text())
    reg=load('benchmarks/results.json');flux={c['id']:c for c in load('benchmarks/flux/results.json')['cases']}
    ai={c['id']:c for c in load('benchmarks/ai/results.json')['cases']};p01=load('docs/cases/p01/metrics.json')
    title={c['id']:c['title_en'] for c in load('benchmarks/flux/manifest.json')}
    groups=[('Frozen regression · 8 synthetic + 3 manuscript tasks',[(f"11 tasks, macro ({sum(c['accuracy_pct']>=90 for c in reg['cases'])}/11 ≥ 90%)",reg['macro_accuracy_pct'])]),
        ('Real paper · author data workbook',[('p01 · Nature Medicine heatmap, 672 cells',p01['accuracy_pct'])]),
        ('Real paper · independent PDF vector paths',[(f"{c} · {title[c]}",flux[c]['accuracy_pct']) for c in ['f04','f02','f03','f01']]+[('a03 · f04 Stein curve, AI-assisted',ai['a03']['accuracy_pct'])])]
    expert=[(f"{c} · {title[c]}",flux[c]['accuracy_pct']) for c in ['f05','f06','f07','f08'] if flux[c]['accuracy_pct'] is not None]
    if ai['a02']['accuracy_pct'] is not None:expert.append(('a02 · f05 winter, AI-assisted',ai['a02']['accuracy_pct']))
    if expert:groups.append(('Raster-only paper · blind expert re-digitization',expert))
    groups.append(('Stress · 17 figure types × 13 degradations, held out',STRESS))
    return groups


def main():
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyBboxPatch
    groups=rows();n=sum(len(g) for _,g in groups)+len(groups)
    with plt.rc_context({'font.family':'sans-serif','font.sans-serif':['Avenir Next','Helvetica Neue','DejaVu Sans']}):
        fig=plt.figure(figsize=(12,.36*n+1.5),dpi=200,facecolor=PAPER);H=.36*n+1.5
        ax=fig.add_axes([.43,.5/H,.5,(H-1.25)/H],facecolor=PAPER)
        fig.text(.03,1-.38/H,'Every published score, including the failures',fontsize=17,fontweight='bold',color=INK,va='center')
        fig.text(.03,1-.7/H,'Share of samples within 1% of the y-axis range (scatter: one-to-one F1; heatmap: rounding-aware). Missing samples count as misses.',fontsize=9.5,color=MUTED,va='center')
        y=0;labels=[]
        for name,items in groups:
            ax.text(-.75,y,name.upper(),transform=ax.get_yaxis_transform(),fontsize=8.2,fontweight='bold',color=MUTED,va='center',family='monospace');y+=1
            for label,value in items:
                ok=value>=90
                ax.add_patch(FancyBboxPatch((0,y-.28),value,.56,boxstyle='round,pad=0,rounding_size=.22',mutation_aspect=1/40,fc=PASS if ok else SOFT,ec='none'))
                text=f'{value:.1f}%' if name.startswith('Stress') else f'{value:.2f}%'
                ax.text(value+1,y,text+('' if ok else '  below 90%'),va='center',fontsize=9,color=INK,fontweight='bold' if ok else 'normal',bbox=dict(fc=PAPER,ec='none',pad=1.5))
                ax.text(-.73,y,label,transform=ax.get_yaxis_transform(),fontsize=9.3,color=INK,va='center');y+=1
        ax.axvline(90,color=INK,lw=1,ls=(0,(3,3)));ax.text(90.6,y-.55,'90% bar',ha='left',va='center',fontsize=8,color=INK)
        ax.set_xlim(0,100);ax.set_ylim(y-.4,-1);ax.set_yticks([]);ax.set_xticks([0,25,50,75,100]);ax.set_xticklabels(['0','25','50','75','100%'],fontsize=8,color=MUTED,family='sans-serif')
        ax.tick_params(length=0);ax.grid(axis='x',color=RULE,lw=.8);ax.set_axisbelow(True)
        for s in ax.spines.values():s.set_visible(False)
        out=ROOT/'assets/readme/scoreboard.png';out.parent.mkdir(parents=True,exist_ok=True);fig.savefig(out,facecolor=PAPER);plt.close(fig)
    print(out)


if __name__=='__main__':main()
