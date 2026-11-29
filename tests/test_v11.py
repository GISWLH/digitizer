import json
import math
import re
import numpy as np
import pytest
from PIL import Image, ImageDraw
from digitizer_core import __version__
from digitizer_core.masks import sha256, mask_record, load_mask, MaskMismatch
from digitizer_core.engine import run
from digitizer_core.joint import trace_joint
from digitizer_core.style import style_evidence
from digitizer_core.sanity import trace_sanity, reference_check, span_coverage
from digitizer_core.timeaxis import day_number, iso_day, period_count
from digitizer_core.provenance import engine_tag, provenance
from digitizer_core.preflight import preflight
from digitizer_core.anchors import suggest_anchors


def write(tmp_path, image, **config):
    path=tmp_path/'input.png';image.save(path)
    base=dict(image='input.png',image_sha256=sha256(path),image_size=list(image.size),reviewed=True,review_note='Fixture calibration',
        kind='line',plot_bounds=[10,10,230,150],exclusions=[],
        axes={'x':{'anchors':[[10,0],[230,100]]},'y':{'anchors':[[150,0],[10,100]]}})
    base.update(config);cfg=tmp_path/'config.json';cfg.write_text(json.dumps(base));return cfg


def x_crossing():
    """Same-colour solid and dashed curves crossing once, as in the s02 regression case."""
    im=Image.new('RGB',(240,160),'white');d=ImageDraw.Draw(im)
    xs=np.arange(15,226);solid=40+0.45*(xs-15);dashed=135-0.45*(xs-15)
    d.line(list(zip(xs,solid)),fill='#222222',width=3)
    for i in range(0,len(xs)-1,10):d.line(list(zip(xs[i:i+6],dashed[i:i+6])),fill='#222222',width=2)
    return im,dict(zip(xs.tolist(),solid.tolist()))


def test_every_output_names_the_engine_version(tmp_path):
    assert re.fullmatch(rf"digitizer_core/{re.escape(__version__)}(\+[0-9a-f]+(\.dirty)?)?",engine_tag())
    assert provenance('line_trace/unmix')['route']=='line_trace/unmix'
    im=Image.new('RGB',(240,160),'white');ImageDraw.Draw(im).line([(20,80),(220,80)],fill='#2468b4',width=3)
    _,report=run(write(tmp_path,im,series=[dict(name='a',color='#2468b4')]),tmp_path/'out')
    assert report['engine_version']==__version__ and report['extraction_method']==engine_tag()


def test_mask_file_is_refused_on_other_pixels_or_another_frame(tmp_path):
    a=Image.new('RGB',(120,90),'white');ImageDraw.Draw(a).line([(10,40),(110,40)],fill='black',width=2)
    a.save(tmp_path/'a.png');a.save(tmp_path/'a_recoded.png',compress_level=1)
    record=mask_record(tmp_path/'a.png',[5,5,115,85],[dict(type='rectangle',bounds=[80,10,110,25],verified=True)])
    (tmp_path/'mask.json').write_text(json.dumps(record))
    regions,_=load_mask(tmp_path/'mask.json',tmp_path/'a_recoded.png',[5,5,115,85])  # same pixels, other bytes
    assert regions==record['regions']
    a.resize((240,180)).save(tmp_path/'rescaled.png')
    with pytest.raises(MaskMismatch) as err:load_mask(tmp_path/'mask.json',tmp_path/'rescaled.png',[5,5,115,85])
    assert err.value.code=='mask_image_mismatch'
    with pytest.raises(MaskMismatch,match='plot_bounds'):load_mask(tmp_path/'mask.json',tmp_path/'a.png',[6,5,115,85])
    (tmp_path/'legacy.json').write_text(json.dumps(dict(regions=record['regions'],plot_bounds=[5,5,115,85],reviewed=True)))
    with pytest.raises(MaskMismatch,match='no image fingerprint'):load_mask(tmp_path/'legacy.json',tmp_path/'a.png',[5,5,115,85])


def test_day_axis_reads_iso_day_of_year_and_tick_labels():
    start=day_number('2017-04-01')
    assert {day_number('2017-091'),day_number('91',2017),day_number('1-Apr',2017),day_number('Apr 1',2017)}=={start}
    assert iso_day(day_number('91.4',2017))=='2017-04-01' and period_count(start,day_number('2017-09-15'),'day')==168
    with pytest.raises(ValueError,match='year'):day_number('15-Apr')


def test_joint_tracking_keeps_identity_through_a_same_colour_crossing():
    im,truth=x_crossing();rgb=np.asarray(im).astype(float)
    score=np.clip((255-rgb.mean(axis=2))/220,0,1).astype(np.float32)
    out=trace_joint([score,score],(10,10,230,150),[(20,truth[20]),(20,135-0.45*5)])
    target=[p for p in out['tracks'][0]['path'] if p['y_pixel'] is not None]
    assert np.mean([abs(p['y_pixel']-truth[p['x_pixel']])<=1.5 for p in target if p['x_pixel'] in truth])>.97
    assert out['pairs'][0]['crossings']==1 and out['tracks'][0]['ambiguous_column_ratio']<.15
    with pytest.raises(ValueError,match='not on evidence'):trace_joint([score,score],(10,10,230,150),[(20,truth[20]),(20,100)])


def test_touch_at_a_vertex_is_reported_not_resolved():
    # Both arrive steeply and leave almost flat: neither pairing of entries and exits continues a line.
    im=Image.new('L',(240,160),0);d=ImageDraw.Draw(im)
    d.line([(15,40),(120,80),(225,85)],fill=255,width=3);d.line([(15,120),(120,80),(225,75)],fill=255,width=3)
    score=np.asarray(im,dtype=np.float32)/255
    out=trace_joint([score,score],(10,10,230,150),[(20,42),(20,118)])
    assert any(not e['resolved'] for e in out['events'])
    assert all(t['ambiguous_column_ratio']>.15 for t in out['tracks'])  # identity past the vertex is a coin toss
    # A seed past the last touch re-anchors identity there; the overlap itself stays ambiguous.
    anchored=trace_joint([score,score],(10,10,230,150),[[(20,42),(220,85)],[(20,118),(220,75)]])
    last=max(e['end_x'] for e in anchored['events'])
    for before,after in zip(out['tracks'],anchored['tracks']):
        assert after['ambiguous_column_ratio']<before['ambiguous_column_ratio']
        assert not any(p.get('identity_uncertain') for p in after['path'] if p['x_pixel']>last)


def test_line_style_separates_same_colour_curves(tmp_path):
    im=Image.new('RGB',(240,160),'white');d=ImageDraw.Draw(im)
    d.line([(15,50),(225,50)],fill='black',width=3)
    for x in range(15,225,18):d.line([(x,90),(x+11,90)],fill='black',width=3)
    for x in range(15,225,8):d.ellipse((x-1.5,128.5,x+1.5,131.5),fill='black')
    score=np.clip((255-np.asarray(im).astype(float).mean(axis=2))/255,0,1).astype(np.float32)
    rows={s:np.flatnonzero(style_evidence(score,(10,10,230,150),s)[0][:,100:140].max(axis=1)>.3) for s in ('solid','dashed','dotted')}
    assert set(rows['solid'])<={48,49,50,51,52} and set(rows['dashed'])<={88,89,90,91,92} and set(rows['dotted'])<={127,128,129,130,131,132}
    for style,y in (('dashed',90.5),('dotted',130)):
        out,report=run(write(tmp_path,im,colour_model='unmix',series=[dict(name='a',color='#000000',style=style)]),tmp_path/style)
        ys=[r['y_pixel'] for r in out if r['y'] is not None]
        assert ys and all(abs(v-y)<2 for v in ys)


def test_sanity_refuses_a_trace_that_could_follow_another_curve(tmp_path):
    im,_=x_crossing()
    rows,report=run(write(tmp_path,im,series=[dict(name='a',color='#222222')]),tmp_path/'single')
    assert report['details']['a']['trace_sanity']['failed']==['ambiguous_column_ratio']
    cfg=write(tmp_path,im,split_by='continuity',trace_sanity=dict(enforce=True),
              series=[dict(name='a',color='#222222',seed=[20,40]),dict(name='b',color='#222222',seed=[20,135-0.45*5])])
    rows,report=run(cfg,tmp_path/'joint')
    assert report['details']['trace_sanity_ok'] and sum(r['y'] is not None for r in rows if r['series']=='a')>180
    cfg=write(tmp_path,im,trace_sanity=dict(enforce=True),series=[dict(name='a',color='#222222')])
    rows,_=run(cfg,tmp_path/'enforced')
    assert all(r['y'] is None for r in rows) and {r['status'] for r in rows if r['y_pixel'] is not None}=={'withheld_trace_sanity'}


def test_sanity_checks_fragments_and_reference_aggregates():
    path=[dict(x_pixel=i,y_pixel=10.0 if i%3==0 else None) for i in range(100)]
    assert span_coverage(path)==pytest.approx(.34)
    verdict=trace_sanity(dict(path=path,coverage=.34))
    assert verdict['failed']==['span_coverage']
    ref=reference_check({'2017-04':[1.4,1.5,1.6],'2017-05':[5.0]},{'2017-04':1.5,'2017-05':3.3,'2017-06':4.0},.15)
    assert [r['ok'] for r in ref]==[True,False,False] and ref[2]['n']==0


def plot(kind):
    im=Image.new('RGB',(400,300),'white');d=ImageDraw.Draw(im)
    d.line([(50,20),(50,250),(380,250)],fill='black',width=2)
    for i in range(6):
        d.line([(50+i*60,250),(50+i*60,256)],fill='black',width=2);d.line([(44,250-i*40),(50,250-i*40)],fill='black',width=2)
    rng=np.random.default_rng(1)
    if kind!='line':
        pass
    if kind=='line':
        xs=np.arange(52,378,6);d.line(list(zip(xs,150+40*np.sin(xs/25)+rng.normal(0,8,len(xs)))),fill='#1f77b4',width=2)
    else:
        for x in rng.uniform(55,375,400 if kind!='line' else 0):
            y=250-(x-50)*.6+rng.normal(0,18);d.ellipse((x-3,y-3,x+3,y+3),outline='black')
        if kind=='scatter_fit':d.line([(50,250),(380,52)],fill='black',width=1)
    return im


def ocr(texts):
    return [dict(text=t,box=b) for t,b in texts]


def test_preflight_rejects_clouds_only_with_semantic_evidence(tmp_path):
    years=ocr([(str(2000+2*i),(40+i*60,262,62+i*60,276)) for i in range(6)]+[(str(i*20),(20,243-i*40,40,257-i*40)) for i in range(6)])
    line=preflight(plot('line'),None,years)
    assert (line['figure_type'],line['verdict'],line['has_time_axis'])==('line','digitize',True)
    numbers=ocr([(str(i*2),(44+i*60,262,56+i*60,276)) for i in range(6)]+[(str(i*2),(25,243-i*40,40,257-i*40)) for i in range(6)])
    cloud=plot('scatter')
    assert preflight(cloud,None,numbers+ocr([('R² = 0.94',(250,40,330,56))]))['verdict']=='reject'
    assert preflight(plot('scatter_fit'),None,numbers)['verdict']=='reject'   # a 1:1 line is evidence too
    assert preflight(cloud,None,numbers)['verdict']=='manual'   # geometry alone is not enough
    assert preflight(cloud,None,None)['verdict']!='reject'       # nor is anything without OCR


def test_anchor_suggestions_snap_to_ticks_and_flag_misreads():
    im=plot('line')
    items=ocr([(str(2000+2*i),(40+i*60,262,62+i*60,276)) for i in range(6)]
              +[(t,(20,243-i*40,40,257-i*40)) for i,t in enumerate(['0','20','40','90','80','100'])])  # '90' misread for 60
    out=suggest_anchors(im,(50,20,380,250),items)
    assert out['x']['spec']=='50.5:2000,110.5:2002,170.5:2004,230.5:2006,290.5:2008,350.5:2010'
    kept=[float(a.split(':')[1]) for a in out['y']['spec'].split(',')]
    assert out['y']['outliers']==1 and 90 not in kept and 60 not in kept and out['y']['r2']>.9999
