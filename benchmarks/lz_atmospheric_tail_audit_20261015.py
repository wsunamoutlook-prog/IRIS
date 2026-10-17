"""Quantify an unresolved relative micro-tail error without changing the gate.

The old Gaussian-bin integrator truncates crossing intervals at 10 sigma. That
is harmless at its stated absolute precision but nonsmooth on relative 1e-33
tails. Preserve failures; audit the effect on actual likelihoods explicitly.
"""
from pathlib import Path
import argparse,json
import numpy as np
from scipy.integrate import quad
from scipy.special import logsumexp
from dm_discovery.amplitude_lz_evaluator import load_prepared
from dm_discovery.lz_2d_approx import MomentResponse,anchor_efficiency,log_cdf_difference
from dm_discovery.lz_ec_measured import LogTensor,normalized
from lz_atmospheric_comparison_20261015 import Run,ROOT,write

def main(out,bank,run):
    a=Run(out,bank);e=a.engine('free_spectrum')
    f=json.loads((run/'free_spectrum/A14/fit.json').read_text())
    x=np.array([f['evaluation']['parameters'][n] for n in e.names]);g=x[[e.index['gain1_z'],e.index['gain2_z']]]
    b=load_prepared(ROOT/'benchmarks/amplitude_campaign_20261011','moment_baseline')
    r=MomentResponse(ROOT/'benchmarks/lz_2d_response_v1_20261010')
    w=np.load(bank/'band_0.npz')['weights'];use=w>0;energy=b['nr_energy'][use];w=w[use]
    lw=np.log(w)+np.log(anchor_efficiency(energy));original=e.atmospheric_tensors[0]
    rows=[];kernel_original=None
    for z in [g,np.array([0.,0.]),np.array([-3.,-2.]),np.array([3.,2.]),np.array([-.8,.9])]:
        ker=r.kernel('NR',energy,b['x_edges'],b['y_edges'],g1=.110+.002*z[0],g2=34.5+1.1*z[1],order=48,logarithmic=True)
        lp=logsumexp(ker-logsumexp(ker,axis=(1,2),keepdims=True)+lw[:,None,None],axis=0);lp-=logsumexp(lp)
        p=np.exp(lp);old=normalized(*original.evaluate(z))[0]
        if kernel_original is None:kernel_original=ker
        for count in (0.,.07521650852099823,100.):
            xx=x.copy();xx[[e.index['gain1_z'],e.index['gain2_z']]]=z
            for j in range(4):xx[e.index[f'atmo_band_{j}_count']]=count if j==0 else 0.
            e.atmospheric_tensors[0]=original;n1=e._compute(xx)[0]
            e.atmospheric_tensors[0]=LogTensor(np.broadcast_to(lp,(3,3)+lp.shape),2);n2=e._compute(xx)[0]
            rows.append(dict(gain_z=z.tolist(),soft_band_count=count,nll_error=abs(n1-n2),
                probability_L1=float(abs(old-p).sum()),event_bin_relative_error=float(abs(old.ravel()[a.cell]/p.ravel()[a.cell]-1))))
    e.atmospheric_tensors[0]=original
    # Independently integrate the observed bin without the +/-10 central cut.
    mean,cov=r.distribution('NR',energy,g1=.110+.002*g[0],g2=34.5+1.1*g[1])
    ix,iy=np.unravel_index(a.cell,(len(b['x_edges'])-1,len(b['y_edges'])-1))
    uncut=[]
    for i in range(len(energy)):
        sx=np.sqrt(cov[i,0,0]);reg=cov[i,1,0]/sx;sy=np.sqrt(cov[i,1,1]-reg**2)
        lo=(b['x_edges'][ix]-mean[i,0])/sx;hi=(b['x_edges'][ix+1]-mean[i,0])/sx
        def log_integrand(z):
            cm=mean[i,1]+reg*z
            return -z*z/2-.5*np.log(2*np.pi)+log_cdf_difference((b['y_edges'][iy]-cm)/sy,(b['y_edges'][iy+1]-cm)/sy)
        grid=np.linspace(lo,hi,257);scale=float(np.max(log_integrand(grid)))
        value=quad(lambda z:float(np.exp(log_integrand(z)-scale)),lo,hi,epsabs=1e-12,epsrel=1e-10,limit=200)[0]
        uncut.append(scale+np.log(value) if value>0 else -np.inf)
    norm=logsumexp(kernel_original,axis=(1,2))
    p_uncut=float(np.exp(logsumexp(np.array(uncut)-norm+lw)-logsumexp(lw)))
    p_cut=float(np.exp(logsumexp(kernel_original[:,ix,iy]-norm+lw)-logsumexp(lw)))
    maxn=max(v['nll_error'] for v in rows)
    write(out/'tail_impact.json',dict(
        strict_relative_template_check='failed; not waived or reclassified as passed',
        diagnosis='Legacy gaussian_bins clips crossing intervals at standardized S1=10, creating nonsmoothness visible in 1e-33 tails.',
        unchanged_detector=True,points=rows,maximum_nll_error=maxn,
        nll_tolerance=1e-8,nll_at_audited_points_passed=maxn<1e-8,
        observed_bin_soft_band=dict(cut_probability=p_cut,uncut_scalar_probability=p_uncut,
            relative_difference=abs(p_uncut/p_cut-1),absolute_count_difference_at_max_100=100*abs(p_uncut-p_cut)),
        scope='Finite numerical checks, not a uniform error proof over the gain domain; no revised detector banks claimed.',
        source_hash=a.source,event_hash=a.event_hash,inference_tier='approximate_recast'))
    print(json.dumps(dict(maximum_nll_error=maxn,cut_probability=p_cut,uncut_probability=p_uncut)))
    if maxn>=1e-8:raise ArithmeticError('Material likelihood interpolation error')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--bank',type=Path,required=True);p.add_argument('--run',type=Path,required=True)
    args=p.parse_args();main(args.output,args.bank,args.run)
