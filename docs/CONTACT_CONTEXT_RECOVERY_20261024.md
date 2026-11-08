# Recover the paired contact campaign after a pre-transport context overflow

Job 7873176 stopped after 13 computed proposals. The expanded_07 request slot
saved adapter_exception before returning an API response. Its exact serialized
context is 300161 bytes, while ClaudeContactProvider rejects above 300000 bytes
before calling its transport. The 100-point wrapper added metadata after the
older context builder's size check. Older histories also repeat large failure
cards and bin summaries that are already available in the latest full bin map.

Repair only the benchmark coordinator. Preserve production source, evaluator,
data/background, matching/unitarity, the 100-point/each-arm-top-five-500 policy,
and 25% forced exploration. Represent historical selections with an explicit
tensor index dictionary, retain all rounds, fitted scores/parameters and typed
failure summaries, and keep the latest full per-bin feedback. Record omitted
duplicate material by hash; do not silently truncate bin arrays. Check bytes
after all metadata is added, before reserving a provider call.

Create a separate continuation directory and preserve the failed run. Verify
all imported journal hashes and round receipts. Demonstrate the saved failure
using an injected fake transport and dummy credential; no network/key required.
Carry all 14 reservation slots forward conservatively; do not retry expanded_07.
Only this independently verified local pre-transport failure is acknowledged
as recoverable. Real auth/transport failures must still pause. Resume from the
next proposal with at most 26 additional calls, then perform the existing
top-five refinement and winner checks. Completed scores are not recalculated
or modified. The failed slot is not counted as a computed physical candidate.

Tests: actual oversized-context reproduction with zero transport calls,
20-round large histories preserving all bin feedback, completed-round import,
no repeat API/DE work, known failure acknowledgement, unknown failure refusal,
global reservation cap, and both original and repaired coordinator regressions.
