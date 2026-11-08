# A/C Sonnet 5.5 cluster campaign — 2026-10-28

The user replaces the blocked GPT-6.1 Sol run with Claude Sonnet 5.5 and explicitly raises C to 1000 parameter attempts per structure. Preserve the prepared shared structural schedule, cold-start arm-local feedback, amplitude-first grammar, frozen data/background/halo/nuclear response, and hard unitarity gate.

## Fixed budget and interpretation

- A: 100 proposals, 100 parameter attempts each; one agent seed plus DE, maximum 10,000 points.
- C: 100 proposals, 1000 parameter attempts each; 750 explicitly specified agent points plus 250 independent broad points, no DE, maximum 100,000 points.
- Each arm has at most 100 generation requests (200 total). One request supplies each structure's full point batch; there is no intra-batch feedback. Feedback arrives after its evaluated batch. Do not silently turn 100 structures into 1000 API requests.
- C uses lossless base-row/index-value overrides, not interpolation, code execution, or a fabricated expansion of a small set of agent points. Increase the bounded proposal/parser capacity and test the full 750-row, 52-direction case.
- Dispatch those same 1000 points in ten chunks of 100 through the persistent worker pool. There are still 8 workers, one proposal call and one feedback update for the structure. This bounds open pipes below the cluster's default 1024 descriptor limit and avoids charging a full 1000-point queue delay to a point timeout. It does not generate or alter points between chunks.
- Output limits: A 8192 tokens; C 65536 tokens, high effort. Exact official model `claude-sonnet-5-5`; no model or credential fallback. Use the previously configured `/users/wsun47/.anthropic_env`. Never display/copy credentials into artifacts.
- Use streaming Messages transport for long outputs, with final text and cumulative usage retained, thinking discarded, explicit end-of-message required, and no implicit retries. Unknown/incomplete network outcomes stop dispatch for inspection. Input context remains bounded at 300,000 bytes; final wire response at 2 MiB and expanded point JSON at 16 MiB.
- A/C each request 8 CPUs, 32 GB, 72 hours. Checkpoint at round boundaries and preserve point journals. A wall-time cutoff is not evidence that all 100 structures completed; report actual usage.
- C has ten times A's physical-point budget. Compare best q, q_bins/q_aux, scored and attempted points, API usage and elapsed time. This is not an equal-budget superiority test. Their matched structure lists remain score-independent; the adaptive production scheduler is separate.

## Changes and gates

1. Preserve the unused OpenAI deployment and all historical results. Add a separate Sonnet provider/driver/Slurm submission directory.
2. Expand only C's unified three-spin batch envelope to 1000 and bounded expanded JSON capacity to handle 750 explicit points. Do not change physics or historical protocol defaults.
3. Test exact model selection, compact round trips, large vector batch through the real graph, 1000-point counts and 25% broad quota, resume without new reservations, malformed output and unknown network outcomes.
4. Run full current-source validation. Regenerate source-bound matching/pole certificates and fixed numerical controls; verify the same experiment hash on Linux.
5. Do an official read-only model access check; submit only after it succeeds and all offline gates pass. All real generation requests count toward the stated caps, including known failed/truncated output. Unknown outcomes are not automatically retried.
6. Confirm Slurm IDs and real proposal/physics status before reporting that search has started. Remain `approximate_recast` with `global_pvalue=null`.

Official model documentation: https://platform.claude.com/docs/en/models/sonnet-5-5/overview

This supersedes the provider and equal-point-budget portions of AC_CLUSTER100_SOL61_GOALS_20261028.md; the shared structure and frozen experimental contract remain applicable.

## Transport correction after live startup

The live A responses exhausted 8192 output tokens; A's cap is now 32768. C remains at 65536 and 1000 parameter points. Both receive an explicit output-count explanation. Retain only final JSON text (including malformed/truncated final text), never thinking, with bounded parsing diagnostics. A format failure requests a round-boundary pause for inspection instead of repeatedly spending calls without diagnostic evidence. Physical/numerical failures retain their prior handling.

Resume by copying closed, fully accounted checkpoints into a separately recorded transport continuation; preserve original directories, every charged call, parameter attempt, memory entry and remaining budget. Only the provider/driver hashes and output token cap may differ. Do not relabel the failed startup calls as free tests. Let C finish its already valid 1000-point third batch before its dependent continuation begins. Scientific inputs, q, matched structures and hard unitarity are unchanged.
