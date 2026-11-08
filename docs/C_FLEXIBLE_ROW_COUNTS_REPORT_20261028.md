# C transport count repair

## Finding

A's completed run had 100 proposal calls and 93 proposals entering evaluation;
it had seven invalid proposals. A asks the model for one seed and gives the
remaining parameter exploration to DE. C instead asks for 750 explicit agent
points and adds 250 broad exploration points. Requiring all 30 serialization
blocks to contain exactly 25 rows made C unnecessarily brittle.

The unmodified round-8 wire response has 759 rows (some blocks contain 26/27).
The new total-count gate accepts it. Full decoding still rejects it because
degree-zero structures have nonzero derivative coefficients in base_row.
This second issue was hidden by the old count gate. No coefficients were
silently zeroed and no historical failed round was retroactively scored.

## Implemented

- `cluster/joint_sonnet.py`: flexible block lengths, 750--1500 raw rows, explicit
  validation of every row. Exactly 750 rows pass unchanged. Oversupply is
  sampled to 750 before evaluation, retaining a0 and declared paired-probe
  endpoints. Selection uses only a predeclared seed, version and round.
- Receipts preserve original raw output, block counts, selected/unselected raw
  indices and label mapping. Relationships are remapped to evaluated labels.
  No likelihood look-ahead, invented points, hidden retries or extra budget.
- The prompt includes a coordinate guide separating proton0/neutron0 from
  proton1/neutron1 and marking degree-zero derivatives as required zeros.
- `cluster/ac_sonnet_transport_resume.py`: checks actual checkpoint state at a
  clean boundary. An inherited stale blocked summary cannot prevent a valid
  continuation; actual provider failures and unfinished work still block it.
- Prior runs remain immutable. A remains completed. C retains its 100-call,
  100000-point cap and 750+250 allocation. Its original data, background,
  unitary gate and matched structural schedule remain unchanged.

## Verification

Local: 25 tests passed in 60.75 s, plus one real boundary-exception/resume test
passed in 5.24 s. An initial sandbox run could not start multiprocessing workers
(`PermissionError`); the same tests passed with worker creation permitted.

Tests cover unequal blocks totaling 750, 759/810/900/1500 raw rows, bounds,
malformed and duplicate extra rows, underflow/oversupply limits, deterministic
selection independent of scores, preserved hypothesis endpoints, a complete
1000-point mock graph, and continuation without duplicated reservations.

Core source fingerprint remains
`a12be98b3ad331a21a8f2e4e2175f4aaacbb5f183385ef6d2d6419f06e7e66ba`.
The existing full physics validation matches this fingerprint. This transport
change provides no new physical validation or significance claim.

Evidence: `benchmarks/AC_sonnet55_20261028/transport6_evidence/`.
Inference tier remains `approximate_recast`; `global_pvalue=null`.

## Deployment

Isolated source: `project_transport6`; old source: `project_transport5`.
Current C job 8065271 was sent USR1 to finish its current round before pausing.
Cluster test job 8067084 has no API calls. Production continuation is gated on
these tests and on a clean parent checkpoint; its final status is recorded in
the deployment evidence and the status update below.

### Verified deployment, 2026-10-28 16:45:56 EDT

Cluster: **26 tests passed in 106.30 s**, zero API calls; manifest verification
checked 3467 files and the unchanged core fingerprint.

Continuation **8067115** is PENDING (Dependency), 8 CPUs, 72 hours, waiting for
parent **8065271** to finish its current round. It will copy the closed parent
checkpoint into `run_C_transport6`, retaining every reservation, result and
memory record. The copy is guarded against unresolved work and actual provider
failures. It has not yet started a real proposal with the new transport.

At the snapshot the parent had 9 reserved API calls, 8 completed proposal slots,
2100 reserved parameter attempts and 2096 completed parameter attempts. Best
completed C q remains 8.227787457346722; the count repair has produced no new
physics scores. A was not rerun. The new job inherits the **total** 100-call and
100000-point caps; it does not get a fresh budget. Input hashes and historical
outputs are preserved. Production API acceptance of the revised prompt remains
to be observed after the boundary continuation.
