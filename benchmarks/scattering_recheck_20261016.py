"""Independent final folds, paired density models, and nuisance-start checks."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
import argparse,json,shutil
from pathlib import Path
import numpy as np
from scattering_search_20261016 import Search,ROOT
from dm_discovery.scalar_space import ScalarSpace
from dm_discovery.fermion_space import FermionSpace
from dm_discovery.complete_nuclear import Forward,Bank
from dm_discovery.f_nuclear import write,sha
from shared_kernel_buffers_20261016 import share_kernel_buffers

def checked_restart(r,key,start):
    """Repair optimizer stationarity, never relax KKT or change likelihood."""
    try:return r.alternative(r.engine,key,start,r.null)
    except ArithmeticError:
        files=sorted((r.out/'failed_profiles').glob('*.json'),key=lambda p:int(p.stem))
        if not files:raise
        failed=json.loads(files[-1].read_text());e=r.engine
        center=np.array([failed['evaluation']['parameters'][n] for n in e.names])
        rng=np.random.default_rng(20261016);records=[]
        for attempt in range(4):
            step=rng.normal(size=len(center))*1e-4*np.maximum(1,abs(center))
            if e.source_constraint:step[e.index['Xe124']]=0.
            for _ in range(20):
                x=np.clip(center+step,e.lower,e.upper)
                try:e.evaluate(x);break
                except ValueError:step*=.5
            warm=dict(zip(e.names,map(float,x)))
            records.append(dict(attempt=attempt+1,start=warm,origin='last failed profile; independent small deterministic perturbation'))
            write(r.out/(key.replace('/','_')+'_optimizer_restarts.json'),records)
            try:return r.alternative(e,key+f'/polish_{attempt}',warm,r.null)
            except ArithmeticError:continue
        raise ArithmeticError('KKT unresolved after bounded restart; no tolerance relaxed')

def run(out,mode):
    paths=[ROOT/f'benchmarks/scattering_{mode}_{"resume_v2" if mode=="legacy" else "v1"}_20261016',ROOT/f'benchmarks/scattering_{mode}_refine_{"v1" if mode=="legacy" else "v2"}_20261016']
    if not all((p/'summary.json').exists() for p in paths):raise ValueError('Complete bounded search and refinement first')
    rows=[]
    for p in paths:
        rows.extend(json.loads((p/'results.json').read_text()))
    groups={}
    for item in rows:
        b=item['best']
        if b and b['status']=='scored':
            key=(item['spin'],item['branch'])
            if key not in groups or b['q']>groups[key]['best']['q']:groups[key]=item
    r=Search(out,mode);share_kernel_buffers(r);r.results=[]
    refined=Bank(ROOT/'benchmarks/complete_nuclear_gcn_refined_v1_20261016')
    if mode=='legacy':
        r.scalar_forward.bank=refined;r.fermion_forward.bank=refined
    write(r.out/'recheck_protocol.json',dict(runner_sha256=sha(Path(__file__)),parent_hashes={str(p/'results.json'):sha(p/'results.json') for p in paths},
        nuisance_start_q_spread_tolerance=5e-4,detector_log_coefficient_tolerance=1e-8,
        optimizer_repair='At most four deterministic 1e-4 parameter perturbations after the original three failed attempts; same KKT<=5e-5, same likelihood',
        policy='Fixed candidate shapes; refined unchanged density inputs; refit common signal strength and identical nuisance, three starting points; no DE and no new data',
        scope='Alternative nuclear density is a paired sensitivity check, not a calibrated theoretical uncertainty'))
    d=r.out/'runners';d.mkdir(exist_ok=True)
    for n in ('scattering_recheck_20261016.py','scattering_search_20261016.py','scalar_space_search_20261016.py','shared_kernel_buffers_20261016.py'):shutil.copy2(ROOT/'benchmarks'/n,d/n)
    write(d/'hashes.json',{p.name:sha(p) for p in d.glob('*.py')})
    for (spin,branch),item in groups.items():
        card=(ScalarSpace if spin==0 else FermionSpace).model_validate(item['best']['candidate'])
        for nuclear in (('gcn','jj55') if mode=='extended' else ('legacy',)):
            if mode=='extended':
                folder=f'complete_nuclear_{nuclear}_refined_v1_20261016'
                r.complete_forward.bank=Bank(ROOT/'benchmarks'/folder)
            key=f'spin{spin}_{branch}_{nuclear}';base=r.final_checked(card,spin,key)
            result=dict(spin=spin,branch=branch,nuclear=nuclear,parent_key=item['key'],parent_q=item['best']['q'],recheck=base)
            if base['status']=='scored':
                fits=[base['fit']]
                for strength in (.05,5.):
                    start=dict(r.null['evaluation']['parameters'],signal_strength=min(strength,r.engine.upper[r.engine.index['signal_strength']]))
                    fits.append(checked_restart(r,key+f'/start_{strength}',start))
                qs=[max(0.,2*(r.null['evaluation']['nll']-f['evaluation']['nll'])) for f in fits]
                spread=max(qs)-min(qs)
                chosen=int(np.argmax(qs));newmu=fits[chosen]['evaluation']['parameters']['signal_strength'];oldmu=base['selected_signal_count']
                ratio=np.sqrt(newmu/oldmu) if oldmu else 1.
                base.update(q=qs[chosen],fit=fits[chosen],selected_signal_count=newmu,
                    coefficient_GeV_minus2=base['coefficient_GeV_minus2']*ratio,fitted_partial_wave=base['fitted_partial_wave']*ratio)
                result.update(qs=qs,q_spread=spread,status='passed' if spread<=5e-4 else 'profile_unresolved',best_q=max(qs))
                write(r.out/key/'nuisance_starts.json',fits)
                write(r.out/key/'profiled_result.json',base)
            else:result.update(status='unresolved',best_q=None)
            r.results.append(result);write(r.out/'results.json',r.results)
            print(json.dumps({k:result.get(k) for k in ('spin','branch','nuclear','best_q','q_spread','status')}),flush=True)
    write(r.out/'summary.json',dict(r.metadata,status='passed' if all(x['status']=='passed' for x in r.results) else 'unresolved',
        candidates=len(groups),comparisons=len(r.results),profile_starts=r.profiles,full_audits=r.audits,DE_calls=0,real_API_calls=0,toys=0))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--mode',choices=['legacy','extended'],required=True)
    a=p.parse_args();run(a.output,a.mode)
