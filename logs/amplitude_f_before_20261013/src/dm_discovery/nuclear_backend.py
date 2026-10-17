"""Numerical archived W backend, limited to explicit pure Xe-129/Xe-131 fixtures.
No interpolation, missing-isotope filling, high-q extrapolation, or LZ promotion.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import uuid
import numpy as np
from .backend_audit import verify_vendor, sha256
from .schemas import digest
from .storage import write_json
from contextlib import contextmanager
import fcntl
import time
from .physics import (PhysicsError, validate_physics, MN_GEV, XE_A, XE_ATOMIC_U,
    XE_NUCLEAR_GEV, AMU_GEV, GEV_KG, KEV_GEV, GEV2_CM2, C_CMS, DAY_SECONDS, eta, vmin)

BACKEND_VERSION='archive-W-three-responses-elastic-reliability-v2'
TARGETS={'Xe129':129,'Xe131':131}



@contextmanager
def nuclear_cache_lock(directory):
    # A shared immutable cache may be read concurrently by distinct runs.
    # Wait for its single builder; run-level locks remain nonblocking.
    with (Path(directory)/'.lock').open('a') as handle:
        deadline=time.monotonic()+95
        while True:
            try:
                fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic()>=deadline:
                    raise PhysicsError('numerical_failure','Nuclear cache lock wait exceeded 95 seconds')
                time.sleep(.05)
        try:yield
        finally:fcntl.flock(handle,fcntl.LOCK_UN)


def target_properties(target):
    if target not in TARGETS:
        raise PhysicsError('missing_data','Only pure Xe129/Xe131 synthetic targets; no natural-Xe completion')
    index=list(XE_A).index(TARGETS[target])
    return float(XE_NUCLEAR_GEV[index]),float(XE_ATOMIC_U[index]*AMU_GEV*GEV_KG)


def amplitude_squared(W, q, spin, terms):
    """Eq. 40 responses in project pn convention. A0 in GeV^-4; A1=0.
    Interference is evaluated as quadratic forms before isotope/halo averaging.
    """
    q2=np.asarray(q)**2/MN_GEV**2
    cs={op:np.zeros(2) for op in ('O1','O4','O6','O10','O11')}
    for t in terms:
        if t.operator not in cs:raise PhysicsError('unsupported_matching','Uncompiled or unsupported operator')
        cs[t.operator]=np.array([t.proton+t.neutron,t.proton-t.neutron])
    def quad(c,w):return np.einsum('...i,...ij,...j->...',c,w,c)
    longitudinal=cs['O4']+q2[...,None]*cs['O6']
    a=(quad(cs['O1'],W[...,0,:,:])+q2/4*quad(cs['O11'],W[...,0,:,:])
       +quad(longitudinal,W[...,1,:,:])/16+q2/4*quad(cs['O10'],W[...,1,:,:])
       +quad(cs['O4'],W[...,2,:,:])/16)
    return 4*np.pi/(2*spin+1)*a


class ArchivedResponse:
    def __init__(self, payload):
        self.payload=payload
        self.energy=np.asarray(payload['energy_keV'],float)
        self.q=np.asarray(payload['q_GeV'],float)
        self.W=np.asarray(payload['W'],float)
        self.target=payload['target'];self.spin=payload['nuclear_spin']
        if self.W.shape!=(len(self.energy),3,2,2) or not np.all(np.isfinite(self.W)):
            raise PhysicsError('numerical_failure','Malformed nuclear response table')
        self.response_hash=digest(payload)

    def reliability(self, model):
        """Sensitivity diagnostic on the COMPLETE supported amplitude, not an error bar.
        Nonnegative output does not certify rounded input-polynomial accuracy.
        Valid engineering evaluations remain usable; no PSD projection or clipping.
        """
        cs={op:np.zeros(2) for op in ('O1','O4','O6','O10','O11')}
        for t in model.terms:cs[t.operator]=np.array([t.proton+t.neutron,t.proton-t.neutron])
        Q=self.q**2/MN_GEV**2
        def absolute_terms(c,d,w):
            return np.einsum('i,...ij,j->...',np.abs(c),np.abs(w),np.abs(d))
        denominator=(absolute_terms(cs['O1'],cs['O1'],self.W[:,0])
          +Q/4*absolute_terms(cs['O11'],cs['O11'],self.W[:,0])
          +absolute_terms(cs['O4'],cs['O4'],self.W[:,1])/16
          +Q*absolute_terms(cs['O4'],cs['O6'],self.W[:,1])/16
          +Q*absolute_terms(cs['O6'],cs['O4'],self.W[:,1])/16
          +Q**2*absolute_terms(cs['O6'],cs['O6'],self.W[:,1])/16
          +Q/4*absolute_terms(cs['O10'],cs['O10'],self.W[:,1])
          +absolute_terms(cs['O4'],cs['O4'],self.W[:,2])/16)*4*np.pi/(2*self.spin+1)
        total=amplitude_squared(self.W,self.q,self.spin,model.terms)
        nonzero=denominator>0
        ratios=np.abs(total[nonzero])/denominator[nonzero]
        return dict(status='accuracy_unverified' if np.any(nonzero) else 'exact_zero_couplings',
          minimum_cancellation_ratio=float(np.min(ratios)) if len(ratios) else None,
          ratio_definition='abs(full quadratic sum)/sum(abs(each expanded quadratic contribution))',
          numerical_status='nonnegative' if np.all(total>=0) else 'negative_full_amplitude',
          coefficient_error_bound=None,precision_inference_eligible=False,
          reason='No certified error bound for archived nuclear inputs; positive small totals cannot certify precision. Engineering ranking only.')

    def rate(self, energy, model):
        validate_physics(model)
        if model.model_level!='NR_EFT' or model.applicability!='archived_one_body_elastic_low_energy':
            raise PhysicsError('unsupported_matching','Explicit compiled archived applicability required')
        if not np.array_equal(np.asarray(energy),self.energy):
            raise PhysicsError('outside_validity','Response grid mismatch; interpolation forbidden')
        if self.q.max()>min(model.q_max_GeV,.1*model.cutoff_GeV,.1*model.mass_GeV):
            raise PhysicsError('outside_validity','Grid exceeds declared contact/NR domain')
        a=amplitude_squared(self.W,self.q,self.spin,model.terms)
        if not np.all(np.isfinite(a)):
            raise PhysicsError('numerical_failure','Nonfinite archived squared amplitude')
        if np.any(a<0):
            raise PhysicsError('unreliable_nuclear_response','Negative archived squared amplitude at this coupling point; no clipping')
        mass,atom_kg=target_properties(self.target)
        with np.errstate(over="ignore", invalid="ignore"):
            result = (model.halo.rho_GeV_cm3/model.mass_GeV*model.initial_state_fraction*C_CMS*DAY_SECONDS
            *GEV2_CM2*KEV_GEV/atom_kg*mass/(2*np.pi)*a
            *eta(vmin(self.energy,model.mass_GeV,mass),model.halo))
        if not np.all(np.isfinite(result)) or np.any(result<0):
            raise PhysicsError("numerical_failure","Nonfinite or negative archived recoil rate")
        return result


def prepare_archive(root, energy, target, cache_dir=None):
    root=Path(root).resolve();e=np.asarray(energy,float)
    if e.ndim!=1 or not 2<=len(e)<=1024 or not np.all(np.isfinite(e)) or np.any(e<=0) or np.any(e>38) or np.any(np.diff(e)<=0):
        raise PhysicsError('outside_validity','Archive supports increasing finite (0,38] keV grid, 2..1024 points')
    mass,_=target_properties(target)
    vendor=verify_vendor(root)
    worker=Path(__file__).with_name('response_worker.py')
    request={'target':target,'q_GeV':np.sqrt(2*mass*e*KEV_GEV).tolist()}
    identity=dict(request=request,energy_keV=e.tolist(),backend_version=BACKEND_VERSION,
        archive_sha256=vendor['publisher_sha256'],worker_sha256=sha256(worker),adapter_sha256=sha256(__file__))
    base=Path(cache_dir) if cache_dir else root/'cache'/'nuclear_responses'
    base.mkdir(parents=True,exist_ok=True)
    directory=base/digest(identity);directory.mkdir(exist_ok=True)
    with nuclear_cache_lock(directory):
        path=directory/'response.json'
        if path.exists():
            saved=json.loads(path.read_text())
            if saved['identity']!=identity or saved['payload_hash']!=digest(saved['payload']):
                raise PhysicsError('numerical_failure','Nuclear cache integrity mismatch')
            return ArchivedResponse(saved['payload'])
        attempt=directory/uuid.uuid4().hex[:8];attempt.mkdir()
        runtime=attempt/'runtime'
        shutil.copytree(root/'vendor/wimpydd-1.6.2/WimPyDD',runtime/'WimPyDD')
        write_json(attempt/'request.json',request,True)
        out=attempt/'output.json'
        env=dict(os.environ,MPLBACKEND='Agg',MPLCONFIGDIR=str(runtime/'mplconfig'),PYTHONDONTWRITEBYTECODE='1')
        try:
            proc=subprocess.run([str(root/'.venv-wimpydd/bin/python'),str(worker),str(attempt/'request.json'),str(out)],
                cwd=runtime,env=env,text=True,capture_output=True,timeout=90)
            (attempt/'stdout.log').write_text(proc.stdout);(attempt/'stderr.log').write_text(proc.stderr)
        except subprocess.TimeoutExpired as exc:
            write_json(attempt/'failure.json',{'status':'timeout','seconds':90})
            raise PhysicsError('numerical_failure','Archive subprocess exceeded 90 seconds') from exc
        if proc.returncode or not out.exists():
            raise PhysicsError('numerical_failure','Archive worker failed; see '+str(attempt))
        verify_vendor(root)
        payload=json.loads(out.read_text())
        if payload['target']!=target or payload['q_GeV']!=request['q_GeV']:
            raise PhysicsError('numerical_failure','Worker returned different target/momenta')
        payload.update(energy_keV=e.tolist(),identity=identity,inference_tier='synthetic_test',
                       applicability='pure isotope, ground state, one-body archived response, elastic, <=38 keV')
        response=ArchivedResponse(payload)
        from .schemas import Term
        errors=[]
        for probe in payload['reference_probes']:
            i=probe['index'];terms=[Term(operator='O'+str(op),proton=pn[0],neutron=pn[1]) for op,pn in zip(probe['ops'],probe['pn'])]
            actual=float(amplitude_squared(response.W[i],response.q[i],response.spin,terms))
            expected=probe['amplitude']
            errors.append(abs(actual-expected)/max(abs(expected),1e-30))
            if errors[-1]>1e-10 or probe['velocity_term']!=0:
                raise PhysicsError('numerical_failure','Independent adapter/upstream amplitude comparison failed')
        payload['validation']={'reference_probes':len(errors),'max_relative_error':max(errors),
                               'tolerance':1e-10,'all_velocity_terms_zero':True}
        write_json(path,{'identity':identity,'payload_hash':digest(payload),'payload':payload},True)
        return ArchivedResponse(payload)
