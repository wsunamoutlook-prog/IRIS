"""Independent SI cross-section integral versus production rate, fixed tolerance.
Analytic/engineering benchmark, not an official experimental benchmark.
"""
import csv
from pathlib import Path
import numpy as np
from scipy.integrate import quad
from dm_discovery.physics import (C_KMS,C_CMS,DAY_SECONDS,GEV2_CM2,GEV_KG,AMU_GEV,
    MN_GEV,XE_A,XE_ATOMIC_U,XE_ATOM_FRACTIONS,XE_NUCLEAR_GEV,reduced_mass,
    speed_pdf,vmin,recoil_rate)
from dm_discovery.schemas import ModelSpec,Term

model=ModelSpec(terms=(Term(operator='O1',proton=1e-9,neutron=1e-9),))
sigma_p=reduced_mass(model.mass_GeV,MN_GEV)**2/np.pi*1e-18*GEV2_CM2
rows=[]
for e in [1.,5.,20.,35.]:
    total=0.
    for i,A in enumerate(XE_A):
        ma=XE_NUCLEAR_GEV[i];mu=reduced_mass(model.mass_GeV,ma)
        sig=sigma_p*(mu/reduced_mass(model.mass_GeV,MN_GEV))**2*A*A
        lo=float(vmin(e,model.mass_GeV,ma));hi=(model.halo.vesc_kms+model.halo.vlab_kms)/C_KMS
        integ=quad(lambda v:float(speed_pdf(v))*v*ma*sig/(2*mu*mu*v*v)*1e-6,lo,hi,epsabs=1e-60,epsrel=1e-8)[0]
        total+=XE_ATOM_FRACTIONS[i]/(np.dot(XE_ATOM_FRACTIONS,XE_ATOMIC_U)*AMU_GEV*GEV_KG)*integ
    total*=model.halo.rho_GeV_cm3/model.mass_GeV*C_CMS*DAY_SECONDS
    calculated=float(recoil_rate([e],model,form_factor=False)[0])
    relative=abs(calculated/total-1)
    rows.append(dict(energy_keV=e,reference_rate_kg_day_keV=total,calculated_rate_kg_day_keV=calculated,
                     relative_difference=relative,predeclared_tolerance=3e-7,status='pass' if relative<3e-7 else 'fail'))
path=Path(__file__).with_name('analytic_comparison.csv')
with path.open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
print(rows)
raise SystemExit(0 if all(r['status']=='pass' for r in rows) else 1)
