"""Render four complete fitted amplitudes from the archived catalogue.

This is document generation and expression transcription, not a physics fit.
"""
from pathlib import Path
import json
import math
from make_amplitude_catalogue import poly, close_poly

HERE = Path(__file__).resolve().parent
IDS = ['C1', 'R3b', 'R3c', 'R1c']
BILINEARS = {
    2: r'(\bar u_bu_a)(\bar u_N^{\prime}i\gamma_5u_N)',
    8: r'(\bar u_bi\gamma_5u_a)'
       r'\left(\bar u_N^{\prime}\frac{\gdot{k}\gamma_5}{m_a+m_b}u_N\right)',
    14: r'\left(\bar u_b\frac{\gdot{\ell}\gamma_5}{2m_N}u_a\right)'
        r'(\bar u_N^{\prime}i\gamma_5u_N)',
}


def number(v, signed=False):
    sign = '-' if v < 0 else ('+' if signed else '')
    v = abs(v)
    if v == 0:
        return '0'
    if 0.01 <= v < 1:
        return sign + f'{v:.6g}'
    mantissa, exponent = f'{v:.5e}'.split('e')
    return sign + mantissa + r'\!\times\!10^{' + str(int(exponent)) + '}'


def dressing(power, slope):
    out = '' if power == 0 else ('x' if power == 1 else f'x^{power}')
    if slope:
        out += f'(1{slope:+.6f}x)'
    return out


def main():
    data = json.loads((HERE/'evidence/amplitude_catalogue.json').read_text())
    byid = {r['id']:r for r in data['rows']}
    lines = [r'''% Generated from archived full-precision candidate expressions.
\begin{table*}[t]
\caption{Complete fitted coefficient functions and spin-resolved amplitudes
for four representative direct-chart endpoints. Each pair lists proton then
neutron coefficients. Within each row all unlisted $F_a^{p,n}$ are exactly
zero. $x=-t/(0.25\,\GeV)^2$, $\zeta_p=1$, and the row specifies $\zeta_n$.
The numerical prefactors include the profiled normalization; no additional
$\alpha$ or $c_{\rm ref}$ is to be supplied. Momenta and spinor conventions
are specified in Appendix~\ref{app:explicit}. Coefficients are rounded to six
significant figures (slopes and n/p ratios to six decimal places).}
\label{tab:explicitamplitudes}
\small
\setlength{\tabcolsep}{4pt}
\begin{ruledtabular}
\begin{tabular}{L{.12\textwidth}L{.82\textwidth}}
Endpoint & Nonzero $F_a^{p,n}(s,t)$ and the complete $\M_N$\\
''']
    exported = []
    for ident in IDS:
        row = byid[ident]
        c = row['best_candidate']; result = row['best_result']
        assert c['reference_GeV'] == .25 and not c['exchanges']
        blocks = c['blocks']; coeffs = row['g_proton_GeV_minus2']
        assert all(b['direction'] is not None and b['contact'] is None for b in blocks)
        scale = c['coefficient_GeV_minus2'] * result['amplitude_scale']
        functions, amplitudes, full = [], [], []
        for j,(b,g,k) in enumerate(zip(blocks,coeffs,row['powers'])):
            a = b['direction']+1
            assert a in BILINEARS
            slope = row['slope'] if j == 0 else 0.0
            expected = {k:g}
            if slope: expected[k+1] = g*slope
            for nucleon,ratio in [('proton',1.),('neutron',row['r_np'])]:
                actual = {n:v*scale for n,v in poly(b[nucleon]).items()}
                close_poly(actual,{n:v*ratio for n,v in expected.items()})
            d = dressing(k,slope)
            functions.append(r'(F_{'+str(a)+r'}^p,F_{'+str(a)+r'}^n)'
                +r'={}&\bigl('+number(g)+','+number(g*row['r_np'])+r'\bigr)'
                +d+r'\,\GeV^{-2}')
            term = number(g,signed=j>0) + d + r'\,' + BILINEARS[a]
            amplitudes.append(term)
            full.append(dict(direction_one_based=a,proton_coefficients=expected,
                             neutron_coefficients={n:v*row['r_np'] for n,v in expected.items()}))
        # Check the numerical rounding of every nonzero printed coefficient.
        for g in coeffs:
            assert math.isclose(float(f'{g:.6g}'),g,rel_tol=5e-6)
            assert math.isclose(float(f'{g*row["r_np"]:.6g}'),g*row['r_np'],rel_tol=5e-6)
        title = (ident + r'\par\smallskip'
                 +rf'$q_d={row["q"]:.3f}$'+r'\par'
                 +rf'$\mathcal R_d={row["reward"]:.3f}$')
        lines.append(title + r' & \begin{minipage}[t]{\linewidth}')
        lines.append(rf'$m_a={row["mass_GeV"]:.3f}\,\GeV$, '
                     +rf'$\delta={row["delta_keV"]:.3f}\,\keV$, '
                     +rf'$\zeta_n={row["r_np"]:.6f}$.\par\smallskip')
        lines.append(r'$\displaystyle\begin{aligned}[t]'+r'\\[-1pt]'.join(functions)+r'\end{aligned}$\par\medskip')
        lines.append(r'$\displaystyle\begin{aligned}[t]\M_N={}&\zeta_N\,\GeV^{-2}\Bigl\{'+amplitudes[0])
        for term in amplitudes[1:]: lines.append(r'\\[-1pt]&'+term)
        lines.append(r'\Bigr\}.\end{aligned}$\par\smallskip\end{minipage}\\[6pt]')
        if ident != IDS[-1]: lines.append(r'\hline')
        exported.append(dict(id=ident,functions=full,all_other_directions_zero=True,
            mass_GeV=row['mass_GeV'],delta_keV=row['delta_keV'],r_np=row['r_np'],
            q=row['q'],reward=row['reward'],source=row['source'],
            evaluator_version=result['evaluator_version'],source_hash=result['source_hash']))
    lines.append(r'''\end{tabular}
\end{ruledtabular}
\parbox{.97\textwidth}{\footnotesize
These are selected explicit examples, not the four highest distinct rewards
or a replacement search menu. The AA control and tensor-current candidates
remain in the full catalogue; their regular-block coefficients should
not be mistaken for isolated generic $F_a$. All entries use the same
conditional \texttt{approximate\_recast} likelihood; no significance is assigned.}
\end{table*}
''')
    (HERE/'explicit_amplitudes.tex').write_text('\n'.join(lines))
    evidence = dict(status='passed',dataset_hash=data['dataset_hash'],
                    inference_tier=data['inference_tier'],global_pvalue=None,
                    function_pairs=8,complete_amplitudes=4,
                    validation='Exact polynomial coefficient reconstruction from archived ASTs before display rounding; unlisted directions absent.',
                    new_search=False,new_physics_evaluation=False,examples=exported)
    assert sum(len(x['functions']) for x in exported)==8
    (HERE/'evidence/explicit_amplitudes.json').write_text(json.dumps(evidence,indent=2)+'\n')
    print(json.dumps({k:v for k,v in evidence.items() if k!='examples'},indent=2))


if __name__=='__main__': main()
