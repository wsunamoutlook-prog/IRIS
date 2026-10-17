"""Explicit synthetic dataset boundary. Hash original JSON before type validation.
A valid schema is not experimental provenance or physics validation.
"""
from typing import Annotated, Literal
import numpy as np
from pydantic import Field, StrictInt, model_validator
from .schemas import Strict, ModelSpec, digest

Positive = Annotated[float,Field(gt=0,strict=True)]
Nonnegative = Annotated[float,Field(ge=0,strict=True)]
Sha256 = Annotated[str,Field(pattern=r'^[0-9a-f]{64}$')]


class BootstrapMetadata(Strict):
    toy_index: Annotated[StrictInt,Field(ge=0)]
    true_background_scale: Literal[1.0]
    null_signal: Literal[0.0]
    seed_stream: Literal['PCG64 from calibration seed']


class SyntheticDataset(Strict):
    analysis_id: Annotated[str,Field(min_length=1)]
    inference_tier: Literal['synthetic_test']
    source: Literal['project-generated Poisson sample; NOT LZ']
    seed: Annotated[StrictInt,Field(ge=0)]
    target: Literal['natural_xenon','Xe129','Xe131']
    nuclear_backend: Literal['helm','wimpydd_archive']
    nuclear_response_hash: Sha256 | None
    response_version: Literal['synthetic-gaussian-0.7keV-eff-v1']
    sigma_keV: Positive
    exposure_kg_day: Positive
    true_grid_keV: tuple[Positive,...] = Field(min_length=2)
    edges_keV: tuple[float,...] = Field(min_length=2)
    counts: tuple[Annotated[StrictInt,Field(ge=0,le=2**53-1)],...] = Field(min_length=1)
    background: tuple[Nonnegative,...] = Field(min_length=1)
    background_aux_observation: float
    background_aux_sigma: Positive
    injection_signal: tuple[Nonnegative,...] = Field(min_length=1)
    injection_scale: Nonnegative
    injection_model: ModelSpec
    dataset_hash: Sha256
    bootstrap: BootstrapMetadata | None = None

    @model_validator(mode='after')
    def consistency(self):
        if np.any(np.diff(self.true_grid_keV)<=0) or np.any(np.diff(self.edges_keV)<=0):
            raise ValueError('Strictly increasing true and observed grids required')
        n=len(self.edges_keV)-1
        if any(len(x)!=n for x in (self.counts,self.background,self.injection_signal)):
            raise ValueError('Counts, background and injection must match observed bins')
        if self.nuclear_backend=='helm':
            if self.target!='natural_xenon' or self.nuclear_response_hash is not None:
                raise ValueError('Helm dataset requires natural_xenon and no archive hash')
        elif self.target not in ('Xe129','Xe131') or self.nuclear_response_hash is None:
            raise ValueError('Archive dataset requires declared pure target and response hash')
        if self.injection_scale==0 and any(self.injection_signal):
            raise ValueError('Zero injection scale cannot declare nonzero generated signal')
        if self.bootstrap is not None and self.injection_scale!=0:
            raise ValueError('Background bootstrap cannot declare a signal injection')
        return self


def validate_synthetic_dataset(dataset):
    if not isinstance(dataset,dict):raise ValueError('Dataset must be a JSON object')
    d=dict(dataset);h=d.pop('dataset_hash',None)
    if h!=digest(d):raise ValueError('Dataset content hash mismatch')
    return SyntheticDataset.model_validate(dataset)
