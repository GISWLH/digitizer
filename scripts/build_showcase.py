"""Publish evidence artifacts; editorial READMEs and Excalidraw assets stay editable."""
from pathlib import Path
import json,shutil,sys
from PIL import Image,ImageDraw,ImageFont,ImageOps
from matplotlib.font_manager import findfont
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from digitizer_core.engine import save_json
from digitizer_core.grid import extract_grid
TITLES={'s02':'同色交叉线 × 内嵌图例','s03':'阶梯线 × 不可见遮挡','s06':'密集重叠散点','s08':'低清 JPEG × 压缩伪影','r01':'海洋热输送 × 图例与注释','r02':'多系列曲线 × 置信带','r03':'同色散点 × 拟合曲线','p01':'Nature Medicine · 672 格热图'}
ORDER=['f04','f05','f06','f07','f08','f01','f02','f03','r01','r03','s02','s08','s06','p01','r02','s03']

def public_report(value):
 if isinstance(value,dict):return {k:public_report(v) for k,v in value.items()}
 if isinstance(value,list):return [public_report(v) for v in value]
 if isinstance(value,str) and value.startswith(str(ROOT)):return str(Path(value).relative_to(ROOT))
 return value

def grid_board(path,title,subtitle,panels,columns=3):
 INK='#203b33';PAPER='#f7f7ef';MUTED='#60786e';ACCENT='#d5ecb8'
 FONT=findfont('DejaVu Sans');BOLD=findfont('DejaVu Sans:weight=bold')
 cellw,cellh=580,440;gap=20;margin=30;top=135
 rows=(len(panels)+columns-1)//columns
 canvas=Image.new('RGB',(margin*2+columns*cellw+(columns-1)*gap,top+rows*cellh+(rows-1)*gap+45),PAPER)
 draw=ImageDraw.Draw(canvas)
 draw.text((margin,25),title,font=ImageFont.truetype(BOLD,32),fill=INK)
 draw.text((margin,78),subtitle,font=ImageFont.truetype(FONT,18),fill=MUTED)
 for i,(label,detail,img) in enumerate(panels):
  x=margin+(i%columns)*(cellw+gap);y=top+(i//columns)*(cellh+gap)
  draw.rounded_rectangle((x,y,x+cellw,y+cellh),radius=14,fill='white',outline='#d5ded3',width=2)
  draw.rounded_rectangle((x+14,y+14,x+52,y+49),radius=7,fill=ACCENT)
  draw.text((x+23,y+20),str(i+1),font=ImageFont.truetype(BOLD,20),fill=INK)
  draw.text((x+64,y+19),label,font=ImageFont.truetype(BOLD,21),fill=INK)
  draw.text((x+17,y+60),detail,font=ImageFont.truetype(FONT,15),fill=MUTED)
  im=img if isinstance(img,Image.Image) else Image.open(img).convert('RGB')
  thumb=ImageOps.contain(im,(cellw-28,cellh-105),Image.Resampling.LANCZOS)
  canvas.paste(thumb,(x+(cellw-thumb.width)//2,y+94+(cellh-105-thumb.height)//2))
 draw.text((margin,canvas.height-28),'plotback  /  original evidence + calibrated grid + reproducible measurements',font=ImageFont.truetype(FONT,14),fill=MUTED)
 canvas.save(path)

def main():
 summary=json.loads((ROOT/'runs/benchmark/summary.json').read_text());flux=json.loads((ROOT/'runs/flux/summary.json').read_text())
 if summary['case_count']!=11 or len(flux['cases'])!=8:raise ValueError('Run all regression and FLUX cases first.')
 manifest={c['id']:c for c in json.loads((ROOT/'benchmarks/manifest.json').read_text())+json.loads((ROOT/'benchmarks/flux/manifest.json').read_text())};cases=[]
 for case in flux['cases']+summary['cases']+[json.loads((ROOT/'runs/paper/p01/metrics.json').read_text())]:
  cid=case['id']
  if cid not in ORDER:continue
  source=ROOT/('runs/flux/'+cid if cid.startswith('f') else 'runs/paper/p01' if cid=='p01' else 'runs/benchmark/'+cid);dest=ROOT/'docs/cases'/cid;dest.mkdir(parents=True,exist_ok=True)
  for name in ['source.png','original.png','legend-overlay.png','exclusion-mask.png','overlay.png','recreated.png','comparison.png','data.csv','metrics.json']:
   shutil.copy2(source/name,dest/name)
  save_json(dest/'report.json',public_report(json.loads((source/'report.json').read_text())))
  if cid=='p01':shutil.copy2(source/'source-comparison.csv',dest/'source-comparison.csv')
  extra={}
  if cid.startswith('f'):
   prov=json.loads((ROOT/'benchmarks/flux'/cid/'provenance.json').read_text());save_json(dest/'provenance.json',prov)
   extra=dict(context_image=prov.get('context_image'),group='flux',doi=prov['doi'],license=prov['license'],title_en=manifest[cid]['title_en'],title_ja=manifest[cid]['title_ja'])
  cases.append(dict(id=cid,title=manifest[cid]['title'] if cid.startswith('f') else TITLES[cid],kind='heatmap' if cid=='p01' else manifest[cid]['kind'],source_label='FLUX 论文' if cid.startswith('f') else '论文' if cid=='p01' else '合成回归' if cid.startswith('s') else '书稿',metrics=case,**extra))
 # Only explicitly retired showcase folders are removed. Fixtures remain in benchmarks.
 for cid in ['s01','s04','s05','s07']:
  if (ROOT/'docs/cases'/cid).exists():shutil.rmtree(ROOT/'docs/cases'/cid)
 shutil.copytree(ROOT/'benchmarks/flux/context',ROOT/'docs/cases/context',dirs_exist_ok=True)
 cases.sort(key=lambda c:ORDER.index(c['id']))
 save_json(ROOT/'docs/cases.json',dict(macro_accuracy_pct=summary['macro_accuracy_pct'],flux_summary=flux,cases=cases))
 save_json(ROOT/'benchmarks/results.json',summary);save_json(ROOT/'benchmarks/flux/results.json',flux);(ROOT/'docs/.nojekyll').touch()
 grid_dest=ROOT/'docs/grid';grid_dest.mkdir(parents=True,exist_ok=True)
 extract_grid(ROOT/'benchmarks/cases/p01/config.json',ROOT/'runs/grid/p01')
 for name in ['original.png','grid-overlay.png','grid.csv','grid-report.json','recreated.png']:
  shutil.copyfile(ROOT/'runs/grid/p01'/name,grid_dest/name)
 grid_board(grid_dest/'process.png','Heatmap grid  /  32 rows x 21 columns','672 cells = 578 numeric estimates + 94 saturated intervals. Original colours are never recoloured.',[
  ('Original heatmap','Nature Medicine, Fig. 4c / CC BY 4.0',grid_dest/'original.png'),
  ('Calibrated cell grid','Labels, cell boundaries and colourbar retained',grid_dest/'grid-overlay.png'),
  ('Extracted cells','MAE 0.00329; rounding-aware 98.79%; raw 84.60%',grid_dest/'recreated.png')])
 print(f'Published {len(cases)} cards, including 8 FLUX panels, plus 672-cell grid evidence. READMEs and design sources preserved.')
if __name__=='__main__':main()
