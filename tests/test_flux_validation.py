"""Guard the independent-score contract: gaps must reduce the denominator score."""
import importlib.util
from pathlib import Path
import pytest
spec=importlib.util.spec_from_file_location('validate_flux',Path(__file__).parents[1]/'scripts/validate_flux.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)

def test_vector_score_preserves_missing_samples():
 config={'plot_bounds':[0,0,400,100],'axes':{'x':{'anchors':[[0,0],[400,400]]},'y':{'anchors':[[0,100],[100,0]]}},'series':[{'name':'a'}]}
 reference=[{'series':'a','x_pixel':0,'y_pixel':50},{'series':'a','x_pixel':400,'y_pixel':50}]
 rows=[dict(series='a',x_pixel=x,y_pixel=50,y=50,status='observed') for x in range(401)]
 assert module.score_vectors(config,rows,reference)['accuracy_pct']==100
 result=module.score_vectors(config,rows[:201],reference)
 assert result['expected']==401
 assert result['matched']==201
 assert result['accuracy_pct']==pytest.approx(100*201/401)
 assert module.score_vectors(config,[],reference)['accuracy_pct']==0

def test_low_confidence_is_not_scored_as_valid():
 config={'plot_bounds':[0,0,400,100],'axes':{'x':{'anchors':[[0,0],[400,400]]},'y':{'anchors':[[0,100],[100,0]]}},'series':[{'name':'a'}]}
 reference=[{'series':'a','x_pixel':0,'y_pixel':50},{'series':'a','x_pixel':400,'y_pixel':50}]
 rows=[dict(series='a',x_pixel=x,y_pixel=50,y=50,status='low_confidence') for x in range(401)]
 assert module.score_vectors(config,rows,reference)['matched']==0

def test_expert_score_excludes_hidden_and_counts_missing():
 config={'plot_bounds':[0,0,400,100],'axes':{'x':{'anchors':[[0,0],[400,400]]},'y':{'anchors':[[0,100],[100,0]]}},'series':[{'name':'a'}]}
 reference=[dict(hour=h,flux_umol_m2_s=50,visible='yes',uncertainty_umol=.5) for h in (10,20,30)]+[dict(hour=40,flux_umol_m2_s='',visible='hidden',uncertainty_umol='')]
 rows=[dict(series='a',x=x,y=50.5 if x!=30 else None,status='observed' if x!=30 else 'gap') for x in range(401)]
 result=module.score_expert(config,rows,reference,'a')
 assert result['expected']==3 and result['matched']==2
 assert result['accuracy_pct']==pytest.approx(200/3)
 assert result['values_where_expert_hidden']==1
 rows[20]['y']=52
 assert module.score_expert(config,rows,reference,'a')['matched']==1
