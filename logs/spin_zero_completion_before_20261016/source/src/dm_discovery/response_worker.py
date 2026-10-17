"""Hash-checked archive subprocess: export numerical W functions and reference probes.
Runs under legacy Python; request is data only, never executable model strings.
"""
import json
from pathlib import Path
import sys
import warnings
import importlib.metadata
import numpy as np


def main():
    request=json.loads(Path(sys.argv[1]).read_text())
    if set(request)!={'target','q_GeV'} or request['target'] not in ('Xe129','Xe131'):
        raise ValueError('Unsupported archive table request')
    q=np.array(request['q_GeV'],float)
    if q.ndim!=1 or not 1<=len(q)<=1024 or not np.all(np.isfinite(q)) or np.any(q<=0) or np.any(q>.1):
        raise ValueError('Invalid momentum domain')
    sys.path.insert(0,str(Path.cwd()))
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter('always')
        import WimPyDD as WD
        index=list(WD.Xe.isotopes).index(request['target'][2:]+'Xe')
        if WD.Xe.itar[index]==0:raise ValueError('Missing response cannot be physical zero')
        tables=[np.asarray(WD.Xe.func_w[index](float(x)))[:3].tolist() for x in q]
        # Independent reference values directly through upstream full EFT routine.
        probes=[];rng=np.random.default_rng(79213)
        for ix in sorted(set([0,len(q)//3,len(q)//2,len(q)-1])):
            for ops in ([1],[4],[6],[10],[11],[4,6],[1,11],[1,4]):
                pn=rng.normal(size=(len(ops),2))
                coeff=np.zeros((18,2))
                for op,(cp,cn) in zip(ops,pn):
                    scale=(.931/.93891875434)**({6:2,10:1,11:1}.get(op,0))
                    coeff[op-1]=scale*np.array([cp+cn,cp-cn])
                probes.append(dict(index=ix,ops=ops,pn=pn.tolist(),
                    amplitude=float(WD.eft_amplitude_squared(coeff,float(q[ix]),WD.Xe,index)),
                    velocity_term=float(WD.eft_amplitude_squared1(coeff,float(q[ix]),WD.Xe,index))))
    result=dict(target=request['target'],q_GeV=q.tolist(),W=tables,
        nuclear_spin=float(WD.Xe.spin[index]),reference_probes=probes,
        source='WimPyDD 1.6.2 publisher archive; legacy shell-model W; NOT LZ 2026',
        archive_momentum_mass_GeV=.931,project_momentum_mass_GeV=.93891875434,
        dependencies={n:importlib.metadata.version(n) for n in ['numpy','scipy','matplotlib']},
        warnings=[dict(category=w.category.__name__,message=str(w.message)) for w in captured])
    Path(sys.argv[2]).write_text(json.dumps(result,allow_nan=False)+'\n')


if __name__=='__main__':main()
