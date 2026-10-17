#!/usr/bin/env python3
"""Exact polynomial quotient certificate for the finite local generator inventory.

Fixed rational external masses; identities hold for all elastic kinematics at
those masses. This is NOT a mass-generic completeness theorem or an SM basis.
No numerical rank tolerance. Requires optional SymPy (1.14 used in this run).
"""
from functools import lru_cache
from itertools import product, permutations
from pathlib import Path
from fractions import Fraction
import argparse
import hashlib
import json
import sys
import time
import numpy as np
from sympy import QQ_I, QQ, factor as symfactor
from sympy.polys.fields import field
from sympy.polys.rings import ring

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))
from dm_discovery.amplitude_space import CLIFFORD, GAMMA, EPSILON, METRIC, RANK, contact_generators
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.search import source_fingerprint
from dm_discovery.schemas import digest


class PolynomialAmplitudes:
    def __init__(self, m, n, majorana=False):
        self.majorana = majorana
        self.parametric = m is None
        if self.parametric:
            self.ring, self.E, self.e, self.x, self.z, m, n = ring("E,e,x,z,m,n", QQ_I)
            self.field, self.fm, self.fn = field("m,n", QQ)
        else:
            self.ring, self.E, self.e, self.x, self.z = ring("E,e,x,z", QQ_I)
        self.m, self.n = m, n
        r, E, e, x, z = self.ring, self.E, self.e, self.x, self.z
        def matrix(a):
            return np.array([[r.ground_new(QQ_I(int(v.real), int(v.imag))) for v in row] for row in a], object)
        sx = matrix(np.array([[0, 1], [1, 0]])); sz = matrix(np.diag([1, -1]))
        eye = matrix(np.eye(2)); gamma0 = matrix(GAMMA[0])
        def currents(energy, mass, px, pz):
            ui = np.vstack((eye*(energy+mass), sx*px+sz*pz))
            uo = np.vstack((eye*(energy+mass), sx*px-sz*pz))
            # Spinors in this plane are real; conjugation only occurs in Gamma entries.
            bar = uo.T@gamma0
            out = {}
            for name, rank in RANK.items():
                for inds in product(range(4), repeat=rank):
                    g = CLIFFORD[name][inds] if rank else CLIFFORD[name]
                    out[name, inds] = bar@matrix(g)@ui
            return out
        self.left = currents(E, m, x, z)
        self.right = currents(e, n, -x, -z)
        self.mom = {"k": (2*E, 2*x, r.zero, r.zero), "l": (2*e, -2*x, r.zero, r.zero),
                    "q": (r.zero, r.zero, r.zero, 2*z)}

    @lru_cache(None)
    def spin_product(self, left, li, right, ri):
        return np.kron(self.left[left, li], self.right[right, ri]).ravel()

    @lru_cache(None)
    def reduced_monomial(self, powers):
        a, b, c, d = powers[:4]
        E, e, x, z = self.E, self.e, self.x, self.z
        extra = self.m**powers[4]*self.n**powers[5] if self.parametric else 1
        return (extra*E**(a%2)*e**(b%2)*x**c*z**d *
                (self.m**2+x*x+z*z)**(a//2)*(self.n**2+x*x+z*z)**(b//2))

    def vector(self, term):
        r = self.ring
        rl, rr = RANK[term.left], RANK[term.right]
        count = rl+rr+len(term.momenta)
        total = np.array([r.zero for _ in range(16)], object)
        eps_values = permutations(range(4)) if term.epsilon else [()]
        for eps in eps_values:
            for paired in product(range(4), repeat=len(term.pairs)):
                inds = [0]*count
                sign = int(EPSILON[eps]) if eps else 1
                for slot, value in zip(term.epsilon, eps): inds[slot] = value
                for (a, b), value in zip(term.pairs, paired):
                    inds[a] = inds[b] = value
                    sign *= int(METRIC[value])
                factor = r.ground_new(QQ_I(sign, 0))
                for j, key in enumerate(term.momenta): factor *= self.mom[key][inds[rl+rr+j]]
                if not factor: continue
                spin = self.spin_product(term.left, tuple(inds[:rl]), term.right, tuple(inds[rl:rl+rr]))
                total += spin*factor
        phase = (1j)**term.momenta.count("q")
        factor = r.ground_new(QQ_I(int(phase.real), int(phase.imag)))
        s = (self.E+self.e)**2
        if self.majorana:
            eta = {"S":1,"P":1,"V":-1,"A":1,"T":-1}[term.left]*(-1)**term.momenta.count("k")
            u = 2*(self.m**2+self.n**2)-s+4*self.z**2
            dressing = (s**term.s_power+eta*u**term.s_power)/2
        else:
            dressing = s**term.s_power
        factor *= dressing*(-4*self.z**2)**term.t_power
        vector = {}
        for i, poly in enumerate(total):
            poly *= factor
            reduced = r.zero
            for powers, coef in poly.items(): reduced += self.reduced_monomial(powers)*coef
            for powers, value in reduced.items():
                for component, coef in enumerate((value.x, value.y)):
                    if coef:
                        value = Fraction(int(coef.numerator), int(coef.denominator))
                        key = (i,)+powers[:4]+(component,)
                        if self.parametric:
                            value = self.field.ground_new(QQ(value.numerator,value.denominator))*self.fm**powers[4]*self.fn**powers[5]
                        vector[key] = vector.get(key, 0)+value
        return vector


def add_scaled(target, other, factor):
    if not factor: return
    for key, value in other.items():
        new = target.get(key, Fraction(0))+factor*value
        if new: target[key] = new
        elif key in target: del target[key]


def certify(m, n, majorana=False):
    algebra = PolynomialAmplitudes(m, n, majorana)
    terms = sorted(enumerate(contact_generators()), key=lambda it: (it[1].operator_dimension, it[0]))
    pivots, originals, basis, relations, ranks, pivot_values = {}, {}, [], {}, {}, []
    for step, (idx, term) in enumerate(terms):
        v = algebra.vector(term)
        original = v.copy(); expansion = {}
        for key, (pv, expression) in pivots.items():
            factor = v.get(key, Fraction(0))
            if factor:
                add_scaled(v, pv, -factor); add_scaled(expansion, expression, factor)
        if v:
            key = min(v); factor = v[key]
            pivot_values.append(factor)
            normalized = {k:value/factor for k, value in v.items()}
            expression = {idx:1/factor}
            add_scaled(expression, expansion, -1/factor)
            pivots[key] = normalized, expression
            basis.append(idx); originals[idx] = original
            relations[idx] = {idx:algebra.field.one if algebra.parametric else Fraction(1)}
        else:
            relations[idx] = expansion
        # Independent recomposition from original basis columns; exact rationals.
        check = {}
        for j, coef in relations[idx].items(): add_scaled(check, originals[j], coef)
        assert check == original, f"Polynomial identity failed at generator {idx}"
        ranks[term.operator_dimension] = len(basis)
        if step % 100 == 0: print(f"mass={m},{n} {step}/{len(terms)}, rank={len(basis)}", flush=True)
    def encode(coef):
        def polynomial(poly):
            return [[list(powers), str(value)] for powers,value in sorted(poly.items())]
        return dict(numerator=polynomial(coef.numer),denominator=polynomial(coef.denom))
    extra = {}
    if algebra.parametric:
        denominators = sorted({str(symfactor(c.denom.as_expr())) for rel in relations.values() for c in rel.values()})
        extra = dict(rational_relations={str(i):{str(j):encode(c) for j,c in rel.items()} for i,rel in relations.items()},
                     nonzero_mass_denominators=denominators,
                     nonzero_pivot_conditions=sorted({str(symfactor(c.as_expr())) for c in pivot_values}))
        # Every coefficient has mass dimension d_j-d_i: check homogeneity exactly.
        for j, rel in relations.items():
            dj = next(t.operator_dimension for idx,t in terms if idx==j)
            for i, c in rel.items():
                di = next(t.operator_dimension for idx,t in terms if idx==i)
                assert {sum(k) for k in c.numer} == {dj-di+sum(next(iter(c.denom)))}
    return dict(masses_GeV=[m, n] if not algebra.parametric else "symbolic m,n", rank_through_dimension=ranks, independent_generator_indices=basis,
                exact_relations={str(i):{str(j):str(c) for j,c in rel.items()} for i,rel in relations.items()},
                raw_generators=len(terms), all_polynomial_recompositions_zero=True,
                ideal=["E^2-x^2-z^2-m^2", "e^2-x^2-z^2-n^2"] if algebra.parametric else [f"E^2-x^2-z^2-{m*m}", f"e^2-x^2-z^2-{n*n}"],
                common_spinor_denominator="(E+m)(e+n)",
                coefficient_field="Q(m,n)" if algebra.parametric else "rational; real and imaginary spin entries kept separately",
                nature="diagonal_Majorana_projected" if majorana else "Dirac_distinguishable",
                generator_hash=digest([t.model_dump() for t in contact_generators()]),
                scope="exact quotient of this enumerated grammar; real and imaginary spin entries retained",
                mass_generic_completeness=algebra.parametric, **extra)


def main():
    p=argparse.ArgumentParser();p.add_argument("--output",required=True);p.add_argument("--masses",nargs=2,type=int,default=(3,2));p.add_argument("--symbolic-masses",action="store_true");p.add_argument("--majorana",action="store_true")
    args=p.parse_args()
    if min(args.masses)<=0: raise ValueError("Positive integer masses required for this certificate")
    out=Path(args.output);out.mkdir(parents=True,exist_ok=False)
    start=time.monotonic();result=certify(None,None,args.majorana) if args.symbolic_masses else certify(*args.masses,args.majorana)
    result.update(elapsed_seconds=time.monotonic()-start, source_hash=source_fingerprint(ROOT),
                  evaluator_version=EVALUATOR_VERSION, inference_tier="synthetic_test", dataset_hash=None)
    (out/"certificate.json").write_text(json.dumps(result,indent=2)+"\n")
    raw=Path(__file__).read_bytes();(out/Path(__file__).name).write_bytes(raw)
    (out/"script_sha256.txt").write_text(hashlib.sha256(raw).hexdigest()+"\n")
    print(json.dumps({k:v for k,v in result.items() if k not in ('exact_relations','rational_relations')},indent=2))


if __name__=="__main__": main()
