"""No-API fixed-point diagnosis; all likelihood inputs remain frozen."""
import json
import os
from pathlib import Path

for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
            "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"
import numpy as np
from scipy.optimize import nnls
from dm_discovery.schemas import digest
from dm_discovery.unified_schema import UnifiedConfig, UnifiedCandidate
from dm_discovery.unified_ledger import WorkLedger
from dm_discovery.unified_evaluator import UnifiedEvaluator, audits
import dm_discovery.lz_ec_measured as module

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
cfg = UnifiedConfig.model_validate_json((ROOT / "configs/unified_live500_freflect20_explore25_parallel8_sol61_20261019.json").read_text())
directory = OUT / "diagnostic_work"
directory.mkdir(exist_ok=True)
e = UnifiedEvaluator(ROOT, cfg, WorkLedger(directory, cfg))
null = e.ensure_null()
e.load_forward()
fixture = json.loads((OUT / "old_cluster/fixtures.json").read_text())[0]
item = UnifiedCandidate.model_validate(fixture["proposal"])
card = item.at(fixture["coordinates"][-1])
tensor, audit, _ = e.forwards[item.family](card)
_, wave = audits(item.family, card, cfg.unitarity)
cap = min(100., audit["reference_selected_count"] * (.5 / wave["largest"]) ** 2)
engine = e.exp.make(tensor, cfg.background)
engine.upper[engine.index["signal_strength"]] = cap
warm = dict(null["evaluation"]["parameters"], signal_strength=min(.8, cap))
fixed = {"Xe124": 1., "neutron_total": 0., "atmospheric_total": 0.}
# The atmospheric subclass fixes its original normalization; record the actual
# fixed set from the production profile before inspecting optimizer coordinates.
real_minimize = module.minimize
report = dict(contract=e.contract, card=card.model_dump(mode="json"),
              signal_upper=cap, null_nll=null["evaluation"]["nll"], runs=[])
settings = {}
terminal = []
def wrapped(fun, z, **kwargs):
    options = dict(kwargs["options"])
    if "ftol" in settings:
        options["ftol"] = settings["ftol"]
    result = real_minimize(fun, z, **dict(kwargs, options=options))
    terminal.append(dict(x=result.x.tolist(), fun=float(result.fun),
                         jac=result.jac.tolist(), success=bool(result.success),
                         message=str(result.message), nfev=int(result.nfev),
                         nit=int(result.nit), ftol=options["ftol"]))
    return result
module.minimize = wrapped

for label, ftol in (("original_1", None), ("original_restart_2", None),
                    ("original_restart_3", None), ("tighter_1e-12", 1e-12),
                    ("tighter_1e-13", 1e-13)):
    settings.clear()
    if ftol is not None:
        settings["ftol"] = ftol
    fit = engine.profile(warm=warm, max_evaluations=5000, tolerance=5e-5)
    free = [i for i, n in enumerate(engine.names) if n not in fit["fixed"]]
    x = np.array([fit["evaluation"]["parameters"][n] for n in engine.names])
    xt = x.copy()
    xt[free] = terminal[-1]["x"]
    end_eval = engine.evaluate(xt)
    row = dict(label=label, fit=fit, terminal=terminal[-1],
               terminal_nll=end_eval["nll"],
               best_terminal_distance=float(np.max(np.abs(x - xt))),
               largest_raw_gradients=sorted(zip(engine.names, fit["evaluation"]["gradient"]),
                                            key=lambda a: abs(a[1]), reverse=True)[:10])
    report["runs"].append(row)
    (OUT / "diagnosis.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(dict(label=label, kkt=fit["kkt"], converged=fit["converged"],
                          nll=fit["evaluation"]["nll"], calls=fit["optimizer_evaluations"],
                          best_terminal_distance=row["best_terminal_distance"],
                          terminal_nll=row["terminal_nll"])), flush=True)
    warm = fit["evaluation"]["parameters"]
