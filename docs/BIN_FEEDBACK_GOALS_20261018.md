# Mixed-spin agent: likelihood-bin feedback

Extend the existing unified graph; do not change amplitudes, matching, detector,
observations, backgrounds, auxiliary likelihood, unitarity domain or reward.
Spin 0, 1/2 and 1 are alternative candidates in one history, not simultaneous
components. Use mock only; no real API or cluster submission.

Derive diagnostics from the actual profiled null and candidate predictions:
observed/expected counts, Poisson negative log likelihood including factorials,
signed Poisson-deviance residuals and per-bin q contributions. Preserve all zero
count bins. No arbitrary expected-count floor, Pearson-sigma claim or independent
bin refits. Separate auxiliary contributions (including covariance) from count
bins, and verify sum(q_bins) + q_aux == recorded q to atol 1e-7, rtol 1e-9.
Background re-profiling is included in this difference; it is not pure signal.

Validate the original 17 x 56 grid/hash and C-order flattening for science,
prompt and delayed; AC/MSSI controls retain indexed count bins, without invented
two-dimensional coordinates. Save full precision diagnostics. Give the provider
explicitly rounded full bin maps for the most recent selected candidate,
per-sample totals, largest remaining residuals, gains/losses and auxiliary
changes. Keep earlier summaries and immutable artifact references. Any context
truncation must be explicit; do not imply an artifact path can be read by the LLM.
Leave the score unchanged and explain that residuals are diagnostics, not sigma
or calibrated goodness of fit. Bounded input budget must include this feedback.

First test algebra, zero/low counts, near-equal counts, masks, axis mapping,
auxiliary reconstruction and context retention. Test that changed diagnostics
can change a deterministic mock proposal, without claiming learned reasoning.
Run the full validator before a bounded mixed-spin real-evaluator mock campaign.
Exercise cross-round feedback and pause/resume; independently recompute saved
bin terms; compare fixed-card scores and counts to prior source. Preserve old
results and snapshots. Produce residual/contribution figures from saved arrays
and a report with exact call counts and remaining limitations.
