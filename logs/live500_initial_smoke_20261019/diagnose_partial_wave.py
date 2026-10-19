"""One-point offline diagnostic; does not alter the campaign or certify a card."""
import json
from pathlib import Path

import numpy as np

from dm_discovery.physics import MN_GEV
from dm_discovery.unified_schema import FAMILIES
from dm_discovery.unitarity_gate import _project, _reconstruction, coupled_matrix

here = Path(__file__).resolve().parent
summary = json.loads((here / 'run/summary.json').read_text())
row = summary['memory'][2]
failure = row['failures'][0]
card = FAMILIES[row['family']].model_validate(failure['card'])
m = card.mass_GeV
mb = m + card.delta_keV * 1e-6
energy = failure['failure']['kinetic_GeV']
w = max(m, mb) + MN_GEV + energy
matrix = lambda p: card.matrix(p, 'proton')
rows = []
for jmax, order in [(16, 128), (20, 128), (20, 256)]:
    forward, beta, info = _project(matrix, 'fermion', m, mb, w, jmax, order)
    reverse, rb, ri = _project(matrix, 'fermion', mb, m, w, jmax, order)
    recon = _reconstruction(forward, beta, info, matrix, 'fermion')
    rrecon = _reconstruction(reverse, rb, ri, matrix, 'fermion')
    herm = np.max(abs(reverse - forward.conj().transpose(0, 2, 1))) / np.max(abs(forward))
    bound = max(float(np.max(abs(np.linalg.eigvalsh((a + a.conj().T) / 2))))
                for a in [coupled_matrix(f, r) for f, r in zip(forward, reverse)])
    result = dict(Jmax=jmax, quadrature_order=order,
                  forward_reconstruction=recon, reverse_reconstruction=rrecon,
                  hermiticity=float(herm), reference_normalization_bound=bound)
    rows.append(result)
    print(json.dumps(result), flush=True)
report = dict(scope='Single saved failure point; unchanged campaign; no fitted-normalization or all-energy certificate',
              source_hash=summary['contract']['source_hash'],
              candidate_id=row['candidate_id'], nucleon='proton', kinetic_GeV=energy,
              declared_reconstruction_tolerance=2e-7, probes=rows)
(here / 'partial_wave_diagnostic.json').write_text(json.dumps(report, indent=2) + '\n')
