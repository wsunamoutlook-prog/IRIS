# LZ high-energy event: public data release check

Checked 2026-09-17, 18:52–18:53 UTC. This is an access audit, not a physics result; inference tier is not applicable. No model fitting, significance calculation, or production physics change was performed.

## Finding

The collaboration's arXiv abstract explicitly advertises a data release at `10.17182/hepdata.182472.v1`. The event is reported as 248 ± 23 (stat) ± 23 (sys) keV, rather than 246 keV. The paper and supplemental material are public. The paper says its data release includes model results, confidence intervals, and best-fit NEST parameters; these statements do not demonstrate that a complete event-level likelihood is provided.

The advertised release was not anonymously retrievable in this check. The record redirected to a login URL; that destination returned a Cloudflare challenge (403). Both the versioned and unversioned DOI returned a DOI Not Found page (404), and both corresponding public DataCite API queries returned 404. A 403 by itself is not evidence of nonpublication.

An older LZ release, HEPData 155182, was checked as a control: its JSON record and its versioned DataCite metadata both returned 200. This shows that the entire HEPData/DataCite service was not inaccessible from this environment.

The combined evidence is consistent with an announced/reserved release that is not yet publicly accessible or activated. It does not prove the internal publication state, rule out an incorrect link, or establish the contents of an inaccessible package. No complete new data package was obtained.

## Sources and retained evidence

- Paper landing page: https://arxiv.org/abs/2609.02823
- Paper and supplemental material: https://arxiv.org/html/2609.02823v1
- Advertised release: https://doi.org/10.17182/hepdata.182472.v1
- Record: https://www.hepdata.net/record/182472
- Public metadata: https://api.datacite.org/dois/10.17182/hepdata.182472.v1
- Older public control: https://www.hepdata.net/record/155182?format=json
- Older public metadata control: https://api.datacite.org/dois/10.17182/hepdata.155182.v1

`manifest.json` in this directory contains request times, HTTP codes, redirects, file sizes and SHA-256 hashes for the initial checks. Raw responses are retained alongside it. The control and unversioned checks are retained in `../lz_release_check_20260917T185319Z/manifest.json` and its adjacent response files.

The LZ publications page was readable through the web retrieval tool but returned 403 through the direct request client. Its absence of a new listing is therefore not used to establish release status. Web search failures likewise are not evidence that no dataset exists.

Project status should remain: **data release cited in the paper; public retrieval not achieved; package contents and likelihood completeness unverified**. Historical reports and physics artifacts were not overwritten.
