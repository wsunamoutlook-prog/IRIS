"""Audit installed DirectDM; preserve warnings, never silently approve backend."""
import importlib.metadata
import json
from pathlib import Path
import warnings
from datetime import datetime, timezone

result={"backend":"DirectDM","version":importlib.metadata.version("directdm"),
        "source":"https://github.com/DirectDM/directdm-py","license":"MIT",
        "scope":"Three-flavor Dirac vector-current README-style probe; not LZ likelihood",
        "time":datetime.now(timezone.utc).isoformat()}
try:
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always")
        import directdm
        out=directdm.WC_3f({'C61u':1e-6,'C61d':1e-6},DM_type='D').cNR(100,.05)
    result["outputs"]={k:float(v) for k,v in out.items()}
    result["warnings"]=[{"category":w.category.__name__,"message":str(w.message)} for w in captured]
    result["expected_vector_charge_c1p_c1n"]=[3e-6,3e-6]
    result["c1_matches_vector_charge"]=abs(float(out['cNR1p'])-3e-6)<1e-15 and abs(float(out['cNR1n'])-3e-6)<1e-15
    result["status"]="unvalidated_due_to_ODE_warning" if any(w.category.__name__=='ODEintWarning' for w in captured) else "limited_probe_only"
except Exception as e:
    result.update(status="failed",error=repr(e))
Path(__file__).with_name("directdm_probe.json").write_text(json.dumps(result,indent=2)+"\n")
print(json.dumps(result,indent=2))
