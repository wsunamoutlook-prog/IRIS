# Mass-domain and logarithmic-search revision

User-authorized scope: use incoming DM masses from 1 GeV to 100 TeV for
the unified spin-0, spin-1/2 and spin-1 amplitude-first interface. Optimize
x_m = log10(m_a / GeV), with global domain [0,5]. These endpoints are search
choices, not a thermal-abundance or all-channel unitarity certificate.

## Execution boundary

- The real 500-call campaign remains PAUSED. Do not submit/resume Slurm jobs,
  delete its STOP_AFTER_ROUND marker, upload a new contract over it, or call API.
- Preserve its 28-round checkpoint, source snapshot, data and result files.
- Keep LZ data, backgrounds, halo, splitting range, F grammar, lifetime gates,
  finite-energy unitarity policy and reward unchanged.
- Do not silently expand historical dedicated scanners or the registered
  Higgsino lifetime's 500--5000 GeV validity range.

## Implementation and acceptance

1. Share incoming mass bounds across native scalar, Dirac/local Dirac and vector
   cards and unified DE validation. Fixed-mass control proposals remain possible.
2. Default an omitted mass-coordinate scale to log10; reject explicit linear
   mass coordinates at the new proposal boundary. Preserve the ability to read
   historical linear-coordinate cards without claiming compatible run resume.
3. Expose the domain and scale in provider grammar, update mock proposals and
   document that uniformly initialized log coordinates allocate equal expected
   weight per decade; adaptive DE does not enforce subsequent decade quotas.
4. Check endpoints, out-of-domain rejection, all-family round trips, actual DE
   coordinate use, mocked LangGraph feedback/resume and numerical/physical
   controls at new masses. Keep unsupported physics distinct from exclusion.
5. Version the new source/evaluator contract; old caches/checkpoints must not be
   reused as if the search policy were unchanged. Run required validation.
6. Update the current note's parameter table while preserving historical scans;
   compile that existing source in place. Report failures and scope honestly.

This work does not fit new experimental candidates or claim a new best mass.
