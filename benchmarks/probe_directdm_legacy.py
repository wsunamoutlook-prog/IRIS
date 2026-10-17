"""Repeat the published three-flavour API in an isolated compatible environment."""
import json
import warnings
import importlib.metadata
from pathlib import Path

with warnings.catch_warnings(record=True) as warnings_seen:
    warnings.simplefilter('always')
    import directdm
    rows=[]
    for up,down in [(1e-6,1e-6),(1e-6,0.),(0.,1e-6)]:
        output=directdm.WC_3f({'C61u':up,'C61d':down},DM_type='D').cNR(100,.05)
        expected=[2*up+down,up+2*down]
        actual=[float(output['cNR1p']),float(output['cNR1n'])]
        rows.append(dict(up=up,down=down,expected=expected,actual=actual,
            max_absolute_error=max(abs(a-b) for a,b in zip(actual,expected)),
            passed=all(abs(a-b)<1e-15 for a,b in zip(actual,expected))))
numerical_warnings=[w for w in warnings_seen if w.category.__name__ not in ('UserWarning','DeprecationWarning')]
result=dict(status='limited_vector_charge_probe_passed' if all(r['passed'] for r in rows) and not numerical_warnings else 'unvalidated',
    cases=rows,warnings=[dict(category=w.category.__name__,message=str(w.message)) for w in warnings_seen],
    versions={n:importlib.metadata.version(n) for n in ['directdm','numpy','scipy','setuptools']},
    scope='Only tree vector-charge coefficients in WC_3f at mchi=100 GeV and q=0.05 GeV; not arbitrary matching or LZ inference')
out=Path(__file__).with_name('directdm_legacy_probe.json')
if out.exists():raise FileExistsError(out)
out.write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
