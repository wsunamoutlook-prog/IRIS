#!/usr/bin/env python3
"""Offline, fixed-card feasibility benchmark. No AI calls, toys or theory search.

Run full project validation first. Output directories must be new, preserving
every attempt. Real SED use is approximate_recast; algebra checks synthetic_test.
"""
import argparse
import csv
import hashlib
import importlib.metadata
import json
from pathlib import Path
import shutil
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.search import source_fingerprint, snapshot_sources, utc
from dm_discovery.amplitude_space import (
    ElasticPoint, ContactTerm, regular_term, project_f, chart, aa_f,
    contact_generators, subtracted_bubble, SIGMA,
)
from dm_discovery.matching import exact_bilinear_amplitude
from dm_discovery.cross_scale import (
    VectorBenchmark, PhotonYields, DwarfSED, photon_flux, cms_readiness, PINNED,
)
from dm_discovery.schemas import digest


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)+"\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--data", default=str(ROOT/"data/cross_scale_v1_20261009"))
    args = parser.parse_args()
    out, data = Path(args.output).resolve(), Path(args.data).resolve()
    source = source_fingerprint(ROOT)
    gate = json.loads((ROOT/"logs/validation_summary.json").read_text())
    if gate["status"] != "passed" or gate["source_hash"] != source:
        raise SystemExit("Current-source validation required: python -m dm_discovery validate --config configs/validation.yaml")
    out.mkdir(parents=True, exist_ok=False)
    snapshot_sources(ROOT, out)
    shutil.copy2(__file__, out/Path(__file__).name)
    for name in ("pytest.log", "pytest.xml", "validation_summary.json"):
        shutil.copy2(ROOT/"logs"/name, out/name)
    tolerances = dict(spin_reference_relative=2e-11, analytic_aa_relative=2e-11,
                      chart_reconstruction_relative=2e-11, threshold_absolute=1e-12,
                      bubble_absolute=2e-10, equal_dd_relative=1e-12)
    # Persist thresholds BEFORE evaluation. Failed runs remain for audit.
    dump(out/"predeclared_tolerances.json", tolerances)
    generators = list(contact_generators())
    dump(out/"contact_grammar_inventory.json", dict(
        status="redundant_generating_inventory_not_independent_basis", grammar_version="elastic-dirac-lorentz-d8-1",
        terms=[t.model_dump() for t in generators], independent_dimension=None))
    rows, total_regular, f_examples = [], 0, []
    for p, c in ((2., .2), (1., -.8), (3., .9)):
        k = ElasticPoint(m_chi=3, m_target=2, momentum=p, cos_theta=c)
        for name in ("SS", "SP", "PS", "PP", "VV", "AA", "VA", "AV", "TT"):
            pairs = ((0, 1),) if name in ("VV", "AA", "VA", "AV") else ((0, 2), (1, 3)) if name == "TT" else ()
            a = regular_term(ContactTerm(left=name[0], right=name[1], pairs=pairs), k)
            total_regular += 1
            got = project_f(a, k)
            ref_error, aa_error = None, None
            if name in ("SS", "SP", "PS", "PP", "VV", "AA"):
                ref = exact_bilinear_amplitude(name, 3, 2, p, np.arccos(c))
                ref_error = float(np.linalg.norm(a-ref)/np.linalg.norm(ref))
                assert ref_error < tolerances["spin_reference_relative"]
            if name == "AA":
                aa_error = float(np.linalg.norm(chart(k)@aa_f(k, 1)-a.ravel())/np.linalg.norm(a))
                assert aa_error < tolerances["analytic_aa_relative"]
            assert got["relative_error"] < tolerances["chart_reconstruction_relative"]
            rows.append(dict(structure=name, p=p, cos_theta=c, spin_reference_error=ref_error,
                             analytic_aa_error=aa_error, reconstruction_error=got["relative_error"],
                             active_F=int(np.count_nonzero(abs(got["F"])>1e-9)), condition=got["condition"]))
            if p == 2.:
                f_examples.append(dict(structure=name, point=k.model_dump(),
                                       coefficient_GeV_minus2=1.,
                                       F_real=got["F"].real.tolist(), F_imag=got["F"].imag.tolist()))
    dump(out/"F_examples.json", f_examples)
    with (out/"pointwise_physics.csv").open("w") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
    limits = []
    for p, c in ((0., .2), (1e-10, .2), (2., 1.), (2., -1.)):
        k = ElasticPoint(m_chi=3, m_target=2, momentum=p, cos_theta=c)
        a = regular_term(ContactTerm(left="A", right="A", pairs=((0, 1),)), k)
        total_regular += 1
        f = project_f(a, k)
        assert f["F"] is None and np.isfinite(a).all()
        err = None
        if p <= 1e-10:
            ref = -24*sum(np.kron(s, s) for s in SIGMA)
            err = float(np.max(abs(a-ref)))
            assert err < tolerances["threshold_absolute"]
        limits.append(dict(p=p, cos_theta=c, chart_status=f["status"], regular_finite=True,
                           threshold_absolute_error=err))
    dump(out/"singular_limits.json", limits)
    z, m = 25., 2.
    beta = np.sqrt(1-4*m*m/z)
    expected = 2-beta*np.log((1+beta)/(1-beta))+1j*np.pi*beta
    bubble_error = float(abs(subtracted_bubble(z, m)-expected))
    assert bubble_error < tolerances["bubble_absolute"]

    yields, sed = PhotonYields(data), DwarfSED(data, "Draco")
    # Same low-q vector nucleon coefficient; distinct hard-scale annihilation.
    cards = [VectorBenchmark(m_chi_GeV=1000, mediator_GeV=3000, g_chi=.2, g_quark=.05),
             VectorBenchmark(m_chi_GeV=1000, mediator_GeV=5000, g_chi=.2, g_quark=.05*(5/3)**2)]
    results, spectra = [], []
    for i, card in enumerate(cards):
        hard_point = ElasticPoint(m_chi=card.m_chi_GeV, m_target=4.18, momentum=500, cos_theta=.2)
        hard_f = card.quark_f(hard_point)
        assert hard_f["status"] == "ok" and hard_f["relative_error"] < 2e-11
        flux = photon_flux(card, yields, sed)
        profile = sed.profile_j(flux)
        assert not profile["boundary_optimum"]
        results.append(dict(card=card.model_dump(), width_GeV=card.width(), c1_GeV_minus2=card.nucleon_c1(),
                            sigma_p_cm2=card.sigma_p_cm2(), sigma_v_cm3_s=card.sigma_v_by_flavour(),
                            J_profile=profile, inference_tier="approximate_recast", global_pvalue=None,
                            quark_F=dict(point=hard_point.model_dump(), F_real=hard_f["F"].real.tolist(),
                                         F_imag=hard_f["F"].imag.tolist(), relative_error=hard_f["relative_error"]),
                            data_scope="single Draco SED, continuum-quark PPPC yields; no LZ/CMS score"))
        spectra.extend(dict(card=i, energy_GeV=float(e), photon_flux_per_MeV=float(f))
                       for e, f in zip(sed.energy_GeV, flux))
    with (out/"fixed_card_photon_spectra.csv").open("w") as f:
        writer = csv.DictWriter(f, fieldnames=list(spectra[0])); writer.writeheader(); writer.writerows(spectra)
    dd_error = abs(results[0]["sigma_p_cm2"]/results[1]["sigma_p_cm2"]-1)
    assert dd_error < tolerances["equal_dd_relative"]
    dump(out/"fixed_card_results.json", results)
    dump(out/"cms_readiness.json", cms_readiness(data))
    audit = dict(
        fermi_sed=dict(status="available_and_used", name="Draco", bins=26,
                       release="https://doi.org/10.6084/m9.figshare.24058650.v2", sed_sha256=sed.sed_sha256,
                       tier="approximate_recast", assumptions=["reference spectral shape per bin", "Gaussian auxiliary in log10 J",
                                                               "symmetric Dirac total density", "single dwarf; no stacking"]),
        fermi_precomputed_TS=dict(status="blocked_axis_ambiguity", reason="release webpage says 1--1000 GeV; supplied usage notebook uses logspace(0,4,40), 1--10000 GeV. No precomputed TS used."),
        pppc=dict(status="available_and_used", role="theory photon yields, not experimental observations",
                  release="https://www.marcocirelli.net/PPPC4DMID.html", version="Release 6, EW-corrected quark continuum"),
        cms=cms_readiness(data),
        lz=dict(status="existing_v1_results_only", latest_release_check="HTTP 403; cannot establish whether release has changed",
                full_event_likelihood="blocked: no complete response/background/nuisance workspace verified in this task",
                source="https://www.hepdata.net/record/ins3199115?version=1", likelihood=None),
        hess=dict(status="not_acquired_for_likelihood", likelihood=None),
        disappearing_tracks=dict(status="no_validated_efficiency_package", likelihood=None),
    )
    dump(out/"data_readiness.json", audit)
    summary = dict(status="passed", analysis_id="cross-scale-feasibility-v1", created_at_utc=utc(),
                   evaluator_version=EVALUATOR_VERSION, source_hash=source, dataset_hash=digest(PINNED),
                   inference_tiers={"amplitude_checks":"synthetic_test", "Draco_SED":"approximate_recast"},
                   counts=dict(raw_redundant_contact_generators=len(generators),
                               independently_classified_contact_structures=None, fixed_model_cards=2,
                               theoretical_parameter_fits=0, nuisance_J_profiles=2,
                               regular_spin_evaluations=total_regular+len(cards), generic_chart_projections=len(rows)+len(limits)+len(cards),
                               llm_calls=0, toys=0),
                   max_spin_reference_relative_error=max(r["spin_reference_error"] for r in rows if r["spin_reference_error"] is not None),
                   max_analytic_aa_relative_error=max(r["analytic_aa_error"] for r in rows if r["analytic_aa_error"] is not None),
                   max_chart_reconstruction_error=max(r["reconstruction_error"] for r in rows),
                   bubble_master_absolute_error=bubble_error, equal_dd_relative_error=dd_error,
                   annihilation_rate_ratio=sum(results[0]["sigma_v_cm3_s"].values())/sum(results[1]["sigma_v_cm3_s"].values()),
                   global_pvalue=None, full_unitarity_certificate=False, full_local_basis_certificate=False,
                   main_search_integration=False,
                   interpretation="Feasibility and a fixed-model approximate likelihood; no exclusion/discovery or UV-completion claim.")
    dump(out/"summary.json", summary)
    versions = {p: importlib.metadata.version(p) for p in ("numpy", "scipy", "pydantic", "astropy", "pytest")}
    manifest = dict(created_at_utc=utc(), dependencies=versions, source_hash=source, dataset_hash=digest(PINNED),
                    evaluator_version=EVALUATOR_VERSION, data_files=PINNED,
                    files={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(out.iterdir()) if p.is_file()})
    dump(out/"manifest.json", manifest)
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
