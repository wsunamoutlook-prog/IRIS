# Q-first search: scope and acceptance criteria

Requested change: maximize the existing signed profile-likelihood improvement `q`
among candidates that pass the existing physics/evaluator gates. Complexity and
`reward = q - complexity_weight * structural_cost` remain recorded diagnostics,
not the primary objective. This does not change the likelihood, data, background,
amplitude grammar, parameter bounds, normalization, or unitarity checks.

1. Make `search_metric=q` the explicit default for new unified and joint A/B/C
   runs. Preserve an explicit `reward` option for controlled legacy comparisons.
2. Use the same metric for DE, per-round winners, adaptive proposal allocation,
   retained parent/memory examples and provider instructions. Keep both `best_q`
   and `best_reward` separately, including when they refer to different points.
3. Preserve at least the existing 25% exploration allocation. Scored finite
   results alone are eligible; missing response, numerical failure and physical
   rejection retain their distinct statuses and null scores.
4. Persist the metric and selection protocol in run contracts. Reject resume
   with a different metric/source/config; never silently mix objectives in a
   checkpoint, overwrite old results or reinterpret an old ranking.
5. Verify deliberately conflicting q/reward winners, feedback/parent selection,
   hard-failure exclusion, mock A/B/C execution and checkpoint resume. Run the
   required full validation. No paid API or new experimental search is needed.

The running cluster D campaign is frozen and will not be changed, stopped or
restarted by this work. Local changes apply to subsequent runs only. Within a
fixed structure, q and reward have the same parameter ordering only when its
evaluated complexity cost is constant. Exact-zero coefficient/cancellation
changes can violate that condition. Existing q and reward rankings remain valid
as historical records, with their original budgets and source hashes.

Higher q is a better in-sample conditional fit. It is not itself a calibrated
discovery significance or a complexity-adjusted model preference. Keep
`global_pvalue=null` without calibration of the actual search policy.
