"""Fixed-card kinematics and independent scalar SHM integral check, no search."""
import json
from pathlib import Path
import numpy as np
from scipy.integrate import quad
from dm_discovery.f_grammar import FCandidate
from dm_discovery.external_o1 import nuclei
from dm_discovery.physics import C_KMS, vmin, eta, halo_norm

ROOT=Path(__file__).resolve().parent/'D_resume_audit_20261024'
data=json.loads((ROOT/'frozen_winners.json').read_text())
TOLERANCE=1e-9
rows={}
for label,r in data.items():
    c=FCandidate.model_validate(r['best']['card']); h=c.halo
    vmax=(h.vesc_kms+h.vlab_kms)/C_KMS; vals=[]
    for iso in nuclei('Xe'):
        ma=iso['nuclear_mass_GeV']; mu=ma*c.mass_GeV/(ma+c.mass_GeV)
        dm=.5*mu*vmax**2*1e6; es=c.delta_keV*mu/ma; interval=None
        if c.delta_keV<=dm:
            f=np.sqrt(1-c.delta_keV/dm); z=mu*mu*vmax*vmax/(2*ma)*1e6
            interval=[float(z*(1-f)**2),float(z*(1+f)**2)]
        vals.append(dict(A=iso['A'],delta_max_keV=dm,E_star_keV=es,
            vmin_star_kms=np.sqrt(2*c.delta_keV*1e-6/mu)*C_KMS,
            allowed_recoil_keV=interval))
    rows[label]=vals
c=FCandidate.model_validate(data['D']['best']['card']); h=c.halo
ma=next(i['nuclear_mass_GeV'] for i in nuclei('Xe') if i['A']==136)
y=h.vlab_kms/h.v0_kms; z=h.vesc_kms/h.v0_kms; a=h.v0_kms/C_KMS
errors=[]
for e in np.linspace(rows['D'][-1]['allowed_recoil_keV'][0]+.2,
                     rows['D'][-1]['allowed_recoil_keV'][1]-.2,21):
    xm=float(vmin(e,c.mass_GeV,ma,c.delta_keV))*C_KMS/h.v0_kms
    # Adaptive scalar integration, separate from the production 16-node rule.
    ref=quad(lambda t: np.exp(-t*t)*(-np.expm1(-(z-t)*(z+t))),
             xm-y,z,epsabs=1e-25,epsrel=1e-11)[0]/(y*np.sqrt(np.pi)*a*halo_norm(h))
    calc=float(eta(np.array([vmin(e,c.mass_GeV,ma,c.delta_keV)]),h)[0])
    errors.append(dict(E_keV=float(e),eta=calc,reference=ref,relative_error=abs(calc-ref)/ref))
result=dict(thresholds=rows,halo_reference='Adaptive scalar integral of truncated boosted Maxwellian; same halo assumption, not astrophysical validation',
    declared_tolerance=TOLERANCE,errors=errors,passed=bool(max(r['relative_error'] for r in errors)<TOLERANCE))
encoded=json.dumps(result,indent=2)
with (ROOT/'threshold_and_halo_check.json').open('x') as f:f.write(encoded)
print(json.dumps(dict(passed=result['passed'],max_relative_error=max(r['relative_error'] for r in errors))))
