"""Typed incident populations and SM-process -> frozen NR response compiler."""
from pathlib import Path
from types import SimpleNamespace
from typing import Literal
import hashlib
import json
import numpy as np
from pydantic import Field, model_validator
from scipy.special import logsumexp
from .schemas import Strict, digest
from .sm_amplitudes import VERSION, neutron_dsigma, neutrino_vector_dsigma, helm_amplitude
from .neutron_elastic import load_natural, response_weights
from .atmospheric_neutrino import load_dune, minimum_energy, GF, SIN2W
from .physics import GEV2_CM2, DAY_SECONDS, KEV_GEV
from .external_o1 import nuclei
from .f_energy import aggregate
from .lz_ec_measured import LogTensor

CAPABILITIES = {
    'neutron_xe_elastic': dict(focus='neutron', status='conditional_NR',
        kernel='ENDF invariant unpolarized |M|^2; no complex phase or helicity reconstruction',
        limits='0.5..20 MeV arrival energies; fixed conditional tagging. Not a material or cosmogenic source/transport model.'),
    'neutrino_xe_vector': dict(focus='neutrino', status='conditional_NR',
        kernel='SM left-chiral current and nuclear weak vector charge; Helm',
        limits='Tabulated atmospheric flux, inherited rate constraint. No axial, nuclear excitation or secondary neutrons.'),
    'gamma_e_compton': dict(focus='ordinary_ER', status='missing_selected_response',
        kernel='Tree QED unpolarized Compton |M|^2 on a free electron',
        limits='Missing source spectrum, bound-electron/material transport and selected joint ER/veto response.'),
    'neutrino_e_elastic': dict(focus='neutrino', status='missing_selected_response',
        kernel='SM charged/neutral weak current, explicit flavor and antineutrino couplings on a free electron',
        limits='Missing source-specific flux/atomic treatment and selected joint ER/veto response. Cannot use NR kernels.'),
}


class ProcessCard(Strict):
    channel: Literal['neutron_xe_elastic','neutrino_xe_vector','gamma_e_compton','neutrino_e_elastic']
    energies_MeV: tuple[float, ...] = Field(default=(), max_length=4)
    weights: tuple[float, ...] = Field(default=(), max_length=4)

    @model_validator(mode='after')
    def physical(self):
        if self.channel=='neutron_xe_elastic':
            if not self.energies_MeV or len(self.energies_MeV)!=len(self.weights):
                raise ValueError('Neutron requires 1..4 explicit arrival energies and matching weights')
            if (not np.isfinite(self.energies_MeV+self.weights).all() or
                    any(not .5<=e<=20 for e in self.energies_MeV) or
                    any(w<=0 for w in self.weights) or abs(sum(self.weights)-1)>1e-12 or
                    any(a>=b for a,b in zip(self.energies_MeV,self.energies_MeV[1:]))):
                raise ValueError('Ordered distinct 0.5..20 MeV energies, positive unit-sum incoming weights required')
        elif self.energies_MeV or self.weights:
            raise ValueError('This channel has no free incident-spectrum coordinates')
        return self


def input_contract(root):
    root=Path(root);folder=root/'data/sm_alternatives_20261015'
    manifest=json.loads((folder/'neutron_data_manifest.json').read_text())
    hashes={}
    for row in manifest['rows']:
        p=folder/row['file'];h=hashlib.sha256(p.read_bytes()).hexdigest()
        if h!=row['sha256']:raise ValueError('Changed ENDF input '+row['file'])
        hashes[str(p.relative_to(root))]=h
    flux=root/'data/atmospheric_neutrino_20261015/dune_with_muon_solmin.d'
    h=hashlib.sha256(flux.read_bytes()).hexdigest()
    # Original public table was archived before this feature; bind its bytes.
    old=json.loads((root/'benchmarks/atmospheric_bank_v3_20261015/manifest.json').read_text())
    if h!=old['inputs'][str(flux.relative_to(root))]:raise ValueError('Changed archived atmospheric flux')
    return dict(version=VERSION,files=dict(hashes,**{str(flux.relative_to(root)):h}),
        atmospheric_parent_manifest_hash=digest(old),neutron_manifest_hash=digest(manifest),
        sources=['https://www.nndc.bnl.gov/endf-b8.0/download.html','https://arxiv.org/abs/2007.08529'],
        capabilities=CAPABILITIES)


def neutrino_rate(flux, recoils, order=8):
    """Natural Xe rate /kg/day/keV from microscopic differential cross section."""
    r=np.asarray(recoils,float);out=np.zeros_like(r);z,w=np.polynomial.legendre.leggauss(order)
    if r.ndim!=1 or not np.isfinite(r).all() or np.any(r<=0) or order<4:
        raise ValueError('Positive recoil vector and quadrature order required')
    for iso in nuclei('Xe'):
        mass=iso['nuclear_mass_GeV'];a=iso['A'];qw=a-iso['Z']-(1-4*SIN2W)*iso['Z']
        ff=helm_amplitude(np.sqrt(2*mass*r*KEV_GEV),a)
        emin=minimum_energy(r,mass)
        for lo,hi in zip(flux.energy_GeV[:-1],flux.energy_GeV[1:]):
            lower=np.maximum(lo,emin);use=lower<hi
            if not use.any():continue
            low=np.log(lower[use]);high=np.log(hi)
            energies=np.exp((low[:,None]+high)/2+(high-low[:,None])*z/2)
            t=r[use,None]*KEV_GEV
            # Exact phase-space conversion of the analytic current contraction.
            ds=neutrino_vector_dsigma(energies,t,mass,qw,ff[use,None])
            if np.any(ds<0):raise ArithmeticError('Negative SM weak differential cross section')
            out[use]+=iso['nuclei_per_kg']*DAY_SECONDS*GEV2_CM2*KEV_GEV*np.sum(
                ds*flux.value(energies)*energies*w,axis=1)*(high-low)/2
    if not np.isfinite(out).all() or np.any(out<0):raise ArithmeticError('Invalid SM rate')
    return out


def fold(forward, weights):
    use=weights>0
    if not use.any() or not np.isfinite(weights).all() or np.any(weights<0):
        raise ArithmeticError('No finite positive response support')
    values=logsumexp(forward.logs[:,use]+np.log(weights[use])[None,:,None,None],axis=1)
    totals=logsumexp(values,axis=(1,2))
    if not np.isfinite(totals).all():raise ArithmeticError('Nonfinite selected SM yield')
    if np.max(abs(np.expm1(totals-totals[24])))>1e-10:
        raise ArithmeticError('Gain-dependent selected normalization')
    return LogTensor((values-totals[:,None,None]).reshape(7,7,17,56),2),float(np.exp(totals[24]))


class ProcessCompiler:
    def __init__(self, root, forward):
        self.root=Path(root);self.forward=forward;self.contract=input_contract(root)
        self.neutrons=load_natural(self.root/'data/sm_alternatives_20261015')
        self.flux=load_dune(self.root/'data/atmospheric_neutrino_20261015/dune_with_muon_solmin.d')

    def compile(self, card):
        if CAPABILITIES[card.channel]['status']!='conditional_NR':
            raise NotImplementedError(CAPABILITIES[card.channel]['limits'])
        grid=self.forward.grid;previous=None;history=[]
        for order in (8,16,32):
            if card.channel=='neutron_xe_elastic':
                evaluations=[SimpleNamespace(A=e.A,endpoint=e.endpoint,
                    differential=lambda k,t,e=e:neutron_dsigma(e,k,t)) for e in self.neutrons]
                weights=sum(w*response_weights(evaluations,k,grid,order=order)
                            for k,w in zip(card.energies_MeV,card.weights))
            else:
                z,w=np.polynomial.legendre.leggauss(order)
                lo,hi=grid[:-1],grid[1:]
                energies=((lo+hi)[:,None]/2+(hi-lo)[:,None]*z/2).ravel()
                integrals=((hi-lo)[:,None]*np.broadcast_to(w,(len(lo),order))/2).ravel()
                weights=aggregate(grid,energies,integrals,neutrino_rate(self.flux,energies))
            norm=float(weights@self.forward.acceptance)
            if norm<=0:raise NotImplementedError('No accepted response support in 1..700 keV')
            error=None if previous is None else float(abs(weights-previous)@self.forward.acceptance/norm)
            history.append(dict(order=order,selected_relative_l1=error))
            if error is not None and error<1e-5:break
            previous=weights
        else:raise ArithmeticError('SM recoil quadrature unresolved')
        tensor,norm=fold(self.forward,weights)
        audit=dict(version=VERSION,card=card.model_dump(mode='json'),input_contract_hash=digest(self.contract),
            response_hash=self.forward.hash,quadrature=history,response_window_keV=[float(grid[0]),float(grid[-1])],
            raw_selected_integral=norm,raw_selected_integral_unit='barn' if card.channel=='neutron_xe_elastic' else 'events/kg/day',
            normalized_shape_hash=digest(tensor.coefficients.tolist()),
            amplitude=CAPABILITIES[card.channel],source_transport_certified=False,
            normalization='Conditional neutron selected count or inherited constrained atmospheric count; no fitted SM coupling',
            omitted_physics='No continuation outside frozen response; source/geometry/multiplicity and unlisted nuclear channels absent')
        return tensor,audit,weights
