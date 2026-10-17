AImplitude for Dark Matter Search
PRD research-project proposal, 9 October 2026

OPEN IN OVERLEAF
1. Upload AImplitude_PRD_Overleaf.zip as a new project, or copy its source
   files into your existing project without deleting unrelated material.
2. Set Proposal.tex as the main document.
3. Select XeLaTeX (the locally verified engine). The source uses standard
   REVTeX 4.2 and TikZ; shell escape and external image downloads are not needed.
4. Recompile. Both vector figures are included in figures/ and remain editable.

CONTENTS
Proposal.tex          Main, two-column PRD-format technical proposal.
figures/workflow.tex  Seven-stage research-loop vector figure.
figures/information.tex  Information/equivalence vector figure.
AMPLITUDE_FIRST_DM_THEORY_SPACE_PROPOSAL_PRL_v3.bib
                      Existing bibliography filename, deliberately unchanged.
REVISION_NOTES.txt    Scientific changes, remaining work and new bibliography keys.
algebra_verification.txt  Output of the existing 13-check symbolic verifier.
AImplitude_PRD_Project_Proposal.pdf  Verified reading copy.

STATUS
This is a research proposal with required result gates, not a manuscript
claiming completed research. It does not guarantee acceptance by PRD.
No new data fit, full contact-basis certification, high-q nuclear validation,
real-provider AI campaign, or discovery calibration was performed for this edit.
The recorded algebra checks establish identities and normalization only.

LOCAL COMPILATION (from this source directory)
tectonic --only-cached --keep-logs --keep-intermediates --outdir <build-dir> Proposal.tex
The bundled figures and bibliography are required. A multi-file build was used;
the app's single-file compiler was not used to claim project-wide validation.

REPRODUCE THE EXISTING ALGEBRA CHECK (from dm_discovery)
PYTHONPATH=tmp/pdfs/spradlin_review_20261006/deps .venv/bin/python docs/spradlin_outreach/verify_expert_revision.py
This command requires the existing project and cached SymPy dependency, not
just the Overleaf ZIP. The command does not run a search or fit real data.

DATA PROVENANCE
Experimental availability statements explicitly identify the local September
2026 audit. A failed October HEPData web fetch is not proof that no later
release exists. Re-audit actual response/background releases before inference.
Every future numerical result must carry its data hash, evaluator version,
inference tier and support/validation status.
