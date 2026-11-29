"""Extract real FLUX figures first; only then read independent references.

PDF vector paths score plotted geometry, not raw-observation accuracy. The four
raster salt-marsh panels have no author data; they are scored against a blind
expert re-digitization, i.e. agreement between two operators. No new station admission.
"""
from pathlib import Path
import argparse,csv,json,sys
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from digitizer_core.engine import run,save_json,axes
from digitizer_core.masks import sha256

EXPERT_KIND='blind_expert_redigitization'
VISIBLE={'yes','visible'}  # the reviewer's CSVs spell the visible flag 'visible'

def score_vectors(config,records,reference):
 xa,ya=axes(config);yrange=abs(ya.value_at_pixel(config['plot_bounds'][1])-ya.value_at_pixel(config['plot_bounds'][3]));results=[]
 for series in config['series']:
  name=series['name'];truth=[r for r in reference if r['series']==name];tx=np.array([float(r['x_pixel']) for r in truth]);ty=np.array([float(r['y_pixel']) for r in truth]);order=np.argsort(tx);tx,ty=tx[order],ty[order]
  grid=np.linspace(max(tx.min(),config['plot_bounds'][0]),min(tx.max(),config['plot_bounds'][2]),401)
  # Query reference at the same integer columns actually extracted.
  pixels=np.rint(grid).astype(int);target=np.interp(pixels,tx,ty)
  idx={int(r['x_pixel']):r for r in records if r['series']==name and r['y'] is not None and r['status'] not in {'low_confidence','candidate_not_authorized'}}
  pred=np.array([idx.get(int(x),{}).get('y_pixel',np.nan) for x in pixels]);error=abs(pred-target)*abs(ya.value_at_pixel(1)-ya.value_at_pixel(0))/yrange;present=np.isfinite(pred)
  hits=int(np.sum(error<=.01));results.append(dict(series=name,expected=401,matched=hits,extracted=int(present.sum()),accuracy_pct=100*hits/401,coverage_pct=100*float(present.mean()),nmae_pct=100*float(np.mean(error[present])) if present.any() else None))
 return dict(accuracy_pct=float(np.mean([r['accuracy_pct'] for r in results])),coverage_pct=float(np.mean([r['coverage_pct'] for r in results])),expected=sum(r['expected'] for r in results),matched=sum(r['matched'] for r in results),series=results)

def score_expert(config,records,reference,series_name):
 """Compare at the expert's sample hours in data units; expert-hidden positions are excluded."""
 xa,ya=axes(config);yrange=abs(ya.value_at_pixel(config['plot_bounds'][1])-ya.value_at_pixel(config['plot_bounds'][3]))
 column=abs(xa.value_at_pixel(1)-xa.value_at_pixel(0))
 rows=[r for r in records if r['series']==series_name];xs=np.array([float(r['x']) for r in rows])
 valid=np.array([r['y'] not in (None,'') and r['status'] not in {'low_confidence','candidate_not_authorized'} for r in rows])
 def nearest(h):
  i=int(np.argmin(abs(xs-h)));return float(rows[i]['y']) if valid[i] and abs(xs[i]-h)<=column else None
 visible=[r for r in reference if r['visible'] in VISIBLE];hidden=[r for r in reference if r['visible']=='hidden']
 error=np.array([np.nan if (v:=nearest(float(r['hour']))) is None else abs(v-float(r['flux_umol_m2_s'])) for r in visible])
 present=np.isfinite(error);hits=int(np.sum(error[present]/yrange<=.01))
 uncertainty=[float(r['uncertainty_umol']) for r in visible if r.get('uncertainty_umol')]
 return dict(accuracy_pct=100*hits/len(visible),expected=len(visible),matched=hits,extracted=int(present.sum()),coverage_pct=100*float(present.mean()),
  nmae_pct=100*float(np.mean(error[present]))/yrange if present.any() else None,median_abs_error=float(np.median(error[present])) if present.any() else None,
  max_abs_error=float(np.max(error[present])) if present.any() else None,strict_quarter_pct_hits=int(np.sum(error[present]/yrange<=.0025)),
  tolerance=.01*yrange,expert_hidden=len(hidden),values_where_expert_hidden=sum(nearest(float(r['hour'])) is not None for r in hidden),
  expert_median_uncertainty=float(np.median(uncertainty)) if uncertainty else None)

def card_score(case,result):
 if result['accuracy_pct'] is None:return None
 label='agreement with blind expert re-digitization · ±1% of y-range' if case['reference_kind']==EXPERT_KIND else 'vs independent PDF vector paths · ±1% of y-range'
 return dict(value=result['accuracy_pct'],label=label)

def render_evidence(folder, out, config, case, result=None, reference_points=None):
 import matplotlib
 matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 from PIL import Image
 sys.path.insert(0,str(ROOT/'scripts'));from evidence_card import render_card
 with (out/'data.csv').open() as f: rows=list(csv.DictReader(f))
 prov=json.loads((folder/'provenance.json').read_text())
 original=Image.open(out/'original.png').convert('RGB')
 width=original.width;height=max(original.height,480)
 with plt.rc_context({'font.size':11,'axes.spines.top':False,'axes.spines.right':False,'axes.labelcolor':'#344b43','text.color':'#142723','xtick.color':'#63716c','ytick.color':'#63716c','axes.edgecolor':'#b9c5be'}):
  fig,ax=plt.subplots(figsize=(width/150,height/150),dpi=150)
  for series in config['series']:
   data=[r for r in rows if r['series']==series['name']]
   ax.plot([float(r['x']) for r in data],[float(r['y']) if r['y'] else np.nan for r in data],color=series['color'],lw=1.2,label=series['name'].replace('_',' '))
  xa,ya=axes(config);l,t,r,b=config['plot_bounds'];ax.set_xlim(xa.value_at_pixel(l),xa.value_at_pixel(r));ax.set_ylim(ya.value_at_pixel(b),ya.value_at_pixel(t))
  ax.set_xlabel('Hour of day' if prov['x_semantics'].startswith('Hour') else 'Unwrapped Julian day (2004 to 2005)')
  ax.set_ylabel(config['unit']);ax.set_title(case['title_en'],loc='left',fontweight='bold',pad=15)
  ax.grid(alpha=.15);ax.legend(frameon=False,fontsize=9,loc='upper center',bbox_to_anchor=(.5,-.25),ncol=2)
  fig.tight_layout();fig.savefig(out/'recreated.png',facecolor='white');plt.close(fig)
 series=[]
 for s in config['series']:
  data=[r for r in rows if r['series']==s['name']]
  series.append((s['name'].replace('_',' '),s['color'],[float(r['x_pixel']) for r in data],[float(r['y_pixel']) if r['y_pixel'] else np.nan for r in data]))
 meta=dict(tag=f"{case['id']} · real FLUX paper · {case['kind']}",title=case['title_en'],source=f"{prov['authors']} ({prov['year']}) · {config['figure']} · doi:{prov['doi']} · {prov['license']}")
 numeric=sum(1 for r in rows if r['y'])
 render_card(out/'comparison.png',original,series,config.get('exclusions',[]),meta,card_score(case,result or {'accuracy_pct':None}),reference_points,
  footer=f"{numeric} numeric samples  ·  input sha256 {(result or {}).get('input_sha256','')[:12]}")

def main():
 p=argparse.ArgumentParser();p.add_argument('--require-90',action='store_true');p.add_argument('--cases',nargs='*');a=p.parse_args();results=[]
 for case in json.loads((ROOT/'benchmarks/flux/manifest.json').read_text()):
  cid=case['id']
  if a.cases and cid not in a.cases:continue
  folder=ROOT/'benchmarks/flux'/cid;out=ROOT/'runs/flux'/cid
  records,report=run(folder/'config.json',out)
  # Deliberately opened only AFTER extraction.
  config=json.loads((folder/'config.json').read_text());prov=json.loads((folder/'provenance.json').read_text())
  result=dict(id=cid,metric='PDF vector geometry: within 1% y-axis range; missing = miss',reference_kind=case['reference_kind'],accuracy_pct=None,source_doi=prov['doi'],license=prov['license'],input_sha256=report['image_sha256'],csv_sha256=report['csv_sha256'],config_sha256=report['config_sha256'],numeric_rows=report['numeric_rows'],source_data_semantics=prov['source_data_semantics'])
  if case['reference_kind']=='independent_pdf_vector_geometry':
   assert sha256(folder/'reference.csv')==prov['reference_sha256'], 'Reference snapshot hash mismatch'
   with (folder/'reference.csv').open() as f:reference=list(csv.DictReader(f))
   result.update(score_vectors(config,records,reference));result['reference_sha256']=sha256(folder/'reference.csv')
   raw,_=run(folder/'config.json',out/'unmasked',ignore_exclusions=True);result['unmasked']=score_vectors(config,raw,reference)
  points=None
  if case['reference_kind']==EXPERT_KIND:
   path=folder/'expert_reference.csv'
   assert sha256(path)==prov['reference_sha256'], 'Expert reference hash mismatch'
   with path.open() as f:reference=list(csv.DictReader(f))
   result.update(score_expert(config,records,reference,config['series'][0]['name']));result['metric']='Blind expert re-digitization: within 1% y-axis range; missing = miss; expert-hidden positions excluded'
   result['reference_sha256']=prov['reference_sha256'];result['accuracy_note']=prov['accuracy_note']
   left,top=prov['crop_image_pixels'][:2];points=[(float(r['pixel_x'])-left,float(r['pixel_y'])-top) for r in reference if r['visible'] in VISIBLE]
  elif case['reference_kind']!='independent_pdf_vector_geometry':result['metric']='Unscored: no independent numerical reference';result['accuracy_note']=prov['accuracy_note']
  render_evidence(folder,out,config,case,result,points)
  save_json(out/'metrics.json',result);results.append(result);print(cid, f"{result['accuracy_pct']:.2f}%" if result['accuracy_pct'] is not None else 'UNSCORED',report['numeric_rows'],'numeric rows',flush=True)
 scored=[r for r in results if r['accuracy_pct'] is not None]
 summary=dict(protocol='flux-pdf-geometry-v1',cases=results,scored_cases=len(scored),unscored_cases=len(results)-len(scored),macro_accuracy_pct=float(np.mean([r['accuracy_pct'] for r in scored])) if scored else None,scope='Assisted development examples. PDF path geometry is independent of raster tracing, but is not raw author observation data. Reco/GEP include partitioned estimates. Salt-marsh panels are scored against a blind expert re-digitization of the same raster, which measures inter-operator agreement, not author-data accuracy.')
 save_json(ROOT/'runs/flux/summary.json',summary)
 if a.require_90 and any(r['accuracy_pct']<90 for r in scored):raise SystemExit(1)
if __name__=='__main__':main()
