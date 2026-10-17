AImplitude for Dark Matter Search -- paper draft, 14 October 2026

OVERLEAF
Upload the accompanying ZIP. Set Proposal.tex as the main document.
Use pdfLaTeX (or XeLaTeX) with BibTeX. All figures and their editable sources
are included. The workflow is native TikZ and is compiled within the paper.
The other two figures are included as vector PDFs; rebuilding them does not
require access to the main project.

The bibliography filename is deliberately unchanged:
AMPLITUDE_FIRST_DM_THEORY_SPACE_PROPOSAL_PRL_v3.bib
Six new entries are already appended in this package. BIB_ADDITIONS.bib
contains just those entries for use in another existing Overleaf project.
New keys: CosmoAgentDraft, StornPrice, GrossVitells, Dmscatter, LZCharge, LZXe124.
Do not load both bibliography files, which would duplicate those entries.

BUILD
The local PDF was compiled with Tectonic using cached TeX dependencies:
  tectonic --keep-logs Proposal.tex
An ordinary TeX installation can use:
  pdflatex Proposal
  bibtex Proposal
  pdflatex Proposal
  pdflatex Proposal

OPTIONAL FIGURE REGENERATION AND TRANSCRIPTION CHECK
  python make_figures.py
  python make_amplitude_catalogue.py
  python make_explicit_amplitudes.py
  python check_paper.py
make_figures.py needs NumPy and Matplotlib. check_paper.py uses the standard
library only. These commands read the bundled evidence; they do not fit data.
figures/workflow_standalone.tex builds the separate workflow illustration.

PACKAGE CONTENTS
Proposal.tex: main manuscript, PRD two-column REVTeX format.
appendices.tex: explicit basis, exact elastic AA coordinates, loop example,
               parameter ownership, reproducibility and catalogue parameters.
amplitude_catalogue.tex: complete 18-row catalogue of the reported campaign.
amplitude_parameters.tex: best retained parameters for those 18 rows.
explicit_amplitudes.tex: four full amplitudes with numerical proton/neutron F
                         and all spinor bilinears expanded (Table VIII).
make_explicit_amplitudes.py: regenerates Table VIII from archived coefficients.
make_amplitude_catalogue.py: regenerates both tables from bundled snapshots.
figures/: all included artwork, PDFs, PNG previews and editable sources.
evidence/: raw result exports, spectra, proposal cards, hashes and catalogues.
evidence/catalogue_records/: immutable source snapshots for all 18 rows.
evidence/amplitude_catalogue.json: full-precision coefficients and expressions.
evidence/full_evaluation_ledger.json: all 35 full candidate evaluations.
evidence/DE_trial_ledger.json: all 684 objective calls, including unscored calls.
REVISION_NOTES_ZH.txt: substantive changes and remaining pre-submission work.

SCOPE
This is a manuscript draft based on the existing bounded assistant-guided
campaign. It is not a new likelihood analysis or a new search, and is not a
completed benchmark of autonomous LLM performance. The data and physics
evaluator were not changed while writing it. All results retain the
approximate_recast inference tier. No discovery p-value is assigned.

The author list is intentionally unset; insert the agreed authors and
affiliations before circulation/submission. The user-supplied CosmoAgent
manuscript is cited as unpublished, without inventing an arXiv identifier.
The original pasted proposal and historical project documents are preserved.

LATEST ADDITION
Appendix F and Table VIII give four complete fitted amplitudes (C1, R3b,
R3c, R1c). All eight nonzero coefficient pairs are explicit; remaining F
components vanish. Uses the recorded common nucleon mass 0.93891875434 GeV.
No new search, fit, or bibliography additions in this revision.
