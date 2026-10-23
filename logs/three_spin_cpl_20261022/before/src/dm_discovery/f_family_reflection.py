"""Campaign-local, optional constructive F-family registry.

This composes already supported amplitude functions; it is not an automatic
theorem prover for arbitrary analytic functions. Unsupported inventions stay
pending. Registration never grants an exemption from the real evaluator.
"""
import copy
import json
from collections import Counter
import math
import numpy as np
from .agent_providers import strict_json
from .f_family_schema import (FamilyDefinition, FamilyRuntime, FamilyReflection,
                             FamilyInstance, ParameterExpression)
from .schemas import digest

VERSION = 'optional-f-family-reflection-1'
TOLERANCE = 2e-11


def registry_from_memory(memory):
    return {r['family_id']:r for row in memory
            if (r:=row.get('family_reflection',{})).get('status')=='registered'}


def definition(row):
    return FamilyDefinition.model_validate(row['definition'])


def compile_definition(d, *, values=None, optimize=None, candidate_id='family_seed', rationale='Registered F-family construction'):
    from .unified_schema import UnifiedCandidate, Coordinate
    template=UnifiedCandidate.model_validate(strict_json(d.template_json))
    if template.family_runtime_json: raise ValueError('Nested family macros are not allowed')
    paths={b.path for b in d.bindings}
    if paths & {p.path for p in template.coordinates}:
        raise ValueError('Template coordinates cannot independently vary correlated targets')
    vals={p.name:p.seed for p in d.parameters} if values is None else values
    runtime=FamilyRuntime(family_id=d.identity,definition=d,values=vals)
    active=set(vals) if optimize is None else set(optimize)
    if not active<=set(vals):raise ValueError('Unknown family optimization parameter')
    coords=tuple(template.coordinates)+tuple(Coordinate(path='family_parameters.'+p.name,
        lower=p.lower,upper=p.upper,scale=p.scale) for p in d.parameters if p.name in active)
    return UnifiedCandidate.model_validate(dict(template.model_dump(),id=candidate_id,rationale=rationale,
        coordinates=coords,family_runtime_json=runtime.model_dump_json()))


def instantiate(instance,registry):
    if instance.family_id not in registry:raise ValueError('Family has not passed registration in a prior round')
    if len(instance.parameter_names)!=len(instance.parameter_values) or len(set(instance.parameter_names))!=len(instance.parameter_names):
        raise ValueError('Unique complete family parameter names/values required')
    if len(set(instance.optimize_parameters))!=len(instance.optimize_parameters):raise ValueError('Duplicate optimized family parameter')
    return compile_definition(definition(registry[instance.family_id]),
        values=dict(zip(instance.parameter_names,instance.parameter_values)),optimize=instance.optimize_parameters,
        candidate_id=instance.id,rationale=instance.rationale)


def authorize(item,registry):
    from .unified_schema import UnifiedCandidate, leaf
    r=item.runtime()
    if r.family_id not in registry or r.definition!=definition(registry[r.family_id]):
        raise ValueError('Unregistered or altered family definition')
    t=UnifiedCandidate.model_validate(strict_json(r.definition.template_json))
    if item.family!=t.family or item.normalization!=t.normalization:raise ValueError('Family native type/normalization changed')
    expected=t.card().model_dump(mode='json');actual=item.card().model_dump(mode='json')
    coordinates={p.path:p for p in t.coordinates}
    for path,q in coordinates.items():
        values,key=leaf(actual,path)
        if not q.lower<=values[key]<=q.upper:
            raise ValueError('Fixed family coordinate outside registered template interval')
    for p in item.coordinates:
        if p.path.startswith('family_parameters.'):continue
        q=coordinates.get(p.path)
        if q is None or q.scale!=p.scale or not q.lower<=p.lower<p.upper<=q.upper:
            raise ValueError('Family native coordinate outside registered template')
    for path in set(coordinates)|{b.path for b in r.definition.bindings}:
        a,k=leaf(actual,path);e,j=leaf(expected,path);a[k]=e[j]
    actual.pop('name',None);expected.pop('name',None)
    if actual!=expected:raise ValueError('Family native template changed outside declared coordinates')


def correlation_signature(d):
    """Conservative incidence/degree signature, not a physical quotient.

Ignore labels, seeds, coefficient magnitudes and intervals. Thus float jitter
cannot count as a new family. It deliberately undercounts distinct correlations.
"""
    from .exploration_policy import structure_id
    from .unified_schema import UnifiedCandidate, Coordinate
    t=UnifiedCandidate.model_validate(strict_json(d.template_json))
    # Every bound coefficient is a formal independent leaf for the native
    # support signature, even when a correlated seed happens to be zero.
    coords=tuple(t.coordinates)+tuple(Coordinate(path=b.path,lower=-1e6,upper=1e6) for b in d.bindings)
    # This is a formal support-tracing view, never a DE candidate. Expanded
    # targets can outnumber actual shared parameters and may exceed their box;
    # applying the 32-DE-coordinate cap here would reject valid correlations.
    t=t.model_copy(update={'coordinates':coords})
    card=t.card().model_dump(mode='json')
    def target(b):
        base,index,component,*_=b.path.split('.')
        if base=='exchanges':
            exchange=card[base][int(index)]
            tensor={k:exchange[k] for k in ('kind','tensor') if k in exchange}
            return (json.dumps(tensor,sort_keys=True),'.'.join(b.path.split('.')[2:]),b.expression.degree)
        tensor={k:v for k,v in card[base][int(index)].items()
                if k not in ('proton','neutron','proton_imag','neutron_imag')}
        # Ignore term indices and AST leaf positions: reordering or syntactic
        # rewrites must not purchase a new-family slot. This coarse signature
        # deliberately merges some scientifically distinct correlations.
        return (json.dumps(tensor,sort_keys=True),component,b.expression.degree)
    groups=sorted(sorted({target(b) for b in d.bindings if p.name in b.expression.active_names}) for p in d.parameters)
    return digest(dict(native_support=structure_id(t),parameter_incidence=groups))


def context(memory,round_index,config):
    registry=registry_from_memory(memory)
    due=round_index>1 and (round_index-1)%20==0
    recent=[r for r in memory if round_index-20<=r['round']<round_index]
    prior=[dict(round=r['round'],**{k:v for k,v in r['family_reflection'].items()
             if k in ('status','reason','family_id','required_support')}) for r in memory if r.get('family_reflection')]
    boundaries=[dict(round=r['round'],flags=r.get('optimization_feedback',{}).get('boundary_flags',[]))
                for r in recent if r.get('optimization_feedback',{}).get('boundary_flags')]
    all_flags=[flag for row in boundaries for flag in row['flags']]
    families=[]
    # Full definitions/certificates remain in committed memory. Bound the API
    # view independently of history compaction; long Unicode formulas must not
    # make a late campaign uncallable. All IDs remain selectable in the backend.
    for key,row in list(registry.items())[-8:]:
        d=definition(row)
        formula=row['proposal']['formula']
        families.append(dict(family_id=key,name=d.name,formula=formula[:200],formula_truncated=len(formula)>200,
            parameters=[p.model_dump(mode='json') for p in d.parameters],
            template_family=json.loads(d.template_json)['family'],registered_round=row['round'],
            full_ref=f'family_reflections/round_{row["round"]}.json',
            validation_scope='Native composition/compiler + seed physics; every instance retains hard gates'))
    return dict(version=VERSION,due=due,completed_window=[round_index-20,round_index-1] if due else None,
        physical_coverage_ref='physics_coverage in the proposal context; includes every spin/branch and bounded mechanism representatives',
        window_summary=dict(rounds=sorted({r['round'] for r in recent}),
            outcomes=dict(sum((Counter(r.get('outcome_counts',{})) for r in recent),Counter())),
            boundary_counts=dict(Counter(f.get('kind','unknown') for f in all_flags)),
            boundary_flags=[dict(round=r['round'],flags=r['flags'][:8],total_flags=len(r['flags'])) for r in boundaries[-4:]],
            boundary_selection='latest four affected rounds, first eight flags each; full optimization feedback remains saved'),
        recent_decisions=[dict(r,reason=r.get('reason','')[:300],
            required_support=[s[:200] for s in r.get('required_support',[])[:4]],details_bounded=True) for r in prior[-4:]],registry=families,
        registry_selection=dict(total=len(registry),detailed=len(families),rule='newest eight; complete local registry validates all IDs',
            all_ids=list(registry),omitted_details=len(registry)>len(families)),
        reflection_schema=FamilyReflection.model_json_schema() if due else None,
        construction_schema=FamilyDefinition.model_json_schema() if due else None,
        instructions=[
            'Before considering a new F family, review missing spins/branches, covariant coverage, repeated refinements and failed versus untested sectors. A plateau within PP is not evidence about SP, other spins, transitions or combinations. Reflect this in the ordinary proposal strategy even if you decline a new family. Assigned exploration coverage remains mandatory.',
            'At due rounds only, optionally put one FamilyReflection JSON string in reflection_json; null or decision=decline is legitimate. No extra provider call.',
            'Use the complete-window summary, memory, optimization boundaries, hard-gate failures and available 2D residual/bin contributions. These are in-sample hints. Explain why optimization or a different parameter box is insufficient before proposing a new family.',
            'Automatic registration supports new shared-parameter compositions of native F functions, not new mathematical primitives. template_json is an ordinary UnifiedCandidate JSON without family runtime; bindings tie dimensionless F coefficient leaves or registered three-point couplings through bounded parameter polynomials.',
            'The template may contain native contacts and registered factorized poles/cuts. No invented denominator, arbitrary complex function, code, or hidden change of species, units, halo, data, background or reward is accepted.',
            'For unsupported functions use analytic_class=new_primitive and explicitly list required_support. They stay pending, with no score or exploration credit.',
            'Already independently selectable native coefficients do not need a new family. Correlations must be meaningful and are retained during DE. Registration checks do not certify the whole parameter interval or all channels/energies.',
            'Registered families become available NEXT round via family_candidates with family_id, all parameter_names/values, optimize_parameters and rationale. They are optional; ordinary candidates remain available.',
            'A first evaluated registered family is separately recorded as new-family exploration. Merely proposing or renaming one does not pay the 25% quota. All evaluated instances still pass the existing physical evaluator. No novelty bonus changes the reward.',
            'No global significance calibration is inherited from a different search policy.'])


def _independent_value(e,values):
    # Separate high-precision recursive interpreter, not the Fraction compiler.
    import mpmath as mp
    if e.op=='constant':return mp.mpf(e.value)
    if e.op=='parameter':return mp.mpf(values[e.name])
    if e.op=='add':return mp.fsum(_independent_value(a,values) for a in e.args)
    if e.op=='multiply':return mp.fprod(_independent_value(a,values) for a in e.args)
    return _independent_value(e.args[0],values)**e.power


def validate_definition(d,config):
    """Bounded compiler checks plus actual seed matching and hard unitarity.

Three parameter probes, nine CM points x two nucleons at each probe. Matrix
comparison shares native spin/physics routines: it validates this compiler,
not a new independent nuclear or experimental benchmark.
"""
    import mpmath as mp
    from .unified_schema import UnifiedCandidate, parse_proposal, leaf
    from .amplitude_extensions import TransitionPoint
    from .physics import MN_GEV
    from .unified_evaluator import audits
    from .unitarity_gate import enforce, GateFailure
    from .incoming_population import population_audit
    t=UnifiedCandidate.model_validate(strict_json(d.template_json))
    if t.family_runtime_json:raise ValueError('Nested family definitions are forbidden')
    if not any(sum(p.name in b.expression.active_names for b in d.bindings)>1 for p in d.parameters):
        return dict(status='already_native',reason='Independent native coefficient choices need no family registration')
    runtime=compile_definition(d)
    # Apply the same run-degree rules as ordinary candidates, without trying
    # to authorize a registry entry that does not exist yet.
    native=runtime.model_dump(mode='json');native['family_runtime_json']=None
    native['amplitude_json']=runtime.card().model_dump_json()
    native['coordinates']=[x.model_dump(mode='json') for x in t.coordinates]
    parse_proposal(json.dumps(dict(round=1,memory_hash='0'*64,strategy='validation',candidates=[native])),
        dict(round=1,memory_hash='0'*64),config)
    signature=correlation_signature(d)
    samples=[{p.name:p.seed for p in d.parameters},
             {p.name:p.lower for p in d.parameters}, {p.name:p.upper for p in d.parameters}]
    comparisons=[];function_errors=[]
    with mp.workdps(80):
        for values in samples:
            item=compile_definition(d,values=values);card=item.card()
            direct=json.loads(t.amplitude_json)
            for b in d.bindings:
                ref=float(_independent_value(b.expression,values))
                got=b.expression.evaluate(values)
                if not math.isfinite(ref):raise ArithmeticError('Nonfinite independent family coefficient')
                function_errors.append(abs(got-ref)/max(abs(got),abs(ref),1e-300))
                obj,key=leaf(direct,b.path);obj[key]=ref
            other=type(card).model_validate(direct)
            # Threshold, collinear and interior points. Finite probe checks;
            # all trial points still have to pass evaluator gates during DE.
            for kinetic in (1e-5,.003,.1):
                energy=max(card.mass_GeV,card.mass_GeV+card.delta_keV*1e-6)+MN_GEV+kinetic
                for angle in (-1.,.23,1.):
                    point=TransitionPoint(m_chi=card.mass_GeV,m_chi_out=card.mass_GeV+card.delta_keV*1e-6,
                        m_target=MN_GEV,sqrt_s=energy,cos_theta=angle)
                    for nucleon in ('proton','neutron'):
                        a=card.matrix(point,nucleon);b=other.matrix(point,nucleon)
                        if not np.isfinite(a).all() or not np.isfinite(b).all():raise ArithmeticError('Nonfinite spin-resolved matrix')
                        scale=max(float(np.max(np.abs(z))) for z in (a.real,a.imag,b.real,b.imag))
                        if scale:
                            aa,bb=a/scale,b/scale
                            err=float(np.linalg.norm(aa-bb)/max(np.linalg.norm(aa),np.linalg.norm(bb)))
                        else:err=0.
                        if not math.isfinite(err):raise ArithmeticError('Unresolved spin-matrix comparison norm')
                        comparisons.append(dict(kinetic_GeV=kinetic,cos_theta=angle,nucleon=nucleon,error=err))
    if max(function_errors+ [r['error'] for r in comparisons])>TOLERANCE:
        raise ArithmeticError('Independent family compiler comparison exceeds declared tolerance')
    seed=runtime.card()
    population=population_audit(seed)
    if population['status'] in ('below_float_range','exact_zero_population'):
        raise ValueError('Family seed has no representable incoming population')
    try:
        matching,wave=audits(runtime.family,seed,config.unitarity)
        gate=enforce(wave,1.,config.unitarity)
    except GateFailure as e:
        return dict(status='validation_failed',reason=str(e),failure_class=e.status,failure=e.feedback)
    return dict(status='validated',scope='native composition + independent coefficient interpreter and full spin-matrix compiler comparison; seed matching/unitarity only, no detector fit or whole-box certificate',
        signature=signature,tolerance=TOLERANCE,parameter_probes=3,matrix_comparisons=comparisons,
        max_coefficient_error=max(function_errors),max_matrix_error=max(r['error'] for r in comparisons),
        matching=matching,seed_unitarity=gate,population_status=population['status'],
        analytic_validation='Inherited native local/SCT or registered sewn pole/cut construction; no new analytic primitive',
        dimensions='Only dimensionless native F coefficient leaves or registered three-point couplings are replaced; external tensors and dimensional prefactors are unchanged',
        full_parameter_region_certified=False,independent_nuclear_validation=False,experimental_fits=0)


def process(response,ctx,memory,config,ledger):
    """Separate from ordinary parsing: bad optional reflection need not lose a fit."""
    n=ctx['round'];c=ctx['family_reflection'];base=dict(round=n,version=VERSION)
    try:
        raw=strict_json(response['value']['text'])
        text=raw.get('reflection_json')
        if not c['due']:
            return dict(base,status='not_due',reason='Reflection cannot be submitted outside a twenty-round boundary') if text else None
        if not text:return dict(base,status='declined',reason='No optional extension proposed')
        if not isinstance(text,str) or len(text)>40000:raise ValueError('Bounded JSON reflection string required')
        p=FamilyReflection.model_validate(strict_json(text))
        if any(r<1 or r>=n for r in p.evidence_rounds):raise ValueError('Reflection evidence must refer to completed rounds')
        if p.decision=='propose' and not any(n-20<=r<n for r in p.evidence_rounds):
            raise ValueError('Reflection must address the just-completed feedback window')
        base['proposal']=p.model_dump(mode='json')
        if p.decision=='decline':return dict(base,status='declined',reason=p.reason)
        if p.analytic_class=='new_primitive' or p.construction_json is None:
            return dict(base,status='pending_support',reason='No validated native compiler for the proposed analytic primitive',
                required_support=list(p.required_support) or ['constructive amplitude definition','analytic/pole/cut proof','stable evaluator','matching and independent benchmarks'])
        d=FamilyDefinition.model_validate(strict_json(p.construction_json))
        from .unified_schema import UnifiedCandidate
        t=UnifiedCandidate.model_validate(strict_json(d.template_json))
        loops=any('loop' in e.kind or 'self_energy' in e.kind for e in t.card().exchanges)
        expected='registered_loops' if loops else 'registered_poles' if t.card().exchanges else 'contact'
        if p.analytic_class!=expected:raise ValueError('Declared analytic class disagrees with native construction')
        signature=correlation_signature(d)
        if any(r.get('signature')==signature for r in registry_from_memory(memory).values()):
            return dict(base,status='redundant',reason='This native support and parameter-incidence pattern is already registered; labels, coefficient jitter and bounds do not create a family')
        if ledger.counters()['reserved'].get('family_validation',0)>=config.max_family_validations:
            return dict(base,status='pending_budget',reason='Declared family-validation budget exhausted')
        def validate_once():
            from .unitarity_gate import GateFailure
            try:return validate_definition(d,config)
            except GateFailure as e:
                return dict(status='validation_failed',reason=str(e),failure_class=e.status,failure=e.feedback)
            except (ArithmeticError,np.linalg.LinAlgError) as e:
                return dict(status='validation_failed',reason=str(e)[:1500],failure_class='numerical_unresolved')
            except NotImplementedError as e:
                return dict(status='pending_support',reason=str(e)[:1500],required_support=[str(e)[:1500]])
            except ValueError as e:
                return dict(status='validation_failed',reason=str(e)[:1500],failure_class='validation_or_unsupported')
        result=ledger.perform('family_validation',dict(round=n,definition=d.identity,version=VERSION),validate_once)
        if result['status']!='returned':
            return dict(base,status='validation_failed',reason=result.get('reason',result['error_type']),
                failure_class='numerical_unresolved' if result['error_type'] in ('ArithmeticError','NumericalAmplitudeError','LinAlgError') else 'validation_or_unsupported',
                validation_result=result)
        certificate=result['value']
        if certificate['status']!='validated':return dict(base,**certificate)
        return dict(base,status='registered',family_id=d.identity,signature=signature,definition=d.model_dump(mode='json'),
            certificate=certificate,reason='Validated native family construction; available from the next proposal, every evaluated point retains all hard gates')
    except (ValueError,KeyError,TypeError,ArithmeticError,RecursionError) as e:
        return dict(base,status='invalid',reason=str(e)[:1500])


def report(memory):
    rows=[r['family_reflection'] for r in memory if r.get('family_reflection')]
    uses=[r for r in memory if r.get('search_audit',{}).get('family_id') and r.get('evaluations',0)>0]
    return dict(version=VERSION,decisions=dict(Counter(r['status'] for r in rows)),
        proposed=sum(r.get('proposal',{}).get('decision')=='propose' for r in rows),
        registered=len(registry_from_memory(memory)),evaluated_instances=len(uses),
        scored_instances=sum(bool(r.get('best')) for r in uses),
        evaluated_families=len({r['search_audit']['family_id'] for r in uses}),
        new_analytic_primitives=0,global_pvalue=None,
        interpretation='Reusable correlated native F families; registration is neither a discovery nor blanket physical certification')
