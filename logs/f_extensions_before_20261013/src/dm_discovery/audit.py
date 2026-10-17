import hashlib
import json
from pathlib import Path
from datetime import datetime, timezone
from .storage import write_json
from .schemas import digest

SOURCES = {
 "lz_abs_v1.html":("https://arxiv.org/abs/2609.02823","2609.02823v1","paper_metadata"),
 "lz_paper_v1.html":("https://arxiv.org/html/2609.02823v1","2609.02823v1","paper_and_supplement"),
 "nist_xenon.html":("https://physics.nist.gov/cgi-bin/Compositions/stand_alone.pl?ele=Xe","accessed 2026-09-13","isotope_table"),
 "software/WimPyDD_1.6.2.zip":("https://data.mendeley.com/public-files/datasets/rfjb6tkzr8/files/189afd5c-c922-481a-b9ee-07bcd313052e/file_downloaded","software 1.6.2 / release v1","software_archive"),
 "software/mendeley_file_metadata.json":("https://data.mendeley.com/public-api/datasets/rfjb6tkzr8/files?folder_id=root&version=1","release v1","software_publisher_metadata")}

MISSING = [
 {"item":"HEPData 182472 v1 archive/table inventory", "status":"download_failed_http_403", "blocks":"Verify filenames, tables, numbers and release contents"},
 {"item":"Science + prompt/delayed veto event coordinates", "status":"not_verified_in_release", "blocks":"Unbinned 3-sample experimental likelihood"},
 {"item":"Component background PDFs and shared nuisance/tagging model", "status":"not_verified_in_release", "blocks":"Local/global likelihood, nuisance profiling"},
 {"item":"NR efficiency + tuned NEST 2.4.5 response implementation, selection definitions", "status":"parameters_in_paper_release_not_downloaded", "blocks":"Signal distributions and control-sample acceptance"},
 {"item":"DMFormfactor-v6 one-body density matrices + LZ modifications", "status":"not_acquired", "blocks":"O4/O6/O10 and high-q experimental reproduction"},
 {"item":"Machine-readable recoil spectra / coupling intervals", "status":"not_verified_in_release", "blocks":"Independent official numerical benchmark"},
 {"item":"Official likelihood code and covariance/auxiliary inputs", "status":"availability_unknown", "blocks":"official_reproduction tier"}]


def audit(root):
    root=Path(root)
    records=[]
    for name,(url,version,kind) in SOURCES.items():
        p=root/"data"/"raw"/name
        if p.exists():
            content=p.read_bytes()
            records.append(dict(url=url,version=version,kind=kind,filename=str(p.relative_to(root)),
                sha256=hashlib.sha256(content).hexdigest(),bytes=len(content),status="downloaded",
                retrieved_at=datetime.fromtimestamp(p.stat().st_mtime,timezone.utc).isoformat(),
                role="software_not_event_dataset" if kind.startswith('software') else "source_document_not_event_dataset"))
        else:
            records.append(dict(url=url,version=version,kind=kind,filename=None,sha256=None,status="missing"))
    records.append(dict(url="https://www.hepdata.net/record/182472?format=json",version="v1",
        discovered_from="https://arxiv.org/abs/2609.02823",doi="10.17182/hepdata.182472.v1",
        status="http_403",filename=None,sha256=None,retrieval_date="2026-09-13",
        title_match="paper linked record ID verified; payload title/author/table inventory unavailable"))
    manifest=dict(schema_version=1,audit_time=datetime.now(timezone.utc).isoformat(),sources=records,
        missing=MISSING,experimental_inference="blocked",inference_tier=None,
        verified_metadata=dict(paper="2609.02823v1",collaboration="LZ",submission_date="2026-09-02",
          exposure_tonne_year=2.84,live_days=220,fiducial_tonnes=4.71,run_dates=["2023-03-27","2024-04-01"],
          observations={"science":1710,"prompt_veto":66,"delayed_veto":55},
          variables=["S1c [phd]","log10(S2c/phd)"],S1c_range_phd=[3,600],S2_min_phd=645,
          log10_S2c_range=[2.75,4.15],nr_efficiency_half_crossings_keV=[5.4,269.9],
          origin="official paper Table 1, Tables S1/S2, Data Analysis and Fig S2; metadata only, no fit input",
          overlap="2023-2024 data overlap the earlier low-energy LZ analysis; do not multiply likelihoods"))
    manifest["audit_hash"]=digest({"sources":records,"missing":MISSING})
    supplement=root/'data/acquisition_round2.json'
    if supplement.exists():
        manifest['acquisition_round2']=json.loads(supplement.read_text())
        manifest['audit_hash']=digest({'sources':records,'missing':MISSING,'acquisition_round2':manifest['acquisition_round2']})
    round3=root/'data/acquisition_round3.json'
    if round3.exists():
        manifest['acquisition_round3']=json.loads(round3.read_text())
        manifest['audit_hash']=digest({k:v for k,v in manifest.items() if k not in ('audit_hash','audit_time')})
    round5=root/'data/acquisition_round5_summary.json'
    if round5.exists():
        manifest['acquisition_round5']=json.loads(round5.read_text())
        manifest['experimental_inference']='LZ_full_reproduction_blocked'
        manifest['audit_hash']=digest({k:v for k,v in manifest.items() if k not in ('audit_hash','audit_time')})
    write_json(root/"data_manifest.json",manifest)
    md="""# Data audit — current audit with dated acquisition history

**Full LZ experimental reproduction: BLOCKED. See Round 5 below for the separate XENON1T approximate fixed-model benchmark.**

The specified [LZ paper](https://arxiv.org/abs/2609.02823) and [v1 supplement](https://arxiv.org/html/2609.02823v1) were retrieved and hashed. The author list identifies the LZ collaboration. The paper links [HEPData 182472 v1](https://doi.org/10.17182/hepdata.182472.v1); the JSON request returned HTTP 403. No error page is stored as data, and no table inventory or archive contents are assumed.

Paper metadata: 2.84 tonne-year; 220 days × 4.71 tonnes; 2023-03-27 through 2024-04-01. Science/prompt/delayed sample counts are 1710/66/55. Observables are S1c and log10(S2c); ROI: S1c 3–600 phd, S2 >645 phd, log10(S2c) 2.75–4.15. The 5.4/269.9 keV values are 50% efficiency crossings, not hard recoil cuts. These are audited metadata, not a reconstructed dataset.

Shared veto efficiencies connect the samples. Earlier LZ analyses overlap these run dates. No likelihood multiplication is authorized by an independence assumption.

The [NIST xenon table](https://physics.nist.gov/cgi-bin/Compositions/stand_alone.pl?ele=Xe) provides atom fractions and atomic masses. Atom fractions are converted to mass fractions. Detector enrichment/depletion is not established; natural xenon is a synthetic-engine assumption.

## Required inputs and consequences

"""
    for item in MISSING:
        md+=f"- **{item['item']}**: {item['status']}. Blocks: {item['blocks']}.\n"
    md+="""
## Scope of available calculations

No figure digitization was performed. No zero-count sideband was invented. No covariance matrix or sideband signal acceptance was inferred from a plotting region. Official background totals alone do not reconstruct event-level PDFs.

All executed searches use a labelled, project-generated synthetic detector and dataset. Synthetic response: 0.7 keV Gaussian resolution, logistic efficiency, 2–30 keV observed bins, 0.05–38 keV true-energy grid. These settings are engineering assumptions and have no status as an LZ response. No approximate LZ recast is currently justified.

`data_manifest.json` records raw file paths, versions, retrieval times and SHA256. `audit-data` verifies local availability and regenerates this audit; it does not silently retry network downloads. Full LZ results remain blocked until payload validation and reproduction tests are implemented.
"""
    if supplement.exists():
        md+='''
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
'''
    if round3.exists():
        md+="""
## Round 3 current implementation

HEPData still shows a human-verification challenge; no experimental payload
or table inventory was obtained. The earlier production-status statement
belongs to round 2. The current evaluator integrates archived W responses for
explicit pure Xe-129/Xe-131 synthetic targets, with coefficient-normalization,
interference, low-q charge and velocity-integral checks. Natural-xenon archive
completion and LZ high-q reproduction remain blocked. No missing isotope was
filled or renormalized. See docs/DETERMINISTIC_PIPELINE.md and THIRD_ROUND_REPORT.md.
"""
    if round5.exists():
        md+='''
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
'''
    (root/"DATA_AUDIT.md").write_text(md)
    return manifest
