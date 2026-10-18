"""Render results from audited artifacts; no evaluator or proposal calls."""
import json
from collections import Counter
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from dm_discovery.schemas import digest
from dm_discovery.unified_schema import UnifiedCandidate, FAMILIES
from benchmarks.assistant60_transport_20261018 import ROOT, BASE, SPINS


def expression(e):
    terms = []
    for (a,b), value in sorted(e.polynomial().items()):
        factor = (' x' if a == 1 else f' x^{a}' if a else '') + (' y' if b == 1 else f' y^{b}' if b else '')
        terms.append(f'{value:+.10g}{factor}')
    return ' '.join(terms).lstrip('+') if terms else '0'


def label(row):
    c = FAMILIES[row['family']].model_validate(row['best']['card']) if row['best'] else None
    if c is None:
        item = UnifiedCandidate.model_validate(json.load(open(BASE/'proposals'/row['spin']/f'round_{row["round"]}.json'))['candidates'][0])
        c = item.card()
    parts = []
    for b in getattr(c, 'terms', getattr(c, 'blocks', ())):
        if getattr(b, 'contact', None):
            t = b.contact
            parts.append(t.left+t.right if hasattr(t,'left') else 'epsilon(P,k,l)' if t.epsilon else 'regular vector contact')
        elif getattr(b,'direction',None) is not None:
            parts.append('A'+str(b.direction+1) if isinstance(b.direction,int) else
                         (b.tensor+'*' if hasattr(b,'tensor') else '')+b.direction)
    parts.extend(e.kind for e in c.exchanges)
    return '+'.join(parts)


def main():
    delivery=BASE/'delivery';audit=json.load(open(delivery/'audit.json'));rows=json.load(open(delivery/'all_rounds.json'))
    titles=dict(s0='0',s05='1/2',s1='1')
    lines=['# Assistant-directed search: 20 rounds per spin (2026-10-18)', '',
        'Completed 60 assistant-authored proposal/feedback rounds, with separate persistent LangGraph states for spin 0, 1/2 and 1. '
        'The assistant used cross-spin feedback and shared controls; these are not statistically independent searches. '
        'No deterministic mock proposals or external model API calls were used. Physics source, data and backgrounds were frozen.', '',
        '**Interpretation:** these are conditional nucleon-amplitude candidates in the current approximate LZ recast, not identified particles or complete UV theories. '
        'The search was finite (six DE population members, one generation per round, no polish). Masses/splittings below are best evaluated points, not confidence intervals. '
        'All results have `global_pvalue=null`; q is not converted to sigma.', '',
        '| Spin | Rounds | DE calls | Unique physics evaluations | Scored DE points | Native structural signatures |',
        '|---|---:|---:|---:|---:|---:|']
    for s in SPINS:
        r=audit['spins'][s];lines.append(f'| {titles[s]} | {r["rounds"]} | {r["evaluated_parameter_points"]} | {r["counters"]["reserved"]["physics"]} | {r["scored_points"]} | {r["syntactic_structures"]} |')
    lines += ['', 'Structural signatures distinguish native species/branch, spin blocks, polynomial monomial support and registered exchange topology. '
        'They are not counts of linearly independent physical theories. Repeated refinements and cross-spin translations remain visible in the full ledger.', '',
        '## Best evaluated amplitudes', '',
        '| Spin | Ranking | Round | Structure | m (GeV) | delta (keV) | q | Recorded reward | Selected signal count |',
        '|---|---|---:|---|---:|---:|---:|---:|---:|']
    bests={}
    for s in SPINS:
        bests[s]={}
        for kind in ('best_q','best_reward'):
            row=audit['spins'][s][kind];b=row['best'];c=FAMILIES[row['family']].model_validate(b['card'])
            lines.append(f'| {titles[s]} | {kind} | {row["round"]} | {label(row)} | {c.mass_GeV:.6f} | {c.delta_keV:.6f} | {b["q"]:.9f} | {b["reward"]:.9f} | {b["selected_signal_count"]:.8f} |')
            ident=digest(dict(family=row['family'],card=c.identity,normalization=b['normalization']))
            full=json.load(open(BASE/s/'work/physics'/f'{ident}.json'))['value']
            bests[s][kind]=dict(row=row,full_physics=full,
                fitted_coefficient_GeV_minus2=c.coefficient_GeV_minus2*b['amplitude_scale'])
    lines += ['', 'q = 2(NLL_null - NLL_candidate). Recorded reward is q minus 0.05 times '
        '(number of blocks + 0.5 polynomial slots in the **proposal card** + 4 exchange blocks + number of DE coordinates). '
        'It is an explicitly coordinate- and proposal-dependent heuristic, not AIC/BIC/evidence. '
        'In particular, moving a previously fitted zero coefficient into a new proposal can change the slot cost without changing the physical amplitude. '
        'The original rewards were preserved; no post-hoc ranking values were edited. Compare raw q separately.', '',
        '## Explicit winner definitions and F', '',
        r'Let x=-t/(0.25 GeV)^2 and G be the fitted coefficient reported below. For these winners:', '',
        r'$$\mathcal M_N^{(0)}=F_N(t)(m_a+m_b)\bar u_N(p_4)i\gamma_5u_N(p_2),$$',
        r'$$\mathcal M_N^{(1/2)}=F_N(t)[\bar u_b(p_3)u_a(p_1)][\bar u_N(p_4)i\gamma_5u_N(p_2)],$$',
        r'$$\mathcal M_N^{(1)}=F_N(t)[-\epsilon_b^*(p_3)\cdot\epsilon_a(p_1)](m_a+m_b)\bar u_N(p_4)i\gamma_5u_N(p_2).$$', '',
        'The amplitudes use the source conventions ubar u=2m, metric +---, and N=p,n. Each displayed covariant has dimension two, so F has dimension minus two. '
        'They are different relativistic amplitudes, with a common leading nuclear response when dark spin is a spectator. '
        'Equality of this response does not prove exact equivalence at all velocities or for other observables.', '']
    for s in SPINS:
        for kind in ('best_q','best_reward'):
            v=bests[s][kind];b=v['row']['best'];c=FAMILIES[v['row']['family']].model_validate(b['card']);block=getattr(c,'terms',getattr(c,'blocks',()))[0]
            lines += [f'### Spin {titles[s]} — {kind}, round {v["row"]["round"]}', '',
                f'- Species: `{c.species}`; incoming mass fraction: {c.population.incoming_mass_fraction} (conditional assumption, no relic-density prediction).',
                f'- Fitted G = {v["fitted_coefficient_GeV_minus2"]:.12g} GeV^-2. This equals the reference coefficient times the saved fitted amplitude scale.',
                f'- F_p/G = ({expression(block.proton)}) + i({expression(block.proton_imag)}).',
                f'- F_n/G = ({expression(block.neutron)}) + i({expression(block.neutron_imag)}).',
                f'- Tested fitted partial-wave maximum: {v["full_physics"]["fitted_partial_wave"]:.8g}; profile upper limit active: {b["profile_limit_active"]}.', '']
    controls={}
    for n in (16,20):
        controls[n]={}
        for s in SPINS:
            item=UnifiedCandidate.model_validate(json.load(open(BASE/'proposals'/s/f'round_{n}.json'))['candidates'][0])
            ident=digest(dict(family=item.family,card=item.card().identity,normalization=item.normalization))
            v=json.load(open(BASE/s/'work/physics'/f'{ident}.json'))['value']
            controls[n][s]=dict(q=v['q'],selected_signal_count=v['selected_signal_count'])
    lines += ['## Common-point controls and historical comparison', '']
    for n,cs in controls.items():
        qs=[r['q'] for r in cs.values()]
        lines.append(f'- Round {n} shared starting point: q = '+', '.join(f'{titles[s]}: {cs[s]["q"]:.12f}' for s in SPINS)+f'; spread {max(qs)-min(qs):.3g}.')
    old=[8.415254135512214,8.618191232020763,8.618181118220491]
    for s,q in zip(SPINS,old):
        lines.append(f'- Spin {titles[s]} historical frozen-data anchor q={q:.9f}, reproduced in round 1; current best q={audit["spins"][s]["best_q"]["best"]["q"]:.9f}.')
    h=[r for r in rows if r['spin']=='s05' and r['round']==18][0]
    lines += [f'- Registered fixed-coupling Higgsino benchmark: round 18 q={h["best"]["q"]:.9f}, m={h["best"]["card"]["mass_GeV"]:.6f} GeV, delta={h["best"]["card"]["delta_keV"]:.6f} keV, selected count={h["best"]["selected_signal_count"]:.6f}. '
        'This includes the registered pure-doublet radiative population approximation and fixes the signal normalization. It is not the full electroweak/SUSY/relic-density model. '
        'Its lower fit improvement is not a calibrated comparison with the more flexible F candidates.', '',
        '## Coverage, failures and limitations', '',
        '- Evaluated local contact mixtures, linear momentum dressings, p/n interference, complex transition phases, elastic/endo/exothermic channels, permitted real/Majorana examples, registered scalar poles and scalar-pair self-energy loops. '
        'General s-dependent nuclear currents and the full 4/16/36 generic coordinate spaces are not all scorable; this campaign did not repair or expand the evaluator.',
        '- The shared response uses the current leading/hybrid NR nuclear embedding and approximate detector likelihood. A common-point degeneracy is a result within that implementation, not a universal claim that spin can never be measured.',
        '- Generic normalization is fitted with the declared incoming fraction; only the named fixed benchmark predicts its normalization in the registered approximation. Exothermic fits assume an available heavy population and do not establish its cosmological survival.',
        '- The finite-energy partial-wave test is necessary and performed at the implementation\'s declared energies; it is not a full S-matrix/UV certificate. Contact/species/dimension constraints are checked by the native schemas.',
        '- Data remain the latest frozen LZ approximate recast with measured EC/selection inputs, tagged neutron constraints and the atmospheric template. Missing official response/background information is not repaired by this search. Fermi/CMS/high-energy constraints were not silently assigned to nucleon-only amplitudes.',
        '- No toys or policy-specific look-elsewhere calibration; no global significance or discovery claim; no confidence regions or global-optimizer certificate.', '',
        'Failed DE points (including repeated attempts at a previously failing card):', '']
    failures=Counter(x.get('reason',x['status']) for r in rows for x in r['failures'])
    for reason,count in failures.most_common():lines.append(f'- {count}: {reason}')
    lines += ['', 'Failures were not converted to physical exclusion or a fake likelihood. In particular, scalar light-pole round 8 produced no scorable candidate. '
        'The scalar exception does not identify which of quadrature/reconstruction/inverse-channel checks failed; vector failures include explicit reconstruction residuals. '
        'These evaluator limits should be investigated separately without modifying this frozen run.', '',
        '## Complete 60-round record', '',
        '| Spin | Round | Structures | q | Reward | m (GeV) | delta (keV) | Scored/DE |',
        '|---|---:|---|---:|---:|---:|---:|---:|']
    for r in rows:
        b=r['best'];nums=f'{b["q"]:.6f} | {b["reward"]:.6f} | {b["card"]["mass_GeV"]:.4f} | {b["card"]["delta_keV"]:.5f}' if b else 'unscored | null | — | —'
        lines.append(f'| {titles[r["spin"]]} | {r["round"]} | {label(r)} | {nums} | {r["scored"]}/{r["evaluations"]} |')
    lines += ['', 'The JSON record preserves complete native amplitude cards, coefficient expressions, DE bounds, rationales and failure records. '
        'The last row of a spin is not automatically its winner.', '', '## Verification and reproducibility', '',
        '- Pre-scan validation: 1033 tests passed; physics source unchanged throughout the campaign.',
        '- Audit checks all 60 proposals against their exact previous-memory hash, config and native schema; checks best parameter reconstruction, common input/source contracts, profile convergence and fitted partial-wave bounds for all scored physics records.',
        '- 60 assistant-file provider calls; 0 mock calls; 0 external API calls; 0 toys. Journal work completed without unknown interrupted reservations. '
        'Individual physics/profile failures remain visible above.',
        '- Completed-graph resume was checked separately for all three spins: identical counters and memory, with no additional provider, DE or physics work; see `delivery/resume_check.json`.',
        f'- Source hash: `{audit["source_hash"]}`.',
        f'- Dataset hash: `{audit["experiment"]["dataset_hash"]}`.',
        f'- Background hash: `{audit["experiment"]["background_hash"]}`.', '',
        f'- [Audit and exact counters]({delivery / "audit.json"})',
        f'- [All 60 rounds and rationales]({delivery / "all_rounds.json"})',
        f'- [Best amplitudes and full physics audit]({delivery / "best_candidates.json"})',
        f'- [Declared protocol]({ROOT / "docs/ASSISTANT_60_ROUND_GOALS_20261018.md"})', '',
        f'![Search progress]({delivery / "search_progress.png"})', '',
        'A completed graph can be reopened without spending more calls, for example:', '',
        '```sh', "cd '/Users/sunwenrong/Desktop/AI WIMP/dm_discovery'",
        '.venv/bin/python -m dm_discovery unified-agent --config configs/assistant60_s0_20261018.json --output benchmarks/assistant60_20261018/s0 --resume', '```', '']
    report=ROOT/'docs/ASSISTANT_60_ROUND_REPORT_20261018.md'
    assert not report.exists()
    report.write_text('\n'.join(lines))
    (delivery/'best_candidates.json').write_text(json.dumps(bests,indent=2,allow_nan=False)+'\n')
    (delivery/'common_point_controls.json').write_text(json.dumps(controls,indent=2,allow_nan=False)+'\n')
    fig,axes=plt.subplots(1,2,figsize=(11,4.2),layout='constrained')
    for s,color,marker in zip(SPINS,['#007f70','#6050bd','#c56a12'],['o','s','^']):
        rr=[r for r in rows if r['spin']==s]
        for ax,key in zip(axes,['q','reward']):
            values=np.array([r['best'][key] if r['best'] else np.nan for r in rr])
            best=np.maximum.accumulate(np.nan_to_num(values,nan=-np.inf))
            ax.plot(range(1,21),best,color=color,marker=marker,ms=4,label='spin '+titles[s],lw=1.7)
            ax.scatter(range(1,21),values,color=color,s=12,alpha=.3)
            ax.set(xlabel='Assistant proposal round',ylabel='Best q so far' if key=='q' else 'Best recorded reward so far',xticks=[1,5,10,15,20])
            ax.grid(alpha=.2);ax.set_ylim(0,9.2);ax.legend(loc='lower right',frameon=False)
    fig.suptitle('Frozen LZ approximate recast: 20 rounds per spin\nDots: round best; lines: cumulative best. No global significance calibration.',fontsize=11)
    fig.savefig(delivery/'search_progress.png',dpi=170);plt.close(fig)
    print(report)


if __name__=='__main__':main()
