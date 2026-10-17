"""One fixed SM-invariant d=5 Dirac Higgs-portal compiler, at tree/LO QCD.

L = L_SM + chibar(i slash(d)-m0)chi - C/Lambda chibar chi Hdagger H.
References: arXiv:1404.2283 Eqs 2.1-2.3,6.2-6.4 (opposite portal sign);
arXiv:1708.02245v2 Eqs 2-5 and light scalar inputs below Table 1.
Not a general field enumerator, UV completion, RG solver or relic calculation.
"""
from typing import Literal
import numpy as np
from pydantic import Field, model_validator
from .schemas import Strict, Halo, ModelSpec, Term, digest
from .physics import MN_GEV, PhysicsError
from .matching import compile_model, exact_bilinear_amplitude

PORTAL_VERSION='dirac-scalar-higgs-portal-tree-LO-QCD-v1'


class PortalField(Strict):
    name: str
    lorentz: Literal['Dirac','complex_scalar']
    su3_dimension: int = Field(ge=1)
    su2_dimension: int = Field(ge=1)
    hypercharge: float
    z2: Literal[-1,1]


class ScalarMatrixElements(Strict):
    convention: Literal['isospin_symmetric_one_body_LO'] = 'isospin_symmetric_one_body_LO'
    fud: Literal[.052] = .052
    fs: Literal[.043] = .043
    source: Literal['arXiv:1708.02245v2 below Table 1; fixed central inputs, no uncertainty fit'] = 'arXiv:1708.02245v2 below Table 1; fixed central inputs, no uncertainty fit'

    @model_validator(mode='after')
    def valid(self):
        if self.fud+self.fs>=1:raise ValueError('Light scalar sum must be below one')
        return self


class HiggsPortalSpec(Strict):
    template: Literal['sm_singlet_dirac_higgs_portal_cp_even_d5'] = 'sm_singlet_dirac_higgs_portal_cp_even_d5'
    fields: tuple[PortalField,...] = (
        PortalField(name='chi',lorentz='Dirac',su3_dimension=1,su2_dimension=1,hypercharge=0,z2=-1),
        PortalField(name='H',lorentz='complex_scalar',su3_dimension=1,su2_dimension=2,hypercharge=.5,z2=1))
    contraction: Literal['(chi_bar chi)(H_dagger_i H_i)'] = '(chi_bar chi)(H_dagger_i H_i)'
    gauge_group: Literal['SU3c_x_SU2L_x_U1Y'] = 'SU3c_x_SU2L_x_U1Y'
    cp: Literal['even'] = 'even'
    bare_mass_GeV: float = Field(default=50.,gt=0,le=1000)
    wilson: float = Field(default=.2,ge=-1,le=1)
    cutoff_GeV: float = Field(default=1000.,ge=1000)
    higgs_mass_GeV: float = Field(default=125.1,ge=120,le=130)
    vev_GeV: float = Field(default=246.,ge=240,le=250)
    hadronic: ScalarMatrixElements = ScalarMatrixElements()
    halo: Halo = Halo()
    applicability: Literal['ground_state_nuclei_one_body_coherent_Helm','archived_one_body_elastic_low_energy'] = 'ground_state_nuclei_one_body_coherent_Helm'
    stability: Literal['conserved_dark_U1_and_Z2_no_relic_prediction'] = 'conserved_dark_U1_and_Z2_no_relic_prediction'

    @model_validator(mode='after')
    def physical(self):
        required=[('chi','Dirac',1,1,0.,-1),('H','complex_scalar',1,2,.5,1)]
        actual=[(f.name,f.lorentz,f.su3_dimension,f.su2_dimension,f.hypercharge,f.z2) for f in self.fields]
        if actual!=required:raise ValueError('This compiler requires singlet Dirac chi and the SM Higgs doublet representations')
        mass=self.bare_mass_GeV+self.wilson/self.cutoff_GeV*self.vev_GeV**2/2
        if not 10<=mass<=1000:raise ValueError('Positive physical mass 10..1000 GeV required; mass-sign chiral rotations not implemented')
        if max(mass,self.vev_GeV,self.higgs_mass_GeV)/self.cutoff_GeV>.25:
            raise ValueError('Declared EFT benchmark requires mass, v, mh <= Lambda/4; not an error bound')
        return self

    @property
    def model_hash(self):return digest(self.model_dump(mode='json'))


def compile_portal(spec):
    spec=HiggsPortalSpec.model_validate(spec.model_dump(mode='json'))
    k=spec.wilson/spec.cutoff_GeV
    mass=spec.bare_mass_GeV+k*spec.vev_GeV**2/2
    light=spec.hadronic.fud+spec.hadronic.fs
    fG=1-light
    heavy={q:2*fG/27 for q in ('c','b','t')}
    fN=light+sum(heavy.values())
    yukawa=k*spec.vev_GeV
    # Tree amplitude y_chi (m_q/v)/(m_h^2+|q|^2) times scalar bilinears.
    # Match its mq-weighted contact coefficient at q=0, then decouple c,b,t.
    scalar_weighted=yukawa/(spec.vev_GeV*spec.higgs_mass_GeV**2)
    cp=scalar_weighted*MN_GEV*fN
    nucleon=ModelSpec(model_level='relativistic_EFT',mass_GeV=mass,
        terms=(Term(operator='SS',proton=cp,neutron=cp),),halo=spec.halo,
        cutoff_GeV=spec.higgs_mass_GeV,applicability=spec.applicability,
        provenance=PORTAL_VERSION+':'+spec.model_hash)
    nr,matching=compile_model(nucleon)
    dimension=2*{'Dirac':1.5,'complex_scalar':1.}[spec.fields[0].lorentz]+2*{'Dirac':1.5,'complex_scalar':1.}[spec.fields[1].lorentz]
    artifact=dict(version=PORTAL_VERSION,source_model_hash=spec.model_hash,source_model=spec.model_dump(mode='json'),
      lagrangian='L_SM + chi_bar(i slash(partial)-m0)chi - (C/Lambda)(chi_bar chi)(H_dagger H)',
      symmetry_checks=dict(gauge_singlet=True,hypercharge_sum=0,z2_product=1,hermitian_real_C=True,
                           portal_mass_dimension=dimension,sm_representation_checked=True),
      generator_scope='fixed invariant contraction compiler; no arbitrary field/operator enumeration',
      amplitude=dict(method='evaluated analytic tree template; not a symbolic algebra generator',
        quark_expression='[y_chi*(m_q/v)/(m_h^2+|q|^2)] [ubar_chi u_chi][ubar_q u_q]',
        normalization='ubar u=2m, metric +---, real C; common overall S-matrix phase omitted',
        scalar_mq_weighted_contact_GeV_minus3=scalar_weighted,
        retained_order='tree Higgs exchange; leading contact term at q=0; exact free-nucleon propagator benchmark provided separately'),
      independent_parameters=['bare_mass_GeV','wilson','cutoff_GeV'],
      fixed_inputs=['higgs_mass_GeV','vev_GeV','hadronic','halo'],
      derived=dict(physical_mass_GeV=mass,mass_shift_GeV=mass-spec.bare_mass_GeV,
        chi_chi_h_yukawa=k*spec.vev_GeV,chi_chi_hh_Lagrangian_coefficient=k/2,
        scalar_quark_mq_weighted_GeV_minus3=scalar_weighted,
        scalar_gluon_alphas_over_pi_GeV_minus3=-scalar_weighted/4,
        heavy_quarks_integrated=heavy,light_scalar_sum=light,fTG=fG,fN_one_body_LO=fN,
        c1p_GeV_minus2=cp,c1n_GeV_minus2=cp,scalar_pseudoscalar_mixing_angle=0.),
      electroweak_matching='tree h exchange; SM Yukawa mq/v cancels portal v; spacelike contact q^2 << mh^2',
      qcd_matching='Each c,b,t: mq qbar q -> -alpha_s/(12pi) G^2. Three-flavor trace anomaly at LO.',
      running='No numerical RG. mq qbar q invariant at retained LO; no NLO anomalous dimensions or threshold corrections.',
      accuracy='tree EW, LO heavy-quark decoupling, fixed isospin-symmetric scalar inputs; one-body Helm/archive. No precision error budget, two-body currents, loops or relic/collider inference.',
      sources=['https://arxiv.org/abs/1404.2283','https://arxiv.org/html/1708.02245v2'],
      nucleon_model_hash=nucleon.model_hash,nr_hash=nr.model_hash,nucleon_matching=matching)
    artifact['matching_hash']=digest(artifact)
    return nucleon,nr,artifact


def portal_amplitude(spec,momentum_GeV,angle):
    """Exact free-nucleon scalar Dirac amplitude with tree spacelike h propagator.
    Hadronic scalar form factors are retained at zero momentum at LO.
    """
    if not np.isfinite(momentum_GeV) or not 0<=momentum_GeV<=.05 or not np.isfinite(angle) or not 0<=angle<=np.pi:
        raise PhysicsError('outside_validity','Free-nucleon benchmark p<=.05 GeV, 0<=angle<=pi')
    nucleon,nr,artifact=compile_portal(spec)
    q2=2*momentum_GeV**2*(1-np.cos(angle))
    coefficient=nucleon.terms[0].proton*spec.higgs_mass_GeV**2/(spec.higgs_mass_GeV**2+q2)
    return coefficient*exact_bilinear_amplitude('SS',nr.mass_GeV,MN_GEV,momentum_GeV,angle)


def evaluate_portal(spec,dataset,backend=None):
    from .pipeline import evaluate_fixed
    nucleon,nr,matching=compile_portal(spec)
    result=evaluate_fixed(nucleon,dataset,backend)
    payload=dict(analysis_id=result['analysis_id'],dataset_hash=result['dataset_hash'],inference_tier='synthetic_test',
      evaluator_version=result['evaluator_version'],portal_version=PORTAL_VERSION,source_model_hash=spec.model_hash,
      matching=matching,forward=result,global_pvalue=None)
    payload['result_hash']=digest(payload)
    return payload


def verify_portal(result,dataset):
    from .pipeline import verify_evaluation
    payload=dict(result);claimed=payload.pop('result_hash')
    if digest(payload)!=claimed:raise ValueError('Portal result hash mismatch')
    spec=HiggsPortalSpec.model_validate(result['matching']['source_model'])
    nucleon,_,matching=compile_portal(spec)
    if matching!=result['matching'] or result['source_model_hash']!=spec.model_hash or result['forward']['model_hash']!=nucleon.model_hash:
        raise ValueError('Portal source/derived coefficient relationship mismatch')
    verify_evaluation(result['forward'],dataset)
    for key in ('analysis_id','dataset_hash','inference_tier','evaluator_version'):
        if result[key]!=result['forward'][key]:raise ValueError('Portal identity mismatch')
    return claimed


def run_portal(root,spec,config):
    from pathlib import Path
    import json,uuid
    from .search import source_fingerprint,snapshot_sources,utc
    from .detector import synthetic_dataset
    from .storage import write_json
    root=Path(root).resolve();source=source_fingerprint(root)
    gate=json.loads((root/'logs/validation_summary.json').read_text())
    if gate.get('status')!='passed' or gate.get('source_hash')!=source:raise ValueError('Run validate first')
    if config.inference_tier!='synthetic_test':raise PhysicsError('missing_data','Experimental portal inputs not validated')
    backend=None
    if config.nuclear_backend=='wimpydd_archive':
        from .nuclear_backend import prepare_archive
        backend=prepare_archive(root,np.linspace(.05,38,512),config.target)
    data=synthetic_dataset(config.seed,config.exposure_kg_day,0,backend,config.analysis_id)
    result=evaluate_portal(spec,data,backend);verify_portal(result,data)
    out=root/'portal_evaluations'/'synthetic_test'/(utc().replace(':','').replace('-','').split('.')[0]+'Z-'+uuid.uuid4().hex[:8])
    out.mkdir(parents=True)
    write_json(out/'source_model.json',spec.model_dump(mode='json'),True)
    write_json(out/'dataset.json',data,True);write_json(out/'result.json',result,True)
    write_json(out/'manifest.json',dict(status='completed',analysis_id=data['analysis_id'],inference_tier='synthetic_test',
      dataset_hash=data['dataset_hash'],source_hash=source,evaluator_version=result['evaluator_version'],
      portal_version=PORTAL_VERSION,source_model_hash=spec.model_hash,result_hash=result['result_hash'],
      physics_evaluations=1,fixture_generation_physics_calls=1,global_pvalue=None),True)
    snapshot_sources(root,out)
    return dict(output_dir=str(out),status='completed',signal_total=result['forward']['signal_total'],
      physical_mass_GeV=result['matching']['derived']['physical_mass_GeV'],result_hash=result['result_hash'])
