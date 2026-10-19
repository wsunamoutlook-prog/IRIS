# Mass splitting domain and DE coordinates

Implement the user's accepted finite candidate envelope, -200 MeV <= delta <=
+1 MeV, for spin 0, 1/2 and 1. Here delta is outgoing minus incoming dark-state
rest mass, not the reconstructed xenon recoil energy. Preserve amplitude-first
construction, frozen data/background, historical runs and the paused campaign.

* Keep elastic delta=0 as a discrete control. Do not infer branch probabilities
  from the lengths of optimization intervals or claim equal branch quotas.
* Endothermic DE uses a linear fraction of the declared splitting interval
  intersected with the exact natural-Xe halo threshold at the trial mass.
  Physical bounds in proposal JSON remain in keV. Full-domain bounds start at
  zero; declared nonzero refinements remain possible.
* Exothermic DE uses asinh(delta / 1 keV), monotonically equivalent to searching
  asinh(abs(delta) / 1 keV) with reversed sign. This has no positive splitting
  floor and is linear near zero, logarithmic in magnitude far from zero.
* Apply mass coordinates before the mass-dependent splitting coordinate,
  regardless of their order in the proposal. Preserve the exact seed on a
  coordinate round trip. Historical linear cards remain readable, but newly
  submitted proposals must follow the new coordinate policy.
* Broad candidate acceptance is not broad NR validation. Use exact two-body
  kinematics for support diagnostics; preserve current NR rate laws and all
  matching/unitarity gates. Screen large splitting fractions and outgoing
  velocities conservatively before fitting, with explicit unsupported status,
  no reward and no claim of physical exclusion. Registered Higgsino lifetime
  validity remains separate.
* Verify coordinate/branch/boundary behavior, exact energy conservation,
  screening, and a small offline DE/feedback/resume integration. Do not launch
  scans, real API requests or cluster jobs. No blanket full-suite rerun.
* Document the range and limitations in the existing note and compile it in
  place. Version the evaluator/grammar to prevent silent old-cache reuse.

The source response bank covers 1--700 keV true recoil. Its edge is not a
detector theorem: migration from unmodeled true energies remains unsupported.
Within the fixed 776 km/s halo and declared incoming-mass interval, exact
natural-Xe kinematics require approximately -94.89 MeV to +423.48 keV to cover
possible recoils in that window. The wider envelope is a research allowance,
not a proof of coverage of arbitrary halos, scattering channels or amplitudes.
