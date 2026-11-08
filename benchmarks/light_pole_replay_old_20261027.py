"""Replay preserved 0.28.0 angular gate without altering the active evaluator."""
from pathlib import Path
import importlib.util,sys,json,time
from benchmarks.three_spin_pole_checks_20261027 import control
from dm_discovery.pole_partials import resolved_point
from dm_discovery.unitarity_gate import UnitarityPolicy


def main():
    root=Path(__file__).resolve().parents[1];out=root/'benchmarks/light_pole_numerics_20261027'
    source=out/'before/src/dm_discovery/unitarity_gate.py'
    name='dm_discovery._preserved_unitarity_028'
    spec=importlib.util.spec_from_file_location(name,source);module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module;spec.loader.exec_module(module);rows=[]
    for family in ('scalar','fermion','vector'):
        for mass in (1.,.1):
            card=control(family,'P',mass,delta=300.)[0].card();t=time.monotonic()
            try:old=dict(status='resolved',result=module._point(card,family,'proton',.5,module.UnitarityPolicy()))
            except module.GateFailure as exc:old=dict(status=exc.status,failure=exc.feedback)
            old['seconds']=time.monotonic()-t;t=time.monotonic()
            new=resolved_point(card,family,'proton',.5,UnitarityPolicy());new['seconds']=time.monotonic()-t
            rows.append(dict(family=family,mediator_GeV=mass,old=old,new=new))
            print(family,mass,old['status'],new['Jmax'],new['reconstruction'],flush=True)
    assert all(r['old']['status']=='numerical_unresolved' for r in rows)
    target=out/'legacy_replay.json';assert not target.exists()
    target.write_text(json.dumps(dict(status='passed',rows=rows),indent=2)+'\n')


if __name__=='__main__':main()
