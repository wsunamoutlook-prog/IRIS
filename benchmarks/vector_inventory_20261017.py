"""Reproducible finite contraction inventory; counts are NOT independent operators."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
from pathlib import Path
import argparse,json
import numpy as np
from dm_discovery.spin_one import contact_generators,chart
from dm_discovery.amplitude_space import ElasticPoint
from dm_discovery.f_nuclear import write,sha
from dm_discovery.search import source_fingerprint
from dm_discovery import EVALUATOR_VERSION

def run(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False);rows=[];matrices=[]
    point=ElasticPoint(m_chi=3,m_target=.939,momentum=.8,cos_theta=.3)
    for i,t in enumerate(contact_generators()):
        M=t.matrix(point,.25).ravel();matrices.append(M)
        rows.append(dict(index=i,operator_dimension=t.operator_dimension,term=t.model_dump(mode='json'),
            norm_at_reference_point=float(np.linalg.norm(M)),nuclear_scoring='unregistered_general_contraction'))
    with (out/'contractions.jsonl').open('w') as f:
        for row in rows:f.write(json.dumps(row)+'\n')
    A=np.column_stack(matrices);norm=np.linalg.norm(A,axis=0);active=norm>1e-10
    singular=np.linalg.svd(A[:,active]/norm[active],compute_uv=False);rank=int(np.sum(singular>1e-9))
    basis=chart(point);scale=np.linalg.norm(basis,axis=0)
    R=np.linalg.solve(basis/scale,A)/scale[:,None]
    errors=np.linalg.norm(basis@R[:,active]-A[:,active],axis=0)/norm[active]
    np.savez_compressed(out/'generic_point_projection.npz',R=R,chart=basis,regular=A)
    summary=dict(status='passed' if rank==36 and errors.max()<1e-10 else 'failed',
        source_hash=source_fingerprint(Path(__file__).resolve().parents[1]),evaluator_version=EVALUATOR_VERSION,
        inference_tier='theory_validation',redundant_contractions=len(rows),generic_rank=rank,
        minimum_singular_value=float(singular[-1]),max_projection_relative_error=float(errors.max()),
        nonzero_at_test_point=int(sum(active)),independent_local_operator_count=None,
        scope='numeric generic-patch identity check; not analytic local-module completeness or nuclear validation',
        projection_point=point.model_dump(),catalog_sha256=sha(out/'contractions.jsonl'))
    write(out/'summary.json',summary);print(json.dumps(summary,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();run(a.output)
