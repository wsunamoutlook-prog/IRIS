"""Bounded fixed-card diagnosis of D's winner; never fed back into search."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):
    os.environ[k]='1'
import argparse
import json
from pathlib import Path
import numpy as np
from dm_discovery.f_grammar import FCandidate,Expression
from dm_discovery.unified_schema import UnifiedCandidate
from dm_discovery.contact_adapter import ContactNuclearEvaluator
from dm_discovery.search import source_fingerprint
from dm_discovery.storage import write_json
from dm_discovery.external_o1 import nuclei
from dm_discovery.physics import C_KMS
from benchmarks.abc_d_random_20261024 import config,NoProviderLedger


def main():
    p=argparse.ArgumentParser();p.add_argument('--input',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();root=Path(__file__).resolve().parents[1];source=source_fingerprint(root)
    saved=json.loads(a.input.read_text());validation=json.loads((root/'logs/validation_summary.json').read_text())
    assert validation['status']=='passed' and validation['source_hash']==source==saved['D']['protocol']['source_hash']==saved['C']['protocol']['source_hash']
    a.output.mkdir(parents=True,exist_ok=False)
    cfg=config().model_copy(update=dict(de_workers=1,max_de_calls=32,max_physics_calls=32,max_profile_calls=227,max_total_reserved_evaluations=1135000))
    ledger=NoProviderLedger(a.output,cfg);ev=ContactNuclearEvaluator(root,cfg,ledger)
    assert ev.contract==saved['D']['experiment']
    protocol=dict(source_hash=source,dataset_hash=ev.contract['dataset_hash'],background_hash=ev.contract['background_hash'],
        evaluator_version=saved['D']['protocol']['evaluator_version'],q_atol=1e-5,count_rtol=1e-7,
        tier='approximate_recast',global_pvalue=None,api_calls=0,search_points=0,
        scope='Fixed parameter reproduction and ablations, not independent nuclear or experimental validation')
    write_json(a.output/'protocol.json',protocol)
    d=FCandidate.model_validate(saved['D']['best']['card']);c=FCandidate.model_validate(saved['C']['best']['card'])
    def kin(card,other):return FCandidate.model_validate(card.model_copy(update=dict(mass_GeV=other.mass_GeV,delta_keV=other.delta_keV)).model_dump())
    constant=d.model_copy(update=dict(blocks=tuple(b.model_copy(update={n:Expression(op='constant',value=getattr(b,n).polynomial().get((0,0),0.)) for n in ('proton','neutron')}) for b in d.blocks)))
    def simple(kind):
        block=c.blocks[0].model_dump();block['contact'].update(left=kind,right=kind,momenta=[],epsilon=[],pairs=[[0,1]] if kind=='V' else [])
        block['proton']=dict(op='constant',value=1.);block['neutron']=dict(op='constant',value=1.)
        card=kin(c,d).model_dump();card['blocks']=[block]
        return FCandidate.model_validate(card)
    cards=dict(D_exact=d,C_exact=c,C_at_D_kinematics=kin(c,d),D_at_C_kinematics=kin(d,c),D_constant_F=constant,
               SS_isoscalar_at_D=simple('S'),VV_isoscalar_at_D=simple('V'))
    rows={};spectra={};gr=np.linspace(1.,700.,1399)
    for label,card in cards.items():
        item=UnifiedCandidate(id=label,family='fermion',amplitude_json=card.model_dump_json(),rationale='Predeclared fixed-card diagnosis; no optimization of theory parameters')
        result=ev.evaluate(item,card);write_json(a.output/(label+'.json'),result)
        row={k:result.get(k) for k in ('status','q','reward','selected_signal_count','fitted_partial_wave','failure_class','reason','complexity')}
        row.update(mass_GeV=card.mass_GeV,delta_keV=card.delta_keV,blocks=len(card.blocks))
        if result['status']=='scored':
            raw=json.loads((a.output/result['fit_feedback_ref']['path']).read_text())['value']
            row.update(profile=raw['fit']['profile_diagnostics'],matching=raw['matching']['maximum_relative_error'],
                       active_isotopes=[x['A'] for x in raw['forward']['isotopes'] if not x['closed']],
                       q_reconstruction_error=raw['fit_feedback']['summary']['reconstruction_error'])
            science=next(x for x in raw['fit_feedback']['samples'] if x['name']=='science')
            row['event_bin']={k:science[k][888] for k in ('observed','expected','expected_null','delta_q')}
            from dm_discovery.search_nuclear import rate
            fw=ev.forwards['fermion'].contact
            spectrum=rate(card,gr,fw.bank);weights,_=fw._weights(card)
            accepted=weights*fw.acceptance;accepted/=accepted.sum()
            row['accepted_recoil_mean_keV']=float(accepted@fw.grid)
            row['accepted_recoil_std_keV']=float(np.sqrt(accepted@((fw.grid-row['accepted_recoil_mean_keV'])**2)))
            row['recoil_mode_keV']=float(gr[np.argmax(spectrum)])
            spectra[label]=dict(energy=gr.tolist(),rate=spectrum.tolist(),grid=fw.grid.tolist(),accepted_probability=accepted.tolist())
        if label in ('D_exact','C_exact'):
            ref=saved[label[0]]['best'];row['q_replay_error']=None if result.get('q') is None else result['q']-ref['q']
            row['count_replay_relative_error']=None if result.get('selected_signal_count') is None else result['selected_signal_count']/ref['selected_signal_count']-1
            row['replay_passed']=bool(result['status']=='scored' and abs(row['q_replay_error'])<=protocol['q_atol'] and abs(row['count_replay_relative_error'])<=protocol['count_rtol'])
        rows[label]=row;write_json(a.output/'progress.json',rows)
        print(json.dumps(dict(label=label,**row)),flush=True)
    thresholds={}
    for label,card in [('D',d),('C',c)]:
        vals=[];v=(card.halo.vesc_kms+card.halo.vlab_kms)/C_KMS
        for iso in nuclei('Xe'):
            ma=iso['nuclear_mass_GeV'];mu=ma*card.mass_GeV/(ma+card.mass_GeV);dm=0.5*mu*v*v*1e6
            e_star=mu/ma*card.delta_keV;interval=None
            if card.delta_keV<=dm:
                rootv=np.sqrt(1-card.delta_keV/dm);scale=mu*mu*v*v/(2*ma)*1e6
                interval=[float(scale*(1-rootv)**2),float(scale*(1+rootv)**2)]
            vals.append(dict(A=iso['A'],delta_max_keV=dm,E_star_keV=e_star,allowed_recoil_keV=interval))
        thresholds[label]=vals
    write_json(a.output/'spectra.json',spectra)
    write_json(a.output/'summary.json',dict(protocol,rows=rows,thresholds=thresholds,counters=ledger.counters(),
        replay_passed=all(rows[x]['replay_passed'] for x in ('D_exact','C_exact'))))


if __name__=='__main__':main()
