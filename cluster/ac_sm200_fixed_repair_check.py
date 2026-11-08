"""Compare fresh controls with the unchanged old numerical reference values."""
import json
from pathlib import Path
from dm_discovery.schemas import digest
from cluster.ac_sm200_validation_repair import check_experiment,NEW_SOURCE


def compare(before,after,old_experiment,new_experiment):
    check_experiment(old_experiment,new_experiment)
    if (before['status']!='passed' or after['status']!='passed' or
            before['experiment_hash']!=digest(old_experiment) or
            after['experiment_hash']!=digest(new_experiment) or after['source_hash']!=NEW_SOURCE):
        raise ValueError('Fixed forward reference or fresh experiment identity differs')
    if len(before['rows'])!=3 or len(after['rows'])!=3:raise ValueError('Three-spin controls required')
    errors=[]
    for a,b in zip(before['rows'],after['rows']):
        if a['family']!=b['family']:raise ValueError('Control family changed')
        for key in ('q','q_bins','q_aux','count','reference_count','partial_wave'):
            error=abs(a[key]-b[key]);limit=1e-5*max(1.,abs(a[key]))
            if not error<=limit:raise ValueError('Fixed numerical control changed: '+key)
            errors.append(dict(family=a['family'],quantity=key,absolute_error=error,limit=limit))
    return dict(status='passed',source_hash=NEW_SOURCE,old_reference_hash=digest(before),
        fresh_controls_hash=digest(after),old_experiment_hash=digest(old_experiment),
        new_experiment_hash=digest(new_experiment),only_metadata_change='profile_policy',
        comparison_tolerance=1e-5,unchanged_reference_values=True,errors=errors)


if __name__=='__main__':
    import argparse
    from dm_discovery.joint_search import immutable
    p=argparse.ArgumentParser()
    for n in ('root','checks','prior'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    read=lambda f:json.loads(f.read_text())
    record=compare(read(a.root/'benchmarks/SM_processes_20261103/fixed_forward/summary.json'),
        read(a.checks/'fixed_forward/summary.json'),read(a.prior/'expected_experiment.json'),
        read(a.root/'expected_experiment.json'))
    immutable(a.checks/'fixed_forward/numerical_repair_comparison.json',record)
