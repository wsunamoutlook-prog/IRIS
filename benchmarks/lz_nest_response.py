"""Bounded offline execution of paper-tuned NEST mean yields, not detector PDFs.

Independent Python evaluation checks C++ implementation of the same published
model; neither this comparison nor a mean curve validates experimental response.
"""
from pathlib import Path
import argparse
import csv
import io
import json
import math
import subprocess
import zipfile

import numpy as np

from dm_discovery import EVALUATOR_VERSION
from dm_discovery.search import source_fingerprint
from dm_discovery.schemas import digest
from nuclear_density_reference import sha, write_csv, write_json

ROOT = Path(__file__).resolve().parents[1]
NEST_COMMIT = '19bc9bc063c62961d2f190beec2db16a9e279aa1'
GCEM_COMMIT = 'a20b0fc0206ff7d99a96fe4afdfe8205b01c8220'
NEST = ROOT/'data/lz_round9_nest_20260914/original'/('nest-'+NEST_COMMIT)
GCEM = ROOT/'data/lz_round9_gcem_20260914/original'/('gcem-'+GCEM_COMMIT)
BUILD = ROOT/'.runtime/nest-lz-round9-20260914/build'
PARAMS = ROOT/'benchmarks/lz_round7_kinematics_20260914/nest_published_parameters.csv'
PAPER_SHA = 'd8d5e794e6f982cd59f94d816688c9b135def5523f6e40f9f462331c016c0293'
TOL = {'quanta_relative':1e-10, 'quanta_absolute':1e-8, 'sigma_absolute':1e-13,
       'p_absolute':1e-14, 'experimental_calibration':None}


def parameters():
    rows = list(csv.DictReader(PARAMS.open()))
    if len(rows) != 33 or any(r['source_sha256'] != PAPER_SHA for r in rows):
        raise ValueError('Unexpected paper parameter provenance')
    groups = [[float(r['value_in_analysis']) for r in rows if r['model']==key]
              for key in ['ER_yield','ER_fluctuations','NR']]
    if [len(g) for g in groups] != [10,8,15]:
        raise ValueError('Unexpected parameter groups')
    return groups


def verify_original(archive, original):
    with zipfile.ZipFile(archive) as z:
        files = [f for f in z.infolist() if not f.is_dir()]
        for f in files:
            if (original/f.filename).read_bytes() != z.read(f):
                raise ValueError('Original source changed: '+f.filename)
    return len(files)


def build_driver(out):
    source_counts = [verify_original(ROOT/'data/lz_round9_nest_20260914/nest_source.zip',NEST.parent),
                     verify_original(ROOT/'data/lz_round9_gcem_20260914/gcem.zip',GCEM.parent)]
    library = BUILD/'libNESTCore.a'
    if not library.is_file():
        raise FileNotFoundError('Build the pinned offline NESTCore first; see docs/LZ_NEST_BUILD.md')
    binary = out/'nest_lz_means'
    driver = ROOT/'benchmarks/nest_lz_means.cpp'
    cmd = ['/usr/bin/clang++','-std=c++17','-O2','-fno-fast-math',
           '-I'+str(NEST/'include/NEST'),'-I'+str(NEST/'include/Detectors'),
           '-I'+str(GCEM/'include'),str(driver),str(library),'-o',str(binary)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    (out/'driver_compile.stdout').write_text(r.stdout)
    (out/'driver_compile.stderr').write_text(r.stderr)
    write_json(out/'build.json',dict(command=cmd,returncode=r.returncode,
        nest_commit=NEST_COMMIT,gcem_commit=GCEM_COMMIT,original_files_verified=source_counts,
        driver_sha256=sha(driver),library_sha256=sha(library),
        binary_sha256=sha(binary) if binary.is_file() else None,
        cmake_identity_note='ZIP has no git metadata; commit is from archived API response, not CMake 0.0.0'))
    r.check_returncode()
    return binary


def execute(binary, requests, out, label):
    er, widths, nr = parameters()
    text = ' '.join(format(v,'.17g') for v in er+widths+nr)+'\n'
    text += ''.join(f'{kind} {e:.17g} {a} {rho:.17g} {field:.17g}\n'
                    for kind,e,a,rho,field in requests)
    (out/(label+'.input')).write_text(text)
    r = subprocess.run([str(binary)],input=text,capture_output=True,text=True,timeout=30)
    (out/(label+'.stdout.csv')).write_text(r.stdout)
    (out/(label+'.stderr')).write_text(r.stderr)
    r.check_returncode()
    rows = list(csv.DictReader(io.StringIO(r.stdout)))
    if len(rows) != len(requests): raise ValueError('NEST output length mismatch')
    return [{k: v if k=='kind' else float(v) for k,v in row.items()} for row in rows]


def reference(kind, energy, a, rho, field):
    if kind=='ER_tuned' and energy<1.:
        raise ValueError('ER below 1 keV rejected: published fit gives negative raw photons at 0.5 keV')
    er, widths, nr = parameters()
    p = nr[:12] if kind != 'NR_default' else [11.,1.1,.048,-.0533,12.6,.3,2.,.3,2.,.5,1.,1.]
    exponent = p[9]
    if kind=='NR_tuned' and energy>nr[14]:
        exponent += nr[12]*math.log1p(nr[13]*(energy-nr[14]))
    if kind.startswith('NR'):
        ti = p[2]*field**p[3]*(rho/2.9)**.3
        qy = (1-(1+(energy/p[5])**p[6])**(-p[10]))/(ti*(energy+p[4])**exponent)
        ly = p[0]*energy**(p[1]-1)-qy
        # Negative yields cause a failed benchmark; never silently follow upstream clipping.
        if qy<0 or ly<0: raise ValueError('Raw yield negative: numerical/model failure')
        ne = energy*qy*math.sqrt(131.293/a)
        ph = energy*ly*math.sqrt(131.293/a)*(1-(1+(energy/p[7])**p[8])**(-p[11]))
    else:
        qy = er[0]+(er[1]-er[0])/(1+(energy/er[2])**er[3])**er[8]
        qy += er[4]*(1-(1+(energy/er[6])**er[7])**(-er[9]))
        w = (18.7263-1.01e-23*(rho/131.293)*6.0221409e23*54)*1.1716263232
        ne = energy*qy; ph = energy*1000/w-ne
    if not (ne>0 and ph>0): raise ValueError('Invalid raw mean yield')
    x = math.log10(ne+ph)
    sigma = sum(widths[i]*(1+math.erf(widths[i+3]*(x-widths[i+1])/(2**.5*widths[i+2])))
                *math.exp(-(x-widths[i+1])**2/(2*widths[i+2]**2)) for i in [0,4])
    return dict(photons=ph,electrons=ne,ER_sigma_p=sigma,p_exponent=exponent)


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);args=p.parse_args()
    out=ROOT/args.output;out.mkdir(parents=True,exist_ok=False)
    write_json(out/'predeclared_protocol.json',dict(tolerances=TOL,parameter_file=str(PARAMS.relative_to(ROOT)),
        parameter_sha256=sha(PARAMS),NR_energy_keV=[.5,300],ER_energy_keV=[1.,300],field_V_cm=97.,
        earlier_attempt='lz_round9_nest_means_v2_20260914: ER 0.5 keV raw negative photons; upstream clipped. Retained as failure, not passed.',
        density_g_cm3=[2.9,2.95],density_status='conditional choices, not released 2026 field/density maps',
        old_W=True,molar_mass_g_mol=131.293,NR_mass_number='fixed isotope, no random isotope sampling',
        gains={'g1_phd_photon':.110,'g2_phd_electron':34.5,'source_paragraph':'S0.SS0.SSS0.Px3.p3.1'},
        validation_level='same-model independent implementation, no measured calibration data',
        forbidden=['mean curve as response PDF','mean-window cut as efficiency','NR widths from old LZ defaults']))
    binary=build_driver(out)
    energies=[.5,1.,5.4,10.,38.,74.7-1e-6,74.7,74.7+1e-6,100.,150.,200.,225.,248.,271.,300.]
    requests=[(kind,e,a,rho,97.) for kind in ['NR_tuned','NR_constant_p','NR_default','ER_tuned']
              for a in [129,131] for rho in [2.9,2.95] for e in energies if kind!='ER_tuned' or e>=1.]
    rows=execute(binary,requests,out,'means')
    comparisons=[]
    for row in rows:
        ref=reference(row['kind'],row['energy_keV'],row['A'],row['density_g_cm3'],row['field_V_cm'])
        row['S1c_mean_phd']=.110*row['photons'];row['S2c_mean_phd']=34.5*row['electrons']
        for key,value in ref.items():
            atol=TOL['quanta_absolute'] if key in ['photons','electrons'] else TOL['sigma_absolute'] if key=='ER_sigma_p' else TOL['p_absolute']
            rtol=TOL['quanta_relative'] if key in ['photons','electrons'] else 0.
            error=abs(row[key]-value)
            comparisons.append(dict(kind=row['kind'],energy_keV=row['energy_keV'],A=row['A'],
                density_g_cm3=row['density_g_cm3'],quantity=key,actual=row[key],reference=value,
                absolute_error=error,relative_error=error/abs(value),absolute_tolerance=atol,relative_tolerance=rtol,
                status='pass' if error<=atol+rtol*abs(value) else 'fail'))
    write_csv(out/'mean_observables.csv',rows);write_csv(out/'implementation_comparison.csv',comparisons)
    event=[r for r in rows if r['energy_keV']==248. and r['density_g_cm3']==2.9 and r['kind'].startswith('NR')]
    write_json(out/'event_energy_means.json',dict(rows=event,
        observed={'S1c_phd':540.1,'S2c_phd':9268.},comparison_status='mean trajectory only; no probability or energy fit'))
    s=dict(status='passed_implementation_checks' if all(r['status']=='pass' for r in comparisons) else 'failed',
        inference_tier='synthetic_test',analysis_representation='paper_tuned_NEST_mean_quanta',
        analysis_id='LZ-NEST-mean-yields',evaluator_version=EVALUATOR_VERSION,source_hash=source_fingerprint(ROOT),
        dataset_hash=digest({'parameters':sha(PARAMS),'requests':requests,'driver':sha(ROOT/'benchmarks/nest_lz_means.cpp')}),
        nest_executable_calls=1,mean_requests=len(rows),comparison_scalars=len(comparisons),parameters_bound=33,
        max_quanta_relative_error=max(r['relative_error'] for r in comparisons if r['quantity'] in ['photons','electrons']),
        max_sigma_absolute_error=max(r['absolute_error'] for r in comparisons if r['quantity']=='ER_sigma_p'),
        stochastic_quanta_calls=0,NR_calibration_validated=False,full_detector_PDF=False,
        observed_counts_predicted=False,LZ_likelihood_reconstructed=False,
        production_evaluator_changed=False,fits=0,toys=0,llm_calls=0,global_pvalue=None)
    write_json(out/'summary.json',s);print(json.dumps(s,indent=2))
    if s['status']=='failed':raise SystemExit(1)


if __name__=='__main__':main()
