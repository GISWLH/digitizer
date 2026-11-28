import json
import math
import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFilter
from digitizer_core.masks import sha256
from digitizer_core.engine import run
from digitizer_core.calibration import FrameCalibration, calibration
from digitizer_core.colour import score_map, refine_colour, paper_colour
from digitizer_core.vertex import fit_vertices, stroke_width


def write(tmp_path, image, **config):
    path=tmp_path/'input.png';image.save(path)
    base=dict(image='input.png',image_sha256=sha256(path),image_size=list(image.size),reviewed=True,review_note='Fixture calibration',
        kind='line',plot_bounds=[10,10,230,150],exclusions=[],
        axes={'x':{'anchors':[[10,0],[230,100]]},'y':{'anchors':[[150,0],[10,100]]}})
    base.update(config);cfg=tmp_path/'config.json';cfg.write_text(json.dumps(base));return cfg


def test_unmix_recovers_blurred_stroke_that_rgb_radius_rejects(tmp_path):
    im=Image.new('RGB',(240,160),'white');ImageDraw.Draw(im).line([(20,80),(220,80)],fill='#2468b4',width=2)
    im=im.filter(ImageFilter.GaussianBlur(1.2))
    rgb_rows,_=run(write(tmp_path,im,series=[dict(name='a',color='#2468b4')]),tmp_path/'rgb')
    unmix_rows,_=run(write(tmp_path,im,colour_model='unmix',series=[dict(name='a',color='#2468b4')]),tmp_path/'unmix')
    seen=lambda rows:sum(r['y'] is not None for r in rows if 30<=r['x_pixel']<=210)
    assert seen(rgb_rows)==0 and seen(unmix_rows)==181
    assert all(abs(r['y_pixel']-80.5)<.6 for r in unmix_rows if r['y'] is not None)


def test_declared_lighter_series_is_not_target_evidence():
    im=Image.new('RGB',(200,120),'white');d=ImageDraw.Draw(im)
    d.line([(10,40),(190,40)],fill='#1f77b4',width=3);d.line([(10,80),(190,80)],fill='#6baed6',width=3)
    rgb=np.asarray(im)
    alone,_=score_map(rgb,'#1f77b4',(0,0,199,119))
    assert alone[80,100]>.3  # Without competition the lighter hue looks like faint target ink.
    score,evidence=score_map(rgb,'#1f77b4',(0,0,199,119),competitors=['#6baed6'])
    assert score[40,100]>.9 and score[80,100]==0 and evidence['competitor_rejected_pixels']>0


def test_refinement_follows_printed_ink_and_records_it():
    im=Image.new('RGB',(200,120),(250,245,230));ImageDraw.Draw(im).line([(10,60),(190,60)],fill=(48,96,122),width=4)
    rgb=np.asarray(im);bg=paper_colour(rgb,(0,0,199,119))
    refined,info=refine_colour(rgb,np.array([31.,119,180]),bg,np.ones(rgb.shape[:2],bool))
    assert info['status']=='refined' and info['max_angle_deg']>12 and np.allclose(refined,[48,96,122],atol=1)


def test_frame_calibration_inverts_a_rotated_axis_frame():
    a=math.radians(1.5);R=np.array([[math.cos(a),-math.sin(a)],[math.sin(a),math.cos(a)]])
    px=lambda x,y:np.array([100,500])+R@np.array([8*x,-4*y])  # 8 px per x unit, 4 px per y unit
    xa=[[*px(v,0),v] for v in (0,50,100)];ya=[[*px(0,v),v] for v in (0,50,100)]
    cal=FrameCalibration(xa,ya)
    assert cal.to_data(*px(37.5,81.25))==pytest.approx((37.5,81.25),abs=1e-6)
    assert cal.report()['rotation_deg']==pytest.approx(1.5,abs=1e-6)


def test_anchor_formats_cannot_be_mixed():
    config=dict(axes={'x':{'anchors':[[0,0,0],[10,0,1]]},'y':{'anchors':[[0,0],[10,1]]}})
    with pytest.raises(ValueError,match='both axes'):calibration(config)


def test_per_point_policy_keeps_markers_and_flags_only_the_residual(tmp_path):
    im=Image.new('RGB',(240,160),'white');d=ImageDraw.Draw(im)
    for x,y in [(40,40),(90,100),(140,60),(190,120)]:d.ellipse((x-6,y-6,x+6,y+6),fill='#2468b4')
    # 42 RGB units off-target: invisible to the primary pass (36), seen by the relaxed audit (48.6).
    d.ellipse((60,114,72,126),fill=(0x24+24,0x68+24,0xb4+24))
    series=[dict(name='a',color='#2468b4',marker='filled')]
    gated,_=run(write(tmp_path,im,kind='scatter',series=series),tmp_path/'series')
    assert len(gated)==4 and all(r['status']=='candidate_not_authorized' for r in gated)
    kept,_=run(write(tmp_path,im,kind='scatter',audit_policy='per_point',series=series),tmp_path/'point')
    assert sum(r['status']=='visible' and r['y'] is not None for r in kept)==4
    flagged=[r for r in kept if r['status']=='residual_review_required']
    assert len(flagged)==1 and flagged[0]['y'] is None and abs(flagged[0]['x_pixel']-66)<1.5 and abs(flagged[0]['y_pixel']-120)<1.5


def test_vertex_fit_recovers_daily_spikes_and_leaves_hidden_vertex_missing():
    rng=np.random.default_rng(3);xs=np.arange(12,228,3.0);ys=80+rng.normal(0,30,len(xs)).clip(-60,60)
    im=Image.new('L',(240,160),0);ImageDraw.Draw(im).line(list(zip(xs,ys)),fill=255,width=3)
    score=np.asarray(im)/255.0;paper=1-score
    hide=len(xs)//2;score[:,int(xs[hide])-1:int(xs[hide])+2]=0;paper[:,int(xs[hide])-1:int(xs[hide])+2]=0  # occluder
    assert stroke_width(score>=.3,(5,5,235,155))==pytest.approx(3,abs=1)
    out,info=fit_vertices(score,paper,(5,5,235,155),list(xs))
    assert out[hide]['y_pixel'] is None and out[hide]['status']=='vertex_hidden'
    fitted=[(o['y_pixel'],y) for i,(o,y) in enumerate(zip(out,ys)) if o['y_pixel'] is not None and abs(i-hide)>1]
    assert np.mean([abs(a-b)<=1.5 for a,b in fitted])>=.85


def test_neutral_ink_is_never_chromatic_evidence_but_printed_ink_is():
    im=Image.new('RGB',(200,120),(252,247,229));d=ImageDraw.Draw(im)
    d.line([(10,30),(190,30)],fill=(40,40,40),width=3)   # spine/gridline/text ink
    d.line([(10,80),(190,80)],fill=(48,96,122),width=3)  # print-desaturated blue
    score,evidence=score_map(np.asarray(im),'#1f77b4',(0,0,199,119))
    assert score[30,100]==0 and score[80,100]>.8 and evidence['neutral_rejected_pixels']>0


def test_weak_fringe_cannot_seed_a_trace_after_a_hidden_span(tmp_path):
    im=Image.new('RGB',(240,160),'white');d=ImageDraw.Draw(im)
    d.line([(15,60),(110,60)],fill='#ff7f0e',width=3)
    d.line([(140,120),(225,120)],fill=(255,206,163),width=1)  # faint orange fringe (alpha ~.38) only
    rows,report=run(write(tmp_path,im,colour_model='unmix',series=[dict(name='a',color='#ff7f0e')]),tmp_path/'out')
    assert all(r['y'] is None for r in rows if r['x_pixel']>=130)
    assert sum(r['y'] is not None for r in rows if 20<=r['x_pixel']<=105)==86
