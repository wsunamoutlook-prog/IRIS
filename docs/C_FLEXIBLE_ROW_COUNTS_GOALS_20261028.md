# C proposal transport: flexible block sizes

## Authorized scope

The user explicitly permits 26 or 27 points in a block instead of exactly 25.
The block size is a serialization convenience, not a physical constraint. A
returns one seed point and uses DE; C explicitly returns 750 agent points, so
C is much more exposed to counting/serialization failures. A also had seven
invalid proposals in its completed 100-call run; it was not error-free.

## Rules before implementation

- Retain the 30-block envelope but make 25 rows per block a target, not a gate.
  Concatenate blocks in numeric key order; label their actual rows consecutively.
- Accept 750--1500 explicit rows in total. Validate every supplied row, including
  rows that will not be evaluated. Invalid numeric indices, parameter bounds,
  duplicate parameter points, stale context and malformed structures still fail.
- With exactly 750 rows, preserve the proposal unchanged. With more, retain
  raw point a0 and endpoints of declared within-batch comparison hypotheses,
  then sample the other points without replacement using a context-derived
  deterministic seed. Selection is before any likelihood/physics evaluation;
  it never consults q, reward, history scores or best-fit results. The selection
  seed uses only the transport version, round and campaign seed.
- Evaluate exactly 750 agent points plus the existing 250 broad exploration
  points. Never manufacture missing agent points, interpolate proposals, or
  reinterpret extra proposals as additional physical budget. Total underflow
  remains explicit and distinct from a physical exclusion.
- Save the original wire response, per-block counts, selection method/seed,
  selected/unselected raw indices and label mapping. Remap comparison endpoints
  so feedback refers to the actual evaluated points. Preserve history references.
- Keep all data, backgrounds, unitarity gates, evaluator version, matched
  structures, A100/C1000 allocations and 100 proposal-call limits unchanged.
  Preserve the distinction between format errors, missing response and physical
  exclusion. No paid retries and no re-scoring historical failed slots.

## Validation and continuation

Test unequal block sizes totaling 750, actual 759-row failure replay, 900 rows,
malformed extra rows, comparison endpoint preservation, deterministic selection,
1000-point graph accounting and resume. Run the transport suite locally and on
the cluster without API calls. Existing full physics validation can be reused
only if its complete source fingerprint is unchanged.

Request the running C job to stop at its next round boundary. Fork its closed
checkpoint into a new versioned output; preserve reservations, points, memory
and original results, including previous transport failures. A remains complete
and is not restarted. Verify the continuation, then resume C within the original
total budget. Report verified deployment and live acceptance separately.
