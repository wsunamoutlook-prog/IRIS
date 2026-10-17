"""Published response formula vs independent explicit spin matrices."""
import numpy as np
import pytest
from dm_discovery.irreducible_response import labels,matrices,response,response_tensors,standard_coefficients
from dm_discovery.complete_nuclear import response as standard
from dm_discovery.f_nuclear import SpinBank
from pathlib import Path

@pytest.mark.parametrize('spin',[0,.5,1])
def test_all_five_currents_free_proton_spin_sum(spin):
    rng=np.random.default_rng(48102);q=np.array([.005,.03,.11,.3,.45]);v=.0013
    W=np.zeros((len(q),8,2,2));W[:,0]=W[:,1]=2/(16*np.pi);W[:,2]=4/(16*np.pi)
    for _ in range(4):
        c={key:rng.normal(size=(len(q),2))+1j*rng.normal(size=(len(q),2)) for key in labels(spin)}
        for x in c.values():x[:,1]=0
        a,b=response(c,q,W,.5,spin)
        for i,x in enumerate(q):
            H=sum(c[key][i,0]*mat for key,mat in matrices([0,0,x],[v,0,0],spin).items())
            np.testing.assert_allclose(a[i]+b[i]*v*v,np.sum(abs(H)**2)/(2*(2*spin+1)),rtol=2e-12)

@pytest.mark.parametrize('spin',[0,.5,1])
def test_existing_complete_response_recovered_with_complex_isospin(spin):
    rng=np.random.default_rng(119);e=np.array([5.,50.,200.,500.]);q=np.sqrt(2*120*e*1e-6)
    bank=SpinBank(Path(__file__).resolve().parents[1]/'benchmarks/f_spin_bank_20261013')
    for A,J in ((129,.5),(131,1.5)):
        for _ in range(4):
            c=rng.normal(size=(len(q),15,2))+1j*rng.normal(size=(len(q),15,2));c[:,1]=0
            if spin==0:c[:,[i for i in range(15) if i not in (0,2,6,9)]]=0
            W=bank.tables(A,e)
            np.testing.assert_allclose(response(standard_coefficients(c),q,W,J,spin),standard(c,q,W,J,spin),rtol=3e-13)

def test_scope_and_rank_two_normalization():
    assert [len(labels(j)) for j in (0,.5,1)]==[4,14,24]
    q=np.array([.1,.3]);c={('M',2,2):np.ones((2,2))}
    r,_=response_tensors(c,q,1)
    from dm_discovery.physics import MN_GEV
    np.testing.assert_allclose(r[:,0,0,0],4*2/9*(q/MN_GEV)**4)
    with pytest.raises(NotImplementedError):response_tensors(c,q,.5)
    with pytest.raises(ValueError):matrices([0,0,1],[0,0,1],1)
