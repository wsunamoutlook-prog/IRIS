# Inputs and derivations still needed for full natural-xenon coverage

This is separate from the unchanged LZ ER/EC-tail likelihood limitations.
The present round changes the signal-side amplitude/nuclear evaluator only.

## Missing input: Xe124 and Xe126

Checked on 2026-10-16: the public [dmscatter Xe target directory](https://github.com/ogorton/dmscatter/tree/master/targets/Xe)
lists 128,129,130,131,132,134,136 for GCN and JJ55. The pinned local release
contains the same isotope set. This inspection does not prove that no suitable
124/126 calculation exists anywhere; it establishes what the available target
library supplies. Broad searches did not locate a compatible released pair of
density files in this audit.

An additional check of the public
[WIMpy_NREFT WM dispatcher](https://github.com/bradkav/WIMpy_NREFT/blob/main/WIMpy/WM.py)
also finds Xe128,129,130,131,132,134,136, not Xe124/126. This is a check of that
specific implementation, not a claim that no calculation can exist. Ordinary
neutron-transport cross-section files for Xe124/126 would not supply the required
DM density/spin-orbit response matrices.

Needed for each missing isotope:

- Ground-state one-body reduced density matrices in the documented dres format,
  with orbital/core conventions, proton/neutron ordering, state spin and model
  provenance; or an equivalent mutually consistent complete response table.
- For their J=0 ground states, the nonzero density/spin-orbit responses and their
  interference must come from the same wave functions. A Helm M form factor
  alone does not determine Phi-double-prime or its M interference.
- Coverage of the project's 1--700 keV recoil interval, with the q/mass mapping,
  normalization, oscillator length, and interpolation/error prescription stated.
- Number/charge sum rules, positivity of full contractions and independent
  numerical validation before use in the likelihood.

The [dmscatter paper](https://arxiv.org/abs/2209.09187) explicitly treats the
one-body density matrices as external nuclear-structure inputs. Running its
existing response program cannot manufacture the two missing ground-state
wave functions. A fresh nuclear many-body calculation would need an appropriate
Hamiltonian, model space, solver and validation; it is not a missing Python flag.

Until supplied, the new consistent-current backend accepts a point only if
both isotopes are closed under exact and retained NR kinematics. Elastic and
exothermic points fail that gate. The previous explicitly approximate Helm /
odd-Xe response remains available for its restricted current set.

## Missing derivations/implementation, not missing experimental data

1. General unequal-mass tensor/epsilon matching: 82 redundant slot/branch
   records still fail the delta-sensitive leading-jet gate after exact own-line
   V/A Ward reductions. The [Lorentz-to-Galileo dictionary](https://arxiv.org/html/1806.01291v2)
   is a constructive reference, but its conventions and full transition terms
   must be translated and checked against this project's spin matrices. These
   terms are not declared impossible; the verified compiler is unfinished.
   A concrete retained failure is slot158: left=V, right=V, momenta=(k,q),
   epsilon=(0,1,2,3), d8. It represents the regular contraction
   i epsilon(V_chi,V_N,k,q)/Lambda_ref^2 before the common coefficient.
   At delta=350 keV the existing transition-leading test has relative residual
   0.515874. The full amplitude is generated; the elastic-leading map plus the
   current velocity shift misses same-order delta terms. Increasing an optimizer
   budget cannot repair this matching identity.
2. General s dressing, O2, Uvv and Uvcross: the nucleus contains internal nucleon
   momentum. Extra powers cannot be represented by a halo speed moment alone.
   Additional one-body current matrix elements must be derived and implemented.
   Available density matrices may supply their nuclear input for the seven
   supported isotopes; the current response library does not compute them.
3. Exact on-shell quotient: 793 inventory records have a zero/null diagnostic
   without a complete analytic classification. They must not all be counted as
   missing physical directions, or silently fitted as tiny floating residuals.
4. Simultaneous dark-state populations and coupled channels: separate elastic,
   up-scattering and down-scattering calculations do not fix rho1/rho2 or their
   cosmological abundances. An inverse-amplitude relation alone does not add a
   second incident flux. Off-diagonal Majorana and degenerate-state labels also
   need explicit species/channel bookkeeping.

Two-body nuclear currents and arbitrary pole/loop sectors require additional
physics. This finite one-body contact completion does not claim to settle them.
