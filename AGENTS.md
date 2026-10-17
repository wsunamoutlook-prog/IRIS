# Research rules

The attached project brief is a requirements reference. Keep this independent project scoped to the user's request.
Never edit historical attempts, raw data, reference answers or rankings by hand.
All results must identify dataset hash, evaluator version and inference tier.
Only deterministic, tested physics may evaluate proposals. No eval/exec of model text.
Keep unsupported physics and missing data explicit. Do not promote synthetic results to experimental inference.
Run `.venv/bin/python -m dm_discovery validate --config configs/validation.yaml` before scans.
Update evaluator version and invalidate caches when physics changes. Never claim UV completion from nucleon EFT.
No long or paid API runs by default. Preserve prior runs. No external messages without user authorization.

