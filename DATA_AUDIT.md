# Data audit — current audit with dated acquisition history

**Full LZ experimental reproduction: BLOCKED. See Round 5 below for the separate XENON1T approximate fixed-model benchmark.**

The specified [LZ paper](https://arxiv.org/abs/2609.02823) and [v1 supplement](https://arxiv.org/html/2609.02823v1) were retrieved and hashed. The author list identifies the LZ collaboration. The paper links [HEPData 182472 v1](https://doi.org/10.17182/hepdata.182472.v1); the JSON request returned HTTP 403. No error page is stored as data, and no table inventory or archive contents are assumed.

Paper metadata: 2.84 tonne-year; 220 days × 4.71 tonnes; 2023-03-27 through 2024-04-01. Science/prompt/delayed sample counts are 1710/66/55. Observables are S1c and log10(S2c); ROI: S1c 3–600 phd, S2 >645 phd, log10(S2c) 2.75–4.15. The 5.4/269.9 keV values are 50% efficiency crossings, not hard recoil cuts. These are audited metadata, not a reconstructed dataset.

Shared veto efficiencies connect the samples. Earlier LZ analyses overlap these run dates. No likelihood multiplication is authorized by an independence assumption.

The [NIST xenon table](https://physics.nist.gov/cgi-bin/Compositions/stand_alone.pl?ele=Xe) provides atom fractions and atomic masses. Atom fractions are converted to mass fractions. Detector enrichment/depletion is not established; natural xenon is a synthetic-engine assumption.

## Required inputs and consequences

- **HEPData 182472 v1 archive/table inventory**: download_failed_http_403. Blocks: Verify filenames, tables, numbers and release contents.
- **Science + prompt/delayed veto event coordinates**: not_verified_in_release. Blocks: Unbinned 3-sample experimental likelihood.
- **Component background PDFs and shared nuisance/tagging model**: not_verified_in_release. Blocks: Local/global likelihood, nuisance profiling.
- **NR efficiency + tuned NEST 2.4.5 response implementation, selection definitions**: parameters_in_paper_release_not_downloaded. Blocks: Signal distributions and control-sample acceptance.
- **DMFormfactor-v6 one-body density matrices + LZ modifications**: not_acquired. Blocks: O4/O6/O10 and high-q experimental reproduction.
- **Machine-readable recoil spectra / coupling intervals**: not_verified_in_release. Blocks: Independent official numerical benchmark.
- **Official likelihood code and covariance/auxiliary inputs**: availability_unknown. Blocks: official_reproduction tier.

## Scope of available calculations

No figure digitization was performed. No zero-count sideband was invented. No covariance matrix or sideband signal acceptance was inferred from a plotting region. Official background totals alone do not reconstruct event-level PDFs.

All executed searches use a labelled, project-generated synthetic detector and dataset. Synthetic response: 0.7 keV Gaussian resolution, logistic efficiency, 2–30 keV observed bins, 0.05–38 keV true-energy grid. These settings are engineering assumptions and have no status as an LZ response. No approximate LZ recast is currently justified.

`data_manifest.json` records raw file paths, versions, retrieval times and SHA256. `audit-data` verifies local availability and regenerates this audit; it does not silently retry network downloads. Full LZ results remain blocked until payload validation and reproduction tests are implemented.

## Round 2 acquisition update

The browser reaches a Cloudflare human-verification challenge on HEPData.
DOI resolution and the DataCite record API both returned HTTP 404 on 2026-09-13;
these access observations do not establish whether the release is unpublished,
mislinked or temporarily unavailable. The LZ table inventory remains unverified.

The [publisher's WimPyDD archive](https://data.mendeley.com/datasets/rfjb6tkzr8/1)
was retrieved: software 1.6.2, release v1, MIT licence. Its ZIP SHA256 matches
the publisher metadata. It runs in an isolated Python 3.10 environment.
The archived xenon table lacks responses for Xe-124 and Xe-126 (atom fraction
0.00184); the audit outputs null for missing entries and does not form a
complete natural-xenon signal. This archive is not LZ's modified nuclear
response or its detector likelihood. See SECOND_ROUND_REPORT.md and
data/acquisition_round2.json. The production evaluator is unchanged.

## Round 3 current implementation

HEPData still shows a human-verification challenge; no experimental payload
or table inventory was obtained. The earlier production-status statement
belongs to round 2. The current evaluator integrates archived W responses for
explicit pure Xe-129/Xe-131 synthetic targets, with coefficient-normalization,
interference, low-q charge and velocity-integral checks. Natural-xenon archive
completion and LZ high-q reproduction remain blocked. No missing isotope was
filled or renormalized. See docs/DETERMINISTIC_PIPELINE.md and THIRD_ROUND_REPORT.md.

## Round 5 — 2026-09-14

The LZ abstract's actual link is still HEPData 182472 v1. Three bounded official
routes (collaboration publications page, HEPData record, DOI) did not deliver a
payload: record HTTP 403 HTML, DOI HTTP 404 HTML. Access responses are retained
under data/acquisition_round5_network and explicitly labelled non-data. The
record title/authors/version/attachment inventory remain unknown; a failed
request does not establish that a table is absent or that the DOI is wrong.

The [XENON public-data page](https://xenonexperiment.org/public-data/) links the
collaboration's approximate nuclear-recoil likelihood repository. Its original
archive, pinned commit e4632582c5e17187c29f04f8bede7ed09c10c79d, MIT license and
retrieval hashes are saved in data/acquisition_round5_xenon. The XENON1T 1 t-y
subset has a true-to-observed migration matrix including efficiency, 80 binwise
profile-likelihood curves, a supplied 90% Neyman threshold, a 50 GeV SI spectrum
and published limit points. These suffice for the stated approximate fixed
template limit. They do not provide a complete event-level likelihood or a
general shared-nuisance interface for our joint search.

The full ZIP exceeds inspect-release's per-entry limit because it also contains
unrelated XENONnT projection toys. The retained derived_xenon1t_only.zip contains
verbatim selected members, with original/member hashes and exclusions recorded;
it is a local inspection subset, not a second official release. No safety limit
or vendor source was changed. Only a runtime scalar-bound compatibility bridge
was needed for the old reference solver under current SciPy.

The benchmark uses the official template over the complete 0.875–70.125 keV
migration domain, without an extra exposure/efficiency multiplication. Our own
Helm spectrum is compared separately only on 1–38 keV. This is
**approximate_recast**, not full event-level official_reproduction or validation
of our high-energy engine. No XENON/LZ likelihoods were combined. See the fifth
round report and data/acquisition_round5_summary.json for the four analysis gates.
