"""Signed response-channel diagnosis at fixed D kinematics; no new fit."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import json
from pathlib import Path
import numpy as np
from dm_discovery.f_grammar import FCandidate
from dm_discovery.search_nuclear import compiler, Bank, BANK_PATH, rate
from dm_discovery.external_o1 import nuclei
from dm_discovery.irreducible_response import response_tensors
from dm_discovery.physics import vmin,eta,KEV_GEV,C_CMS,DAY_SECONDS,GEV2_CM2
from dm_discovery.f_nuclear import velocity_moment

root=Path(__file__).resolve().parents[1];out=root/'benchmarks/D_resume_audit_20261024'
saved=json.loads((out/'frozen_winners.json').read_text())
d=FCandidate.model_validate(saved['D']['best']['card']);c=FCandidate.model_validate(saved['C']['best']['card'])
c=c.model_copy(update=dict(mass_GeV=d.mass_GeV,delta_keV=d.delta_keV))
bank=Bank(root/BANK_PATH);iso=next(i for i in nuclei('Xe') if i['A']==136);ma=iso['nuclear_mass_GeV']
e=np.array([246.,248.,250.,252.,254.]);q=np.sqrt(2*ma*e*KEV_GEV)
labels=['M','Sigma_long','Sigma_trans','Phi_long','Phi_trans','Delta','M_Phi_interference','Delta_Sigma_interference']
rows={}
for name,card in [('D',d),('C_at_D',c)]:
    fn,spin=compiler(card);currents=fn(-q*q);r0,r1=response_tensors(currents,q,spin);W=bank.tables(136,e)
    vm=vmin(e,card.mass_GeV,ma,card.delta_keV)
    terms=4*np.pi*(np.sum(r0*W,axis=(2,3))*eta(vm,card.halo)[:,None]+
                  np.sum(r1*W,axis=(2,3))*velocity_moment(vm,card.halo)[:,None])
    summed=terms.sum(axis=1)
    scale=iso['nuclei_per_kg']*card.halo.rho_GeV_cm3/card.mass_GeV*C_CMS*DAY_SECONDS*GEV2_CM2*KEV_GEV*ma/(2*np.pi)
    reference=rate(card,e,bank);err=float(np.max(np.abs(scale*summed-reference)/reference))
    assert err<1e-12
    rows[name]=dict(energy_keV=e.tolist(),fraction={key:terms[:,i].tolist() for i,key in enumerate(labels)},
        normalized_fraction={key:(terms[:,i]/summed).tolist() for i,key in enumerate(labels)},reconstruction_relative_error=err,
        M_current_real={str(k):v.real.tolist() for k,v in currents.items() if k[0]=='M'},
        M_current_imag={str(k):v.imag.tolist() for k,v in currents.items() if k[0]=='M'})
with (out/'response_decomposition.json').open('x') as f:json.dump(dict(rows=rows,
    note='Signed nuclear-response decomposition; mixed terms may be negative. Same engine, not independent nuclear validation.'),f,indent=2)
print(json.dumps({n:r['normalized_fraction'] for n,r in rows.items()}))
