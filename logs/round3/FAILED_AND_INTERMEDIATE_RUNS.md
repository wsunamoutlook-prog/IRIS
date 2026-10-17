# Third-round intermediate runs

Historical attempts and manifests are untouched. Use THIRD_ROUND_REPORT.md for final validated runs.

- `20260913T215729Z-7ca6f485`: preflight cache-lock collision; no attempts or run manifest. Original evidence: scan_xe129.log. Bounded shared-cache waiting was added and tested.
- `20260913T215729Z-451e2a57`: 15 completed candidates on the pre-cache-fix source; preserved source snapshot.
- `20260913T215958Z-bb8cc9c6`, `20260913T215958Z-e76f90e7`: 15 completed candidates each on intermediate source; preserved snapshots.
- `20260913T215958Z-9e309ccc`: 10 completed / 5 numerical failures. A negative archived response at one parameter point originally aborted its candidate. The final implementation logs and rejects those individual points; it never clips the response or assigns zero signal. Final results are in a new run.
- Earlier calibrations and standalone evaluations remain under their own timestamped directories and source manifests. They are not included in the final-run counters.
- Initial regression test mismatch was only an obsolete error-message expectation after expanding backend support; the assertion still verifies that Helm rejects spin responses. Both the original error and later passing logs are retained.
