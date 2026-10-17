"""Independent likelihood arithmetic, quadrature and restarts for DE finalists."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
from pathlib import Path
import argparse,json
import numpy as np
from scipy.special import gammaln,xlogy,logsumexp
from dm_discovery.f_lz_latest import LatestFEvaluator
from dm_discovery.f_grammar import FCandidate
from dm_discovery.f_matching import compile_nr,matrix_nr,point_qv,OPS
from dm_discovery.f_transitions import transition_qv
from dm_discovery.f_nuclear import recoil_rate,write,sha
from dm_discovery.f_energy import aggregate
from dm_discovery.lz_ec_measured import LogTensor
from dm_discovery.amplitude_lz_evaluator import load_prepared
from dm_discovery.search import source_fingerprint
from dm_discovery.schemas import digest
from dm_discovery.external_o1 import nuclei
from dm_discovery.physics import C_KMS,MN_GEV

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--through-round',type=int,default=3)
    p.add_argument('--extra-run',type=Path,action='append',default=[])
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
    protocol=dict(nll_absolute=1e-8,reward_absolute=1e-10,restart_nll_absolute=1e-3,
                  independent_count_relative=1e-4,independent_shape_tv=1e-4,
                  dense_free_spin_remainder=.10,
                  restarts_and_quadrature_top=3,source_hash=source_fingerprint(ROOT),
                  selection='best three distinct nonzero spin-support/polynomial-power families',
                  review_script_sha256=sha(Path(__file__)),extra_runs=[str(x) for x in a.extra_run])
    write(a.output/'protocol.json',protocol)
    contract=json.loads((a.run/'contract.json').read_text())
    assert contract['source_hash']==source_fingerprint(ROOT)
    ev=LatestFEvaluator(ROOT,ROOT/'benchmarks/f_signal_kernels_20261013',ROOT/'benchmarks/f_spin_bank_20261013')
    assert ev.contract==contract['likelihood']
    rows=[];entries=[];mem=dict(rounds=[],families=[])
    for rd in sorted(a.run.glob('round_*')):
        if int(rd.name.rsplit('_',1)[1])>a.through_round:continue
        context=json.loads((rd/'context.json').read_text());assert context['memory_hash']==digest(mem)
        complete=json.loads((rd/'completion.json').read_text());assert complete['memory_hash']==digest(complete['memory'])
        mem=complete['memory']
        for fd in sorted(rd.iterdir()):
            if not fd.is_dir():continue
            reservations=[json.loads(s) for s in (fd/'reservations.jsonl').read_text().splitlines()]
            trials=[json.loads(s) for s in (fd/'trials.jsonl').read_text().splitlines()]
            assert [r['call'] for r in reservations]==list(range(1,len(trials)+1))
            assert all(r['x']==t['x'] for r,t in zip(reservations,trials))
            for folder in fd.glob('final_*'):
                if not folder.is_dir() or not (folder/'result.json').exists():continue
                result=json.loads((folder/'result.json').read_text())
                if result.get('reward') is None:continue
                assert result['dataset_hash']==ev.contract['dataset_hash'] and result['source_hash']==source_fingerprint(ROOT)
                with np.load(folder/'signal.npz') as z:sig=LogTensor.from_coefficients(z['coefficients'],2)
                engine=ev.make(sig)
                fit=next(f for f in reversed(json.loads((folder/'fits.json').read_text())) if f['converged'])
                x=np.array([fit['evaluation']['parameters'][n] for n in engine.names]);mu,_,_=engine.prediction(x)
                b=engine.base;n=engine.counts;r=x[b.aux_indices]-b.aux_observation
                lin=b.linear_A@x[:engine.n0]-b.linear_observation;z=x[engine.cindices]
                independent=float(np.sum(mu-xlogy(n,mu)+gammaln(n+1))+.5*r@b.aux_precision@r+b.aux_constant
                                  +.5*lin@b.linear_precision@lin+b.linear_constant+.5*z@engine.precision@z+engine.aux_constant)
                error=abs(independent-result['best_nll'])
                reward_error=abs(result['reward']-(2*max(0,result['null_nll']-independent)-result['complexity_penalty']))
                assert error<protocol['nll_absolute'] and reward_error<protocol['reward_absolute']
                rows.append(dict(folder=str(folder),nll_error=error,reward_error=reward_error))
                entries.append((result['reward'],folder,result,fit,sig))
    for extra in a.extra_run:
        extra_summary=json.loads((extra/'summary.json').read_text())
        assert extra_summary['contract']==contract
        for folder in sorted(extra.glob('final_*')):
            if not folder.is_dir() or not (folder/'result.json').exists():continue
            result=json.loads((folder/'result.json').read_text())
            if result.get('reward') is None:continue
            assert result['source_hash']==source_fingerprint(ROOT) and result['dataset_hash']==ev.contract['dataset_hash']
            with np.load(folder/'signal.npz') as z:sig=LogTensor.from_coefficients(z['coefficients'],2)
            engine=ev.make(sig);fit=next(f for f in reversed(json.loads((folder/'fits.json').read_text())) if f['converged'])
            x=np.array([fit['evaluation']['parameters'][n] for n in engine.names]);mu,_,_=engine.prediction(x)
            b=engine.base;n=engine.counts;r=x[b.aux_indices]-b.aux_observation
            lin=b.linear_A@x[:engine.n0]-b.linear_observation;z=x[engine.cindices]
            independent=float(np.sum(mu-xlogy(n,mu)+gammaln(n+1))+.5*r@b.aux_precision@r+b.aux_constant
                              +.5*lin@b.linear_precision@lin+b.linear_constant+.5*z@engine.precision@z+engine.aux_constant)
            error=abs(independent-result['best_nll'])
            reward_error=abs(result['reward']-(2*max(0,result['null_nll']-independent)-result['complexity_penalty']))
            assert error<protocol['nll_absolute'] and reward_error<protocol['reward_absolute']
            rows.append(dict(folder=str(folder),nll_error=error,reward_error=reward_error))
            entries.append((result['reward'],folder,result,fit,sig))
    assert entries, 'No completed scored candidates reviewed'
    checks=[]
    coarse=load_prepared(ROOT/'benchmarks/amplitude_campaign_20261011','moment_baseline')['nr_energy']
    kernel=np.load(ROOT/'benchmarks/f_signal_kernels_20261013/node_3_3.npy')
    selected=[];seen=set()
    for entry in sorted(entries,key=lambda x:x[0],reverse=True):
        c=FCandidate.model_validate_json((entry[1]/'candidate.json').read_text())
        signature=digest([dict(direction=b.direction,contact=b.contact.model_dump() if b.contact else None,
                               pp=sorted(b.proton.polynomial()),np=sorted(b.neutron.polynomial()))
                          for b in c.blocks if b.proton.polynomial() or b.neutron.polynomial()])
        if signature not in seen:selected.append(entry);seen.add(signature)
        if len(selected)==3:break
    for _,folder,result,fit,sig in selected:
        card=FCandidate.model_validate_json((folder/'candidate.json').read_text());engine=ev.make(sig)
        engine.upper[engine.index['signal_strength']]=min(engine.upper[engine.index['signal_strength']],result['signal_upper_from_unitarity'])
        warm=dict(fit['evaluation']['parameters']);warm['signal_strength']=min(2.3,float(engine.upper[engine.index['signal_strength']])*.8)
        warm['gain1_z']=-.4;warm['gain2_z']=.3;attempts=[]
        tag=folder.parent.name+'_'+folder.name
        for j in range(3):
            rr=engine.profile(warm=warm);attempts.append(rr);write(a.output/f'{tag}_restart{j}.json',rr)
            if rr['converged']:break
            warm=rr['evaluation']['parameters']
        err=abs(rr['evaluation']['nll']-result['best_nll'])
        assert rr['converged'] and err<protocol['restart_nll_absolute']
        knots=list(coarse)+list(ev.spinbank.energy)+[1,700]
        vmax=(card.halo.vesc_kms+card.halo.vlab_kms)/C_KMS
        for iso in nuclei('Xe'):
            m=iso['nuclear_mass_GeV'];u=card.mass_GeV*m/(card.mass_GeV+m);d=card.delta_keV*1e-6
            rad=vmax*vmax-2*d/u
            if rad>=0:knots.extend(u*u/m*(vmax*vmax-d/u+sign*vmax*np.sqrt(rad))*1e6 for sign in (-1,1))
        knots=np.unique([k for k in knots if 1<=k<=700]);lo,hi=knots[:-1],knots[1:]
        nodes,weights=np.polynomial.legendre.leggauss(8)
        energy=((lo+hi)[:,None]/2+(hi-lo)[:,None]*nodes/2).ravel();weights=((hi-lo)[:,None]*weights/2).ravel()
        rate=recoil_rate(card,energy,ev.spinbank);agg=aggregate(coarse,energy,weights,rate)
        with np.errstate(divide='ignore'):logbins=logsumexp(kernel+np.log(agg)[:,None,None],axis=0)
        norm=logsumexp(logbins);pdf=np.exp(logbins-norm);old,_=sig.evaluate([0.,0.]);old/=old.sum()
        count=float(np.exp(norm)*220*4710);ce=abs(count/result['reference_selected_count']-1);tv=float(abs(old-pdf).sum()/2)
        assert ce<protocol['independent_count_relative'] and tv<protocol['independent_shape_tv']
        # Off-grid, spin-resolved truncation test, including polynomial nodes.
        # This is not an independent nuclear many-body validation.
        momenta=list(np.linspace(.005,.45,71))
        for block in card.blocks:
            poly=block.proton.polynomial();coeff=[poly.get((i,0),0.) for i in range(block.proton.degree+1)]
            for zero in np.polynomial.polynomial.polyroots(coeff):
                if abs(zero.imag)<1e-10 and zero.real>0:
                    q=card.reference_GeV*np.sqrt(zero.real)
                    momenta.extend(v for v in (q-1e-4,q,q+1e-4) if .005<=v<=.45)
        coefficients,_=compile_nr(card);spin_errors=[]
        for q in momenta:
            cs=coefficients([-q*q])[0]
            for v in (.0005,.002):
                point=transition_qv(card.mass_GeV,q,v,card.delta_keV*1e-6) if card.delta_keV else point_qv(card.mass_GeV,q,v)
                for nn,name in enumerate(('proton','neutron')):
                    exact=card.matrix(point,name)/(4*card.mass_GeV*MN_GEV)
                    nr=matrix_nr({op:cs[op-1,nn] for op in OPS if op<=15},q,v)
                    spin_errors.append(float(np.linalg.norm(exact-nr)/max(np.linalg.norm(exact),1e-30)))
        assert max(spin_errors)<=protocol['dense_free_spin_remainder']
        # Isolated components at the COMBINED fit scale; residual is interference.
        isolated=[]
        for block in card.blocks:
            c=card.model_copy(update={'blocks':(block,)})
            r=recoil_rate(c,energy,ev.spinbank);w=aggregate(coarse,energy,weights,r)
            acceptance=np.exp(logsumexp(kernel,axis=(1,2)))
            isolated.append(float(w@acceptance*220*4710*result['amplitude_scale']**2))
        checks.append(dict(folder=str(folder),restart_nll_error=err,profile_attempts=len(attempts),
                           profile_objectives=sum(v['optimizer_evaluations'] for v in attempts),
                           count_relative_error=ce,shape_tv=tv,isolated_counts_at_combined_scale=isolated,
                           dense_spin_points=len(spin_errors),dense_spin_max_remainder=max(spin_errors),
                           total_count=result['fitted_signal_count'],interference_count=result['fitted_signal_count']-sum(isolated)))
    summary=dict(status='passed',through_round=a.through_round,likelihood_checks=rows,top_checks=checks,contract=contract,
                 DE_calls=sum(f['DE_calls'] for f in mem['families']),full_evaluator_calls=sum(f['full_evaluator_calls'] for f in mem['families']),
                 local_pvalue=None,global_pvalue=None)
    write(a.output/'summary.json',summary);print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
