"""Finite background choices; no executable hypotheses or invented tail priors."""
import copy
from typing import Literal
from pydantic import Field, model_validator
from .schemas import Strict, digest
from .sm_processes import ProcessCard, CAPABILITIES

VERSION = 'AC-SM-competition-2'
SCENARIOS = {
    'reference': dict(split=False, free=False, transfer=1., tier='reference_conditional_recast'),
    'ec_selection_split': dict(split=True, free=False, transfer=1., tier='uncalibrated_selection_stress'),
    'atmospheric_free_bands': dict(split=False, free=True, transfer=1., tier='permissive_flux_stress'),
    'joint_SM': dict(split=True, free=True, transfer=1., tier='joint_permissive_stress'),
    'mssi_transfer_half': dict(split=False, free=False, transfer=.5, tier='uncalibrated_transfer_stress'),
    'mssi_transfer_double': dict(split=False, free=False, transfer=2., tier='uncalibrated_transfer_stress'),
}
FAMILIES = {
    'neutron': dict(available='Nine evaluated Xe elastic incident-energy mixture components; shared veto constraints.',
        missing='Source-specific production, transport, multiplicity and energy-dependent veto; muon sources need separate transfer.'),
    'neutrino': dict(available='Constrained atmospheric elastic spectrum; optional free four-band stress. Existing soft NR retained.',
        missing='Validated site-specific spectral covariance and nuclear inelastic channels.'),
    'ordinary_ER': dict(available='Existing conditional ER strips and shared calibrated gains, profiled in every scenario.',
        missing='Source-resolved selected distributions and calibrated extreme recombination tails.'),
    'EC_DEC': dict(available='Existing Xe124/I125 activity, branches and measured low-shell response; optional split selection.',
        missing='High-shell joint light/charge fluctuation and selection covariance.'),
    'MSSI': dict(available='Separate wall/RFR components and disjoint controls; optional fixed transfer factor stress.',
        missing='Selected geometry/charge-loss distributions and measured control-to-science transfer covariance.'),
    'AC': dict(available='Existing accidental component with independent unphysical-drift-time control.',
        missing='New waveform-level coincidence shape and rare-tail transfer covariance.'),
}
Scenario = Literal['reference','ec_selection_split','atmospheric_free_bands','joint_SM',
                   'mssi_transfer_half','mssi_transfer_double']


class Choice(Strict):
    kind: Literal['background_only','dm_plus_background','research_only','sm_process']
    scenario: Scenario
    focus: Literal['neutron','neutrino','ordinary_ER','EC_DEC','MSSI','AC']
    rationale: str = Field(min_length=1,max_length=1200)
    companion_prediction: str = Field(min_length=1,max_length=1200)
    required_inputs: tuple[str,...] = Field(max_length=8)
    process: ProcessCard | None = None

    @model_validator(mode='after')
    def inputs(self):
        if any(not x.strip() or len(x)>500 for x in self.required_inputs):
            raise ValueError('Required inputs must be bounded nonempty descriptions')
        if (self.kind=='research_only') != bool(self.required_inputs):
            raise ValueError('Missing-input research is unscored; executable choices cannot declare missing required inputs')
        if (self.kind=='sm_process') != (self.process is not None):
            raise ValueError('Only sm_process requires a microscopic process card')
        if self.process is not None and (self.scenario!='reference' or self.focus!=CAPABILITIES[self.process.channel]['focus']):
            raise ValueError('Process card requires reference scenario and matching particle focus')
        return self


def envelope_schema(amplitude_schema):
    c=Choice.model_json_schema()
    # Shared provider grammar: constraints are enforced locally too.
    def clean(x):
        if isinstance(x,dict):
            for key in ('title','minLength','maxLength','minItems','maxItems'):x.pop(key,None)
            for v in x.values():clean(v)
        elif isinstance(x,list):
            for v in x:clean(v)
    clean(c)
    amp=copy.deepcopy(amplitude_schema)
    definitions=amp.pop('$defs',{})
    for name,value in c.pop('$defs',{}).items():
        if name in definitions and definitions[name]!=value:raise ValueError('Conflicting schema definition')
        definitions[name]=value
    schema=dict(type='object',additionalProperties=False,properties=dict(
        round=dict(type='integer'),memory_hash=dict(type='string'),explanation=c,
        amplitude=dict(anyOf=[amp,dict(type='null')])))
    schema['required']=list(schema['properties'])
    if definitions:schema['$defs']=definitions
    return schema


def unwrap(raw,context):
    if not isinstance(raw,dict) or set(raw)!={'round','memory_hash','explanation','amplitude'}:
        raise ValueError('SM proposal requires the exact explanation envelope')
    if type(raw['round']) is not int or raw['round']!=context['round'] or raw['memory_hash']!=context['memory_hash']:
        raise ValueError('Stale SM round or memory hash')
    choice=Choice.model_validate(raw['explanation'])
    amp=raw['amplitude']
    if choice.kind=='dm_plus_background':
        if not isinstance(amp,dict):raise ValueError('DM explanation requires a native amplitude proposal')
        if amp.get('round')!=raw['round'] or amp.get('memory_hash')!=raw['memory_hash']:
            raise ValueError('Amplitude and explanation provenance differ')
    elif amp is not None:raise ValueError('Background/research explanations must not carry a dummy DM batch')
    return choice,amp


def wrap(context,amplitude=None,*,kind='dm_plus_background',scenario='reference',focus='neutron'):
    return dict(round=context['round'],memory_hash=context['memory_hash'],amplitude=amplitude,
        explanation=dict(kind=kind,scenario=scenario,focus=focus,
            rationale='Offline routing fixture, not scientific evidence.',
            companion_prediction='Check all disjoint samples together.',
            required_inputs=['Missing selected response'] if kind=='research_only' else []))


def add_context(context,history):
    ctx=copy.deepcopy(context)
    latest={}
    for r in history:
        if r.get('sm_result') and r.get('sm_choice',{}).get('kind')=='background_only':
            result=r['sm_result'];diag=result.get('diagnostics',{})
            latest[r['sm_choice']['scenario']]=dict(round=r['round'],status=result['status'],
                diagnostics={k:diag[k] for k in ('samples','auxiliary_nll','nll','vs_reference') if k in diag},
                full_result_hash=digest(result),artifact=f"rounds/{r['round']:04d}.json")
    ctx['sm_competition']=dict(version=VERSION,registry_hash=digest(dict(scenarios=SCENARIOS,families=FAMILIES,processes=CAPABILITIES)),
        families=FAMILIES,scenarios=SCENARIOS,processes=CAPABILITIES,
        process_card_schema=ProcessCard.model_json_schema(),
        recent_process_fits=[dict(round=r['round'],choice=r['sm_choice'],result=r['sm_result'])
            for r in history if r.get('sm_result') and r.get('sm_choice',{}).get('kind')=='sm_process'][-3:],
        latest_background_fits=latest,
        history=[dict(round=r['round'],kind=r['sm_choice']['kind'],scenario=r['sm_choice']['scenario'],
            focus=r['sm_choice']['focus'],status=(r.get('sm_result') or {}).get('status'),
            q=(r.get('best_q') or {}).get('q'),reward=(r.get('best_q') or {}).get('reward'),
            record_hash=digest(r)) for r in history if r.get('sm_choice')],
        recent_hypotheses=[dict(round=r['round'],choice=r['sm_choice']) for r in history if r.get('sm_choice')][-3:],
        rules='All six families coexist. Focus is explanatory metadata, not a new component or source. '
            'Choose background_only with amplitude=null, dm_plus_background with the complete native proposal, '
            'or research_only with required_inputs and amplitude=null. sm_process uses amplitude=null and an explicit process card; '
            'one incident-population card costs one point plus bounded nuisance profiles, not a DM 400/1000-point batch. '
            'For neutrons supply 1..4 sorted distinct incident energies in [0.5,20] MeV and positive incoming weights summing to 1. '
            'Other process channels require empty energies_MeV and weights arrays. The fixed atmospheric flux is not adjustable. '
            'Missing selected ER/transport inputs remain not_evaluable. Process q/reward are null; joint sample and auxiliary NLLs are diagnostics only. '
            'No new tails, rates or priors from prose. '
            'Only registered scenario changes are allowed. q is the DM increment against the SAME background; '
            'pure-background q=0 is an identity, not a goodness-of-fit score. Do not rank different background '
            'scenarios by q, reward or raw total NLL. Stress tests are not measured uncertainties. '
            'A DM batch still obeys all category and point-count rules. A background round consumes a proposal '
            'and bounded profile work, zero DM points, and does not satisfy DM category coverage.')
    ctx['response_instructions']+=' Return the SM explanation envelope; all amplitude instructions apply only when amplitude is non-null.'
    ctx['grammar']['instructions']=ctx['response_instructions']
    return ctx


def research_result(choice):
    return dict(status='not_evaluable',q=None,reward=None,physical_exclusion=False,
        scenario=choice.scenario,focus=choice.focus,required_inputs=list(choice.required_inputs),
        capability_gap=FAMILIES[choice.focus]['missing'],global_pvalue=None)
