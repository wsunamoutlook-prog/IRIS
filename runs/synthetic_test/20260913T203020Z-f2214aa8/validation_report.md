# Validation

Engineering: passed. 49 passed, 0 failed, 0 skipped.

Official numerical reproduction: **blocked**, not counted as a passing or skipped test.

Test tolerances are declared in tests before execution. Exact spinor traces and independent velocity quadrature are tested. DirectDM is separately probed in benchmarks/directdm_probe.json; its ODE warning prevents accepting it as a general validated backend.

Unsupported: O4/O6/O10 nuclear responses, high-energy LZ reproduction, general UV grammar, LLM-guided comparison.
