"""Transcribe the executed campaign; no fitting or physics evaluation.

Run with --project /path/to/dm_discovery once to snapshot immutable records.
Thereafter the bundled snapshots suffice: python make_amplitude_catalogue.py.
"""
from pathlib import Path
from collections import Counter
import argparse
import hashlib
import json
import math
import shutil

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE / 'evidence'
RAW = EVIDENCE / 'catalogue_records'
FAMILIES = [
    ('R1a', 1, 'density_pseudoscalar_mix'),
    ('R1b', 1, 'velocity_longitudinal_mix'),
    ('R1c', 1, 'mixed_spin_velocity'),
    ('R1d', 1, 'tensor_pseudoscalar_mix'),
    ('R2a', 2, 'mixed_spin_refinement'),
    ('R2b', 2, 'tensor_derivative_interference'),
    ('R2c', 2, 'current_interference'),
    ('R2d', 2, 'low_split_momentum_mixture'),
    ('R3a', 3, 'A14_A2_sparse_start'),
    ('R3b', 3, 'A14_A2_mixed_start'),
    ('R3c', 3, 'A14_A8_interference'),
]


def read(path):
    return json.loads(path.read_text())


def write(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')


def snapshot(project):
    assert not RAW.exists(), 'Do not overwrite historical snapshots.'
    sources = {}
    def copy(source, dest):
        target = RAW / dest
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(project / source, target)
        sources[dest] = dict(source=source, sha256=hashlib.sha256(target.read_bytes()).hexdigest())
    for ident, roundno, name in FAMILIES:
        root = f'benchmarks/f_combination_de_20261013/round_{roundno:02d}/{name}'
        for file in ['summary.json', 'definition.json', 'trials.jsonl']:
            copy(f'{root}/{file}', f'{ident}/{file}')
    for ident, name in [('C1', 'A14'), ('C2', 'AA')]:
        root = f'benchmarks/f_de_control_{name}_20261013'
        for file in ['summary.json', 'protocol.json', 'trials.jsonl']:
            copy(f'{root}/{file}', f'{ident}/{file}')
    for name in ['baselines', 'pruning', 'metadata_verified']:
        copy(f'benchmarks/f_de_{name}_20261013/summary.json', f'{name}.json')
    for row in read(RAW/'baselines.json')['rows']:
        name = row['name']
        copy(f'benchmarks/f_de_baselines_20261013/{name}/candidate.json', f'baseline_{name}.json')
    write(RAW/'manifest.json', sources)


def poly(expr):
    """Finite polynomial AST decoder, with no generated-code execution."""
    op = expr['op']
    if op == 'constant':
        return {0: float(expr['value'])}
    if op == 'x':
        return {1: 1.0}
    if op == 'add':
        out = {}
        for arg in expr['args']:
            for k, v in poly(arg).items():
                out[k] = out.get(k, 0.0) + v
        return out
    if op == 'multiply':
        out = {0: 1.0}
        for arg in expr['args']:
            out = multiply(out, poly(arg))
        return out
    if op == 'power':
        assert isinstance(expr['power'], int) and 0 <= expr['power'] <= 8
        out = {0: 1.0}
        for _ in range(expr['power']):
            out = multiply(out, poly(expr['args'][0]))
        return out
    raise AssertionError(f'Not a polynomial in x: {op}')


def multiply(a, b):
    out = {}
    for k, v in a.items():
        for j, w in b.items():
            out[k+j] = out.get(k+j, 0.0) + v*w
    return out


def close_poly(a, b):
    for k in a.keys() | b.keys():
        assert math.isclose(a.get(k, 0.0), b.get(k, 0.0), rel_tol=2e-12, abs_tol=1e-13), (a,b)


def symbol(block):
    if block['direction'] is not None:
        return r'\A_{' + str(block['direction'] + 1) + '}'
    c = block['contact']
    key = (c['left'], c['right'], tuple(c['momenta']))
    names = {('T','T',()):'TT', ('T','V',('q',)):'TVq',
             ('T','A',('q',)):'TAq', ('A','A',()):'AA', ('A','V',()):'AV'}
    assert not c['epsilon'] and c['s_power'] == c['t_power'] == 0 and c['h'] == 1
    assert c['pairs'] == ([[0,2],[1,3]] if c['left']=='T' else [[0,1]])
    return r'\mathcal C_{\rm ' + names[key] + '}'


def term(j, power, structure, slope=False):
    x = '' if power == 0 else ('x' if power == 1 else f'x^{power}')
    return f'g_{j}' + x + ('(1+bx)' if slope else '') + structure


def verify_result(result, dataset):
    assert result['status'] == 'scored'
    assert result['dataset_hash'] == dataset
    assert result['inference_tier'] == 'approximate_recast'
    assert result['local_pvalue'] is result['global_pvalue'] is None
    assert not result['official_reproduction']
    q, r = result['likelihood_improvement'], result['reward']
    assert abs(q-2*(result['null_nll']-result['best_nll'])) < 1e-9
    assert abs(r-q+.15*result['complexity']['score']) < 1e-9


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--project', type=Path)
    args = parser.parse_args()
    if args.project:
        snapshot(args.project)
    provenance = read(RAW/'manifest.json')
    for name, item in provenance.items():
        assert hashlib.sha256((RAW/name).read_bytes()).hexdigest() == item['sha256']
    dataset = read(EVIDENCE/'manifest.json')['dataset_hash']
    rows, full, trials, signatures = [], [], [], set()

    def source(name):
        return provenance[name]['source']

    def ledger(ident, summary):
        raw = [json.loads(line) for line in (RAW/ident/'trials.jsonl').read_text().splitlines()]
        assert len(raw) == summary['DE_calls']
        for row in raw:
            trials.append(dict(stage=ident, source=source(f'{ident}/trials.jsonl'), **row))
        counts = Counter(row['status'] for row in raw)
        return len(raw), len(raw)-counts['screened_not_unitarity_certified'], dict(counts)

    def point(ident, finalist, where):
        verify_result(finalist['result'], dataset)
        full.append(dict(stage=ident, source=where, candidate=finalist['candidate'], result=finalist['result']))

    def row(ident, best, expression, coeffs, powers, slope, de, failed, statuses, where, kind):
        c, r = best['candidate'], best['result']
        blocks = c['blocks']
        assert not c['exchanges']
        ratio = None
        for block in blocks:
            pp, pn = poly(block['proton']), poly(block['neutron'])
            for k,v in pp.items():
                if v:
                    this = pn.get(k,0.0)/v
                    if ratio is None: ratio = this
                    assert math.isclose(ratio,this,rel_tol=2e-12,abs_tol=1e-13)
            close_poly(pn, {k:v*(ratio or 0.0) for k,v in pp.items()})
        for j,block in enumerate(blocks):
            expected={powers[j]:coeffs[j]}
            if j==0 and slope:
                expected[powers[j]+1]=coeffs[j]*slope
            close_poly(poly(block['proton']),expected)
        fitted=[v*c['coefficient_GeV_minus2']*r['amplitude_scale'] for v in coeffs]
        rows.append(dict(id=ident, kind=kind, expression_tex=expression,
            mass_GeV=c['mass_GeV'],delta_keV=c['delta_keV'],r_np=ratio,
            g_proton_GeV_minus2=fitted,slope=slope,powers=powers,
            block_symbols=[symbol(b) for b in blocks],
            DE_calls=de,initial_unscored_calls=failed,trial_status_counts=statuses,
            full_calls=2 if kind in ('family','control') else 1,
            q=r['likelihood_improvement'],reward=r['reward'],source=where,
            best_candidate=c,best_result=r))

    for ident, roundno, name in FAMILIES:
        s = read(RAW/ident/'summary.json')
        definition = read(RAW/ident/'definition.json')
        assert s['definition'] == definition
        best = max(s['finalists'], key=lambda a:a['result']['reward'])
        assert best == s['best']
        for final in s['finalists']:
            point(ident,final,source(f'{ident}/summary.json'))
        atoms = definition['atoms']
        c, pars = best['candidate'], best['parameters']
        assert c['reference_GeV'] == .25 and c['coefficient_GeV_minus2'] == 1e-8
        assert len(atoms) == len(c['blocks'])
        powers = [a['power'] for a in atoms]
        for a,b in zip(atoms,c['blocks']): assert symbol(a['block']) == symbol(b)
        signature = tuple((symbol(a['block']),a['power']) for a in atoms)
        signatures.add(signature)
        coeffs=[a['scale']*(1 if j==0 else pars[f'relative_{j}']) for j,a in enumerate(atoms)]
        formula='+'.join(term(j,a['power'],symbol(a['block']),j==0) for j,a in enumerate(atoms))
        de,failed,statuses = ledger(ident,s)
        row(ident,best,formula,coeffs,powers,pars['slope'],de,failed,statuses,source(f'{ident}/summary.json'),'family')

    for ident in ['C1','C2']:
        s = read(RAW/ident/'summary.json')
        best = max(s['finalists'],key=lambda a:a['result']['reward'])
        for final in s['finalists']: point(ident,final,source(f'{ident}/summary.json'))
        c = best['candidate']
        assert len(c['blocks'])==1
        coeffs = [poly(c['blocks'][0]['proton'])[0]]
        de,failed,statuses = ledger(ident,s)
        row(ident,best,term(0,0,symbol(c['blocks'][0])),coeffs,[0],0,de,failed,statuses,source(f'{ident}/summary.json'),'control')

    for j, record in enumerate(read(RAW/'baselines.json')['rows']):
        ident = f'B{j+1}'
        best = dict(candidate=read(RAW/f"baseline_{record['name']}.json"),result=record['new_result'])
        point(ident,best,source('baselines.json'))
        c = best['candidate']; assert len(c['blocks'])==1
        p = {k:v for k,v in poly(c['blocks'][0]['proton']).items() if v}
        assert len(p)==1
        power,coeff = next(iter(p.items()))
        assert power==0 or c['reference_GeV']==.25
        row(ident,best,term(0,power,symbol(c['blocks'][0])),[coeff],[power],0,0,0,{},source('baselines.json'),'reference')

    for j, record in enumerate(read(RAW/'pruning.json')['rows']):
        ident = f'P{j+1}'; point(ident,record,source('pruning.json'))
        coeffs,powers=[],[]
        for b in record['candidate']['blocks']:
            p={k:v for k,v in poly(b['proton']).items() if v}; assert len(p)==1
            power,coeff=next(iter(p.items())); powers.append(power); coeffs.append(coeff)
        formula='+'.join(term(i,k,symbol(b)) for i,(k,b) in enumerate(zip(powers,record['candidate']['blocks'])))
        row(ident,record,formula,coeffs,powers,0,0,0,{},source('pruning.json'),'deletion')

    replays=read(RAW/'metadata_verified.json')['rows']
    for i,record in enumerate(replays): point(f'V{i+1}',record,source('metadata_verified.json'))
    counts=Counter(t['status'] for t in trials)
    assert len(rows)==18 and len(signatures)==9 and len(full)==35 and len(trials)==684
    assert counts['screened_not_unitarity_certified']==574
    assert sum(r['full_calls'] for r in rows)+len(replays)==35
    output=dict(scope='All structural families, controls, references, and deletion checks in the paper\'s 2026-10-13 campaign; not every historical project benchmark.',
        dataset_hash=dataset,inference_tier='approximate_recast',local_pvalue=None,global_pvalue=None,
        catalogue_rows=len(rows),main_unique_support_power_families=len(signatures),
        DE_calls=len(trials),full_evaluations=len(full),metadata_replays=len(replays),
        initial_trial_statuses=dict(counts),rows=rows)
    write(EVIDENCE/'amplitude_catalogue.json',output)
    write(EVIDENCE/'full_evaluation_ledger.json',full)
    write(EVIDENCE/'DE_trial_ledger.json',trials)
    make_tables(rows)
    write(EVIDENCE/'catalogue_checks.json',dict(status='passed',raw_file_hashes=len(provenance),
        catalogue_rows=len(rows),unique_main_families=len(signatures),
        full_points_checked=len(full),trial_records_checked=len(trials),
        coefficient_checks='polynomial-coefficient identity in the saved AST, including correlated n/p coefficients',
        new_physics_evaluation=False,new_search=False))
    print(json.dumps({k:v for k,v in output.items() if k!='rows'},indent=2))


def make_tables(rows):
    table=[r'''% Generated by make_amplitude_catalogue.py from archived records.
\begin{table*}[t]
\caption{Catalogue of amplitudes actually evaluated in the reported campaign.
Each row states the proposed family and the highest verified reward retained
within that stage, not a certified optimum. $x=-t/(0.25\,\GeV)^2$;
$g_j=g_j^N$ with $g_j^n=r_{np}g_j^p$, and the covariants are defined in
Eq.~\eqref{eq:cataloguecovariants}. DE/full counts distinguish objective
calls from full candidate checks. $U$ counts initial DE calls without a
provisional score, not physical exclusions. Appendix~\ref{app:catalogue}
gives the associated parameters and exact record provenance. All results
are conditional \texttt{approximate\_recast} results using the same frozen LZ inputs.}
\label{tab:results}
\small
\setlength{\tabcolsep}{5pt}
\renewcommand{\arraystretch}{1.12}
\begin{ruledtabular}
\begin{tabular}{lL{.54\textwidth}rrrr}
ID & Proposed amplitude $\M_N$ & DE/full & $U$ & $q_d$ & $\mathcal R_d$\\''']
    groups={'R1a':'Round 1: competing three-block mixtures',
        'R2a':'Round 2: refinement and competing structures/powers',
        'R3a':'Round 3: two-block families and exact-zero proposals',
        'C1':'Matched-budget single-structure DE controls',
        'B1':'Reference checks: fixed mass, splitting, and n/p ratio',
        'P1':'Deletion checks: inherited mass, splitting, and relative coefficients'}
    for row in rows:
        ident=row['id']
        if ident in groups:
            table.append(r'\multicolumn{6}{l}{\emph{'+groups[ident]+r'}}\\')
        table.append(f"{ident} & ${row['expression_tex']}$ & {row['DE_calls']}/{row['full_calls']} & {row['initial_unscored_calls']} & {row['q']:.3f} & {row['reward']:.3f}"+r'\\')
    table.append(r'''\end{tabular}
\end{ruledtabular}
\vspace{2pt}
\parbox{.97\textwidth}{\footnotesize
R2a repeats the R1c family with revised bounds. R3a and R3b have the same
family but different initial proposals; the retained R3a endpoint has
$g_1=b=0$, while R3b has $b=0$. Thus eleven main stages represent nine
support/power families. P1 and P2 are deletion checks, not additional DE
searches. Signal normalization and nuisances are reprofiled in the reference
and deletion checks. Four metadata-correction replays are omitted as new
rows: the table accounts for 31 full checks, or 35 including these replays.}
\end{table*}
''')
    (HERE/'amplitude_catalogue.tex').write_text('\n'.join(table))

    table=[r'''% Generated by make_amplitude_catalogue.py from archived records.
\begin{table*}[t]
\caption{Parameters of the retained endpoint in every row of
Table~\ref{tab:results}. $g_j^p$ is the fitted coefficient, including the
common profiled amplitude normalization and the fixed numerical balancing
scale; $g_j^n=r_{np}g_j^p$. These are coordinates of finite-budget conditional
fits, not measurements with error bars. A dash denotes an absent block or
an absent slope coordinate; an exact zero denotes a retained zero value.
Rounding here is for presentation; full-precision values and candidate ASTs
are provided in the companion records.}
\label{tab:catalogueparameters}
\small
\setlength{\tabcolsep}{5pt}
\renewcommand{\arraystretch}{1.13}
\begin{ruledtabular}
\begin{tabular}{lrrrrrrr}
ID & $m_a\,[\GeV]$ & $\delta\,[\keV]$ & $r_{np}$ & $b$ &
$g_0^p\,[\GeV^{-2}]$ & $g_1^p\,[\GeV^{-2}]$ & $g_2^p\,[\GeV^{-2}]$\\''']
    def sci(v):
        if v==0: return '$0$'
        s,e=f'{v:.3e}'.split('e')
        return f'${s}'+r'\!\times\!10^{'+str(int(e))+'}$'
    for row in rows:
        coeff=[sci(v) for v in row['g_proton_GeV_minus2']]
        coeff+=['---']*(3-len(coeff))
        slope=f"{row['slope']:.4f}" if row['kind']=='family' else '---'
        table.append(f"{row['id']} & {row['mass_GeV']:.2f} & {row['delta_keV']:.3f} & {row['r_np']:.5f} & {slope} & "+' & '.join(coeff)+r'\\')
    table.append(r'''\end{tabular}
\end{ruledtabular}
\end{table*}
''')
    (HERE/'amplitude_parameters.tex').write_text('\n'.join(table))


if __name__=='__main__':
    main()
