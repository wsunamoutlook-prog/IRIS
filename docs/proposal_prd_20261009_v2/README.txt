AImplitude for Dark Matter Search — PRD project proposal v2
9 October 2026

Upload AImplitude_PRD_Overleaf_v2.zip into Overleaf and select Proposal.tex
as the main file. Use XeLaTeX. The two vector figures are bundled.
coverage.tex and highenergy.tex are required sections, not standalone documents.
Bibliography filename is unchanged: AMPLITUDE_FIRST_DM_THEORY_SPACE_PROPOSAL_PRL_v3.bib

This revision expands the proposed F grammar and adds shared-parameter high-energy
observables. It does not claim that the proposed broad compiler, full coverage
certificates, collider simulation, or joint fit have been implemented.
The old proposal and production physics code are preserved.

The data_audit folder outside the Overleaf archive contains the downloaded
public release products and read-only schema auditor. No downloaded code was run.
The compact DATA_AUDIT.txt and release_audit.json are included in the archive.

Build from this source folder:
tectonic --only-cached --keep-logs --keep-intermediates --outdir <build-dir> Proposal.tex

Reproduce the release schema audit from dm_discovery:
.venv/bin/python docs/proposal_prd_20261009_v2/data_audit/verify_release.py
This checks schemas and covariance, not a physical likelihood or a fitted limit.
