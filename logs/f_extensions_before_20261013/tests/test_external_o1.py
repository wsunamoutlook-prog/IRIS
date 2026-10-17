import math
from pathlib import Path
import numpy as np
import pytest
from dm_discovery.external_o1 import (rate_by_element,support,nuclei,load_cresst,
                                     poisson_signal_upper)
from dm_discovery.lz_recast import o1_research_rate
from dm_discovery.schemas import Halo
from scipy.stats import poisson

ROOT=Path(__file__).resolve().parents[1]


def test_xenon_normalization_matches_existing_validated_kernel():
    e=np.array([20.,70.,100.,248.,400.,700.]); h=Halo()
    for d in [0.,200.,350.]:
        assert np.allclose(rate_by_element(e,'Xe',1000.,d,1e-7,h)['Xe'],
                           o1_research_rate(e,1000.,d,1e-7,1e-7,h),rtol=1e-13,atol=1e-30)


def test_heavy_target_intervals_and_light_target_closure():
    h=Halo()
    iodine=[r for r in support('CF3I',1000.,350.,h) if r['element']=='I'][0]
    assert iodine['energy_interval_keV'][0]>200
    assert all(r['energy_interval_keV'] is None for r in support('C3F8',1000.,350.,h))
    tungsten=[r for r in support('CaWO4',1000.,350.,h) if r['element']=='W']
    assert all(r['energy_interval_keV'][0]>80 for r in tungsten)
    assert len(tungsten)==5


def test_compound_stoichiometry_and_scaling():
    n=list(nuclei('CaWO4'))
    totals={k:sum(r['nuclei_per_kg'] for r in n if r['element']==k) for k in ['Ca','O','W']}
    assert totals['O']/totals['W']==pytest.approx(4)
    assert totals['Ca']/totals['W']==pytest.approx(1)
    h=Halo(); e=[100.,200.]
    a=rate_by_element(e,'CaWO4',1000,250,1e-7,h)['W']
    b=rate_by_element(e,'CaWO4',1000,250,-2e-7,h)['W']
    assert np.allclose(b,4*a,rtol=1e-14,atol=0)


def test_real_cresst_loader():
    d=load_cresst(ROOT/'data/external_crosscheck_20260923/cresst_files.zip')
    assert len(d['TUM40']['events'])==75
    assert len(d['Lise']['events'])==1949
    assert d['TUM40']['exposure_kg_day']==29.35
    assert d['Lise']['exposure_kg_day']==52.15


def test_conservative_poisson_inverse_and_rejections():
    assert poisson_signal_upper(0)==pytest.approx(math.log(10))
    for n in [1,75,1949]:
        assert poisson.cdf(n,poisson_signal_upper(n))==pytest.approx(.1,abs=2e-13)
    for n in [-1,1.5,True]:
        with pytest.raises(ValueError): poisson_signal_upper(n)
    with pytest.raises(ValueError): rate_by_element([0.],'Xe',1000,350,1e-7,Halo())
