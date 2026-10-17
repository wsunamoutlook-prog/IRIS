# Preserved failed development runs

The following initial v0.1.0 runs completed their parameter search but failed
when serializing a NumPy integer in the toy summary:

- 20260913T203018Z-a23aa40e: 9 attempts, 6 completed fits, 3 unsupported, 473 parameter evaluations.
- 20260913T203020Z-f2214aa8: 9 attempts, 6 completed fits, 3 unsupported, 480 parameter evaluations.

Their attempt artifacts and manifests are preserved, not hand-edited. The
old manifest `completed_budgeted_run` status was written too early and must
not be interpreted as a successful end-to-end run. Their full traceback logs
are `smoke_run.log` and `injection_run.log`. No final toy/report artifact was
successfully delivered by these runs.

Fixed NumPy scalar conversion, added a JSON-serialization regression check,
and changed the lifecycle to complete only after report generation. Disabled
automatic external LangSmith tracing. Evaluator label bumped to 0.1.1 and
source fingerprint changed, invalidating old resume/cache compatibility.
Fresh full runs are required and are listed in FIRST_ROUND_REPORT.md.
