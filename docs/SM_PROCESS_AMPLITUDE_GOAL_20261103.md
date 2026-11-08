# Explicit SM process candidates in A/C

User authorization: include neutron and other SM particle interactions as
independent physical explanations, in both A/C, and test the implementation.
This is local implementation/validation; no new paid campaign or monitoring.

## Scientific contract

- A candidate identifies external particles, interaction kernel, incident
  population and detector capability. A name/focus label alone is not a model.
- Neutron--Xe: use the archived ENDF/B-VIII.0 elastic cross sections and angular
  distributions, exact two-body recoil endpoint, and explicit incoming-energy
  mixtures in the supported 0.5--20 MeV range. Recover the invariant unpolarized
  squared amplitude through the exact cross-section/phase-space relation.
  These data do NOT determine helicity amplitudes or their complex phases;
  never fabricate them or claim a full partial-wave unitarity certificate.
- Neutrino--Xe: implement the SM weak vector-charge current amplitude and an
  independently checked squared-amplitude cross section. Retain the existing
  Helm/charge-only approximation and tabulated atmospheric flux. No adjustable
  weak coupling, fictitious halo distribution or anomalous-event normalization.
- Also implement microscopic Compton and neutrino--electron squared-amplitude
  controls. Their atomic/source/selected-ER response is not supplied by the NR
  response: return an explicit unscored capability gap for LZ inference.
- All executable SM hypotheses fit with DM strength zero. Replace their existing
  component, never add a duplicate neutron/neutrino component. Keep all other
  backgrounds, data, response arrays, auxiliary constraints and tolerances.
- Neutron arrival-energy mixtures are conditional shape hypotheses, not a
  certified material/source/transport model. Existing tagging constraints remain
  conditional; no claim to cover cosmogenic neutrons or missing inelastic modes.
- Each SM process proposal has explicit parameters chosen by the agent and one
  charged process point plus bounded nuisance profiles; no claim of 400/1000
  SM points or of DE/750-point SM optimization. Those existing allocations apply
  to DM proposals. Preserve attempts on failure/resume, source/data/kernel hashes,
  and independent process feedback. No new quota/plateau/refinement policy.
- Report full/sample/auxiliary likelihood diagnostics and provenance; q/reward
  remain null for cross-hypothesis SM comparison. Do not use the existing DM-only
  improvement statistic as an SM/DM model-ranking or significance measure.

## Acceptance

Analytic amplitude/phase-space/endpoint/normalization checks; real ENDF isotope
and flux checks; no-negative-clipping and out-of-domain failures; no duplicate
components or changed counts/auxiliary; A/C real wire and graph/resume/budget
tests; real-input fixed SM profiles with component/likelihood reconstruction.
Complete validation and current-source matching/pole/fixed-DM controls must pass
before physical acceptance profiles. Preserve all failed attempts. Record gaps
and changed source/version rather than calling the full SM search complete.

Sources: https://arxiv.org/abs/2007.08529 ;
https://www.nndc.bnl.gov/endf-b8.0/download.html ;
https://nds.iaea.org/public/endf/endf-manual.pdf ;
https://arxiv.org/html/2609.02823v1 ;
https://arxiv.org/abs/1907.03379 ;
https://geant4.web.cern.ch/documentation/dev/prm_html/PhysicsReferenceManual/electromagnetic/gamma_incident/compton/compton.html .
