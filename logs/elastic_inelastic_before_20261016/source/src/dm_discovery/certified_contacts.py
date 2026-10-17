"""Safe runtime use of exact contact-coordinate certificates; no symbolic eval."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import numpy as np
from .schemas import digest
from .amplitude_space import ContactSpec, contact_generators


class CertifiedContacts:
    def __init__(self, path, expected_sha256):
        raw = Path(path).read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected_sha256:
            raise ValueError("Contact certificate hash mismatch")
        self.certificate = json.loads(raw)
        self.generators = list(contact_generators())
        if digest([g.model_dump() for g in self.generators]) != self.certificate['generator_hash']:
            raise ValueError("Contact grammar differs from the certified inventory")
        self.indices = self.certificate['independent_generator_indices']
        self.lookup = {self.key(t)[0]:i for i,t in enumerate(self.generators)}

    @staticmethod
    def key(term):
        d = term.model_dump()
        d['h'] = 1.
        d['pairs'] = sorted(tuple(sorted(p)) for p in term.pairs)
        epsilon = tuple(term.epsilon)
        sign = (-1)**sum(epsilon[i]>epsilon[j] for i in range(len(epsilon)) for j in range(i+1,len(epsilon)))
        d['epsilon'] = sorted(epsilon)
        return digest(d), sign

    @staticmethod
    def coefficient(encoded, m, n):
        def poly(terms):
            return sum(float(Fraction(coef))*m**powers[0]*n**powers[1] for powers,coef in terms)
        den = poly(encoded['denominator'])
        if den == 0:
            raise ValueError("Certificate specialization has a zero denominator")
        return poly(encoded['numerator'])/den

    def reduce(self, spec, m, n):
        if not np.isfinite([m,n]).all() or min(m,n)<=0:
            raise ValueError("Positive finite external masses required")
        coefficients = dict.fromkeys(self.indices,0.)
        for term in spec.terms:
            key, sign = self.key(term)
            j = self.lookup[key]
            for i, value in self.certificate['rational_relations'][str(j)].items():
                i = int(i)
                scale = spec.reference_GeV**(self.generators[i].operator_dimension-term.operator_dimension)
                coefficients[i] += term.h*sign*self.coefficient(value,m,n)*scale
        terms = tuple(self.generators[i].model_copy(update={'h':h}) for i,h in coefficients.items() if h != 0)
        if not terms:
            terms = (self.generators[0].model_copy(update={'h':0.}),)
        return ContactSpec(reference_GeV=spec.reference_GeV,terms=terms)

    def basis(self, max_dimension=8):
        if max_dimension not in (6,7,8):
            raise ValueError("Only dimensions 6,7,8 are certified")
        return [self.generators[i] for i in self.indices if self.generators[i].operator_dimension<=max_dimension]
