"""Test the public execNEST ER-skew setting; no claim of official LZ setup."""
from pathlib import Path
import argparse,hashlib,json,time
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from scipy.special import logsumexp
from lz_eft2024_non_gaussian import EFTLatentResponse,ROOT
from lz_non_gaussian_fixed_20261025 import (load,sha,write,ec_log_kernel,line_ratio,legacy,FROZEN)

BASE=ROOT/'benchmarks/lz_calibration_control_20261025'
OLD=ROOT/'benchmarks/lz_non_gaussian_20261025/conditional_latent_templates_v3'

class ExecBetaResponse(EFTLatentResponse):
    def __init__(self,*,panel_width=.25):
        super().__init__(panel_width=panel_width)
        self.sha256=hashlib.sha256(json.dumps(dict(parent=self.sha256,ER_skew=0,NR_skew='unchanged',
            implementation_sha256=sha(Path(__file__))),sort_keys=True).encode()).hexdigest()
    def parameters(self,kind,energy):
        rows=super().parameters(kind,energy)
        if kind=='ER':rows[:,-1]=0.
        return rows

def chunk(args):
    energies,x,y=args
    return ExecBetaResponse().kernel('ER',energies,x,y,order=48,logarithmic=True)

def prepare(out):
    out.mkdir(parents=True,exist_ok=False)
    parent=load(OLD);cfg,inp,b,_,_=legacy.context();x,y=b['x_edges'],b['y_edges']
    protocol=dict(selection='Same conditional ROI, gains/EC means fixed; no new tail width or spectrum fit',
        setting='ER SkewnessER=0 from pinned public execNEST.cpp GetQuanta call; collaboration setting not established',
        official_reproduction=False,global_pvalue=None,source='541b6430dae6ea289cf110c99f174a9187f7fdee',
        quadrature_tolerance=dict(relative_L1=.0002,per_bin_relative_above_1e_minus12=.002),
        response_hash=ExecBetaResponse().sha256,frozen_parameters=FROZEN)
    write(out/'protocol.json',protocol)
    checks=[]
    # Stated tolerances precede any fit. Compare panel and bin quadrature separately.
    energies=np.array([1.,2.,10.,20.,40.,64.62,80.,100.,130.,160.,200.])
    a=ExecBetaResponse().kernel('ER',energies,x,y,order=48,logarithmic=True)
    fine=ExecBetaResponse(panel_width=.125).kernel('ER',energies,x,y,order=96,logarithmic=True)
    for energy,v,f in zip(energies,a,fine):
        v,f=np.exp(v),np.exp(f);l1=float(abs(v-f).sum()/f.sum());mask=f>1e-12
        rel=float(np.max(abs(v[mask]/f[mask]-1))) if mask.any() else 0.
        checks.append(dict(energy_keV=float(energy),relative_L1=l1,per_bin_relative=rel,passed=l1<.0002 and rel<.002))
    write(out/'quadrature_checks.json',checks)
    if not all(r['passed'] for r in checks):raise ArithmeticError('Configured response quadrature failed')
    energies=np.arange(1.,200.25,.5)
    with ProcessPoolExecutor(max_workers=4) as pool:
        parts=list(pool.map(chunk,[(e,x,y) for e in np.array_split(energies,24)]))
    er=logsumexp(np.concatenate(parts),axis=0)
    ordinary=np.load(OLD/'ordinary.npy').copy();ordinary[0]=er
    # Recompute the existing MSSI proxy with the same updated ER law; no new tail.
    pieces=[]
    for j,c in enumerate((x[:-1]+x[1:])/2):
        lo=np.maximum(x[:-1]-c,0);hi=np.maximum(x[1:]-c,0)
        t=np.exp(-lo/150)*(-np.expm1(-(hi-lo)/150))
        with np.errstate(divide='ignore'):lt=np.log(t)
        pieces.append(lt[:,None]+er[j][None,:])
    m=logsumexp(pieces,axis=0);ordinary[4]=m-logsumexp(m)
    np.save(out/'ordinary.npy',ordinary,allow_pickle=False)
    np.save(out/'nr.npy',np.load(OLD/'nr.npy'),allow_pickle=False)
    rows=[];r=ExecBetaResponse()
    for iso,ls in inp['ec_lines'].items():
        for line in ls+([dict(mode='higher_low',energy_keV=35.5)] if iso=='I125' else []):
            ratio=line_ratio(r,inp,cfg,iso,line,0.,.9)
            v=ec_log_kernel(r,line['energy_keV'],ratio,x,y,order=48)
            f=ec_log_kernel(r,line['energy_keV'],ratio,x,y,order=96)
            l1=float(abs(np.exp(v)-np.exp(f)).sum()/np.exp(f).sum())
            if l1>.002:raise ArithmeticError('EC integration failed')
            np.save(out/f'{iso}_{line["mode"]}.npy',v,allow_pickle=False)
            rows.append(dict(isotope=iso,**line,charge_ratio=ratio,quadrature_relative_L1=l1))
    manifest=dict(protocol,parent_manifest_sha256=sha(OLD/'manifest.json'),EC=rows,
        branch='exec_beta',inference_tier='approximate_recast',
        implementation={str(p.relative_to(ROOT)):sha(p) for p in (Path(__file__),ROOT/'benchmarks/lz_eft2024_non_gaussian.py',ROOT/'benchmarks/lz_non_gaussian_fixed_20261025.py',ROOT/'src/dm_discovery/lz_response_latent.py')},
        outputs={p.name:sha(p) for p in out.glob('*.npy')},
        reuse='NR and NR-derived ordinary entries bitwise retained from parent; ER, MSSI and EC rebuilt consistently; AC empirical template unchanged')
    write(out/'manifest.json',manifest)
    print(json.dumps(dict(status='prepared',output=str(out),checks=checks)),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();prepare(a.output)
