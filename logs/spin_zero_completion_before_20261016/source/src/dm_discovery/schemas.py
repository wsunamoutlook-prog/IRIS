from typing import Literal
import hashlib
import json
from pydantic import BaseModel, ConfigDict, Field, model_validator


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)


class Halo(Strict):
    scenario: Literal["SHM"] = "SHM"
    rho_GeV_cm3: float = Field(default=0.3, gt=0)
    v0_kms: float = Field(default=220.0, gt=0)
    vesc_kms: float = Field(default=544.0, gt=0)
    vlab_kms: float = Field(default=232.0, gt=0)

    @model_validator(mode="after")
    def domain(self):
        if self.vlab_kms >= self.vesc_kms or self.vesc_kms + self.vlab_kms >= 3000:
            raise ValueError("SHM implementation requires 0 < vlab < vesc and nonrelativistic speeds")
        z, y = self.vesc_kms / self.v0_kms, self.vlab_kms / self.v0_kms
        if self.v0_kms < 1e-3 or not 1e-4 <= z <= 20 or y < 1e-100:
            raise ValueError("SHM numerical domain requires v0 >= 1e-3 km/s, 1e-4 <= vesc/v0 <= 20 and vlab/v0 >= 1e-100")
        return self


class Term(Strict):
    operator: Literal["O1", "O4", "O6", "O10", "O11", "SS", "VV", "AA", "SP", "PS", "PP"]
    proton: float
    neutron: float


class ModelSpec(Strict):
    schema_version: Literal["1"] = "1"
    model_level: Literal["NR_EFT", "relativistic_EFT", "simplified_model", "UV_complete"] = "NR_EFT"
    field_content: tuple[str, ...] = ("chi", "proton", "neutron")
    dm_spin: Literal[0.5] = 0.5
    dm_nature: Literal["Dirac", "Majorana"] = "Dirac"
    symmetry: Literal["U1_EM_x_Z2_DM"] = "U1_EM_x_Z2_DM"
    terms: tuple[Term, ...] = Field(min_length=1, max_length=2)
    basis: Literal["pn_GeV^-2_q_to_target"] = "pn_GeV^-2_q_to_target"
    matching_scale_GeV: float = Field(default=1.0, gt=0, le=2.0)
    mass_GeV: float = Field(default=50.0, ge=10, le=1000)
    splitting_keV: float = Field(default=0, ge=-100, le=100)
    initial_state_fraction: float = Field(default=1.0, ge=0, le=1)
    abundance_assumption: Literal["conditional_local_fraction_no_relic_prediction"] = "conditional_local_fraction_no_relic_prediction"
    halo: Halo = Halo()
    cutoff_GeV: float = Field(default=1.0, ge=0.1)
    q_max_GeV: float = Field(default=0.12, gt=0, le=0.12)
    applicability: Literal["ground_state_nuclei_one_body_coherent_Helm", "archived_one_body_elastic_low_energy"] = "ground_state_nuclei_one_body_coherent_Helm"
    provenance: str = "grammar-v1"
    priors: Literal["bounded_frequentist_fit_no_Bayesian_prior"] = "bounded_frequentist_fit_no_Bayesian_prior"

    @model_validator(mode="after")
    def consistency(self):
        if self.field_content != ("chi", "proton", "neutron"):
            raise ValueError("Only explicit nucleon-level fields are supported")
        ops = [t.operator for t in self.terms]
        if len(set(ops)) != len(ops):
            raise ValueError("Combine repeated operators before submission")
        if self.model_level == "NR_EFT" and any(o in ("SS", "VV", "AA", "SP", "PS", "PP") for o in ops):
            raise ValueError("Relativistic bilinear in NR schema")
        if self.model_level == "relativistic_EFT" and any(o not in ("SS", "VV", "AA", "SP", "PS", "PP") for o in ops):
            raise ValueError("NR operator in relativistic schema")
        if self.dm_nature == "Majorana" and "VV" in ops:
            raise ValueError("Majorana vector bilinear vanishes")
        return self

    def canonical(self):
        d = self.model_dump(mode="json")
        d.pop("provenance")
        d["terms"] = sorted(d["terms"], key=lambda t: t["operator"])
        return d

    @property
    def model_hash(self):
        return digest(self.canonical())

    @property
    def structure_hash(self):
        d = self.canonical()
        for k in ("mass_GeV", "splitting_keV", "initial_state_fraction"):
            d.pop(k)
        # Coupling values are parameters, never new interaction structures.
        d["terms"] = [t["operator"] for t in d["terms"]]
        return digest(d)


class ScanConfig(Strict):
    analysis_id: str = "synthetic-xe-v1"
    inference_tier: Literal["synthetic_test", "approximate_recast", "official_reproduction"] = "synthetic_test"
    nuclear_backend: Literal["helm", "wimpydd_archive"] = "helm"
    target: Literal["natural_xenon", "Xe129", "Xe131"] = "natural_xenon"
    grammar: Literal["baseline", "expanded_elastic"] = "baseline"
    fit_parameterization: Literal["fixed_ratios", "independent_pn"] = "fixed_ratios"
    seed: int = 20260913
    max_proposals: int = Field(default=9, ge=1, le=100)
    evaluations_per_model: int = Field(default=80, ge=12, le=10000)
    max_physics_calls: int = Field(default=800, ge=1, le=100000)
    model_timeout_seconds: float = Field(default=30, gt=0, le=600)
    mode: Literal["cold_start"] = "cold_start"
    proposal_provider: Literal["grammar_random"] = "grammar_random"
    api_budget_usd: Literal[0] = 0
    exposure_kg_day: float = Field(default=10000, gt=0)
    injection_scale: float = Field(default=0.0, ge=0)
    toys: int = Field(default=30, ge=0, le=10000)

    @model_validator(mode="after")
    def backend_scope(self):
        if self.nuclear_backend == "wimpydd_archive":
            if self.target == "natural_xenon":
                raise ValueError("Archived Xe-124/126 responses missing; natural xenon is unsupported")
            if self.grammar != "expanded_elastic" or self.inference_tier != "synthetic_test":
                raise ValueError("Archived backend requires expanded_elastic synthetic benchmark")
        elif self.target != "natural_xenon" or self.grammar != "baseline":
            raise ValueError("Helm baseline requires natural_xenon and baseline grammar")
        return self
