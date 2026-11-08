"""Focused checks of the isolated response diagnostic, outside production."""
import json
import numpy as np
import pytest
from scipy.special import ndtr
from lz_eft2024_non_gaussian import EFTLatentResponse,conditional_components,band_statistics,ROOT
from lz_non_gaussian_fixed_20261025 import ec_components,ec_log_kernel,const_tensor
from dm_discovery.lz_response_latent import detector_components
from dm_discovery.lz_2d_approx import gaussian_bins

@pytest.mark.parametrize('energy',[2.05,10.04,64.62,67.3])
def test_identity_charge_mapping_matches_independent_base(energy):
 row=EFTLatentResponse().parameters('ER',[energy])[0]
 m,c,w=ec_components(row,1.);a,b,d=detector_components(row)
 np.testing.assert_allclose(m,a,rtol=2e-14);np.testing.assert_allclose(c,b,rtol=2e-14,atol=1e-8);np.testing.assert_array_equal(w,d)

@pytest.mark.parametrize('ratio',[.7658875938635054,.9,1.000806048464218])
def test_quanta_conservation_and_probability_normalization(ratio):
 row=EFTLatentResponse().parameters('ER',[10.04])[0];m,c,w=ec_components(row,ratio)
 np.testing.assert_allclose(m[:,0]/.110+m[:,1]/34.5,row[0]+row[1],rtol=3e-15)
 p=gaussian_bins(m,c,[-np.inf,20,50,100,np.inf],[-np.inf,100,1000,10000,np.inf],48)
 np.testing.assert_allclose(np.einsum('i,ijk->jk',w,p).sum(),1.,atol=1e-12)

def test_invalid_charge_ratio_is_rejected_not_clipped():
 row=EFTLatentResponse().parameters('ER',[10.04])[0]
 with pytest.raises(NotImplementedError):ec_components(row,20.)
 with pytest.raises(ValueError):ec_components(row,0.)

@pytest.mark.parametrize('kind',['ER','NR'])
def test_conditional_cdf_normalization_order_and_numerical_refinement(kind):
 r=EFTLatentResponse();w,m,sd,space=conditional_components(r,kind,540.,step=1.)
 yy=np.linspace(2.5,5.5,25);p=np.array([w@ndtr((10**y-m)/sd) for y in yy])
 assert np.all(np.diff(p)>=0) and abs(w.sum()-1)<1e-12
 a=band_statistics(r,kind,540.,step=1.);b=band_statistics(r,kind,540.,step=.5)
 assert a['q10']<a['median']<a['q90']
 assert max(abs(a[k]-b[k]) for k in ('mean','q10','q90'))<.002
 assert not a['paper_sigma_definition_confirmed']

def test_fixed_gain_tensor_is_constant_and_positive():
 logs=np.array([[-10.,-20.],[-700.,-3.]]);t=const_tensor(logs)
 for z in ([0,0],[2,-3],[-4,4]):
  v,d=t.evaluate(z);np.testing.assert_allclose(v,np.exp(logs));np.testing.assert_array_equal(d,0.)

def test_source_hash_and_no_undeclared_extrapolation():
 r=EFTLatentResponse();assert r.sha256!=EFTLatentResponse(panel_width=.0625).sha256
 with pytest.raises(ValueError):r.parameters('NR',[701])
 with pytest.raises(ValueError):r.parameters('ER',[.5])

def test_saved_checks_are_not_official_tail_certificate():
 s=json.loads((ROOT/'benchmarks/lz_non_gaussian_20261025/audit_v2/summary.json').read_text())
 assert s['status']=='numerical_checks_passed' and all(v['passed'] for v in s['mc'])
 assert s['official_reproduction'] is False and s['global_pvalue'] is None
 assert s['experimental_calibration'] is False

def test_parallel_chunk_matches_serial_and_canonicalizes_defaults(tmp_path):
 from concurrent.futures import ThreadPoolExecutor
 from lz_non_gaussian_parallel_prepare_20261025 import ParallelResponse
 x=[500,525,550];y=[3.9,3.95,4.,4.05];energies=[70.,80.]
 direct=EFTLatentResponse().kernel('ER',energies,x,y,order=24,logarithmic=True)
 with ThreadPoolExecutor(max_workers=2) as pool:
  r=ParallelResponse();r.pool=pool;r.directory=tmp_path
  a=r.kernel('ER',energies,x,y,order=24,logarithmic=True)
  b=r.kernel('ER',energies,x,y,order=24,g1=.110,g2=34.5,width=1.,logarithmic=True)
  np.testing.assert_array_equal(a,direct);np.testing.assert_array_equal(a,b)
  assert len(r.cache)==1 and len(list(tmp_path.glob('*.npy')))==1
