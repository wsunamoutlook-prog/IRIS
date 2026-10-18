"""Evaluate retained cards with whichever source tree PYTHONPATH selects.

This script changes no data. Use the archived 0.18.0 source for --output before,
then current source for --output after. No fit or search is performed here.
"""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import argparse,json
from pathlib import Path
import numpy as np
import dm_discovery
from dm_discovery.search import source_fingerprint
from dm_discovery.scalar_space import ScalarSpace
from dm_discovery.fermion_space import FermionSpace
from dm_discovery.spin_one import VectorSpace
from dm_discovery.scalar_search import ScalarForward
from dm_discovery.vector_search import VectorForward
from dm_discovery.spin_comparison import SharedForward
from dm_discovery.f_nuclear import write

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=False);root=Path(__file__).resolve().parents[1]
    forward=ScalarForward(root);fw={0:forward}
    for spin,cls in ((.5,SharedForward),(1,VectorForward)):
        f=object.__new__(cls);f.__dict__.update(forward.__dict__);fw[spin]=f
    rows=json.loads((root/'benchmarks/three_spin_extension_delivery_final_20261017/amplitudes.json').read_text());results=[]
    for i,row in enumerate(rows):
        spin=row['spin'];card={0:ScalarSpace,.5:FermionSpace,1:VectorSpace}[spin].model_validate(row['candidate'])
        t,au,w=fw[spin](card);np.savez_compressed(a.output/f'card_{i}.npz',coefficients=t.coefficients,weights=w)
        results.append(dict(index=i,spin=spin,branch=row['branch'],source=row['source'],candidate=card.model_dump(mode='json'),forward=au))
        print(spin,row['branch'],au['reference_selected_count'],flush=True)
    write(a.output/'results.json',results)
    write(a.output/'protocol.json',dict(evaluator_version=dm_discovery.EVALUATOR_VERSION,
        source_hash=source_fingerprint(Path(dm_discovery.__file__).resolve().parents[2]),
        source_import=str(dm_discovery.__file__),inference_tier='synthetic_test',dataset_hash=None,
        nuclear_hash=forward.bank.hash,kernel_hash=forward.hash,real_API_calls=0,likelihood_fits=0))

if __name__=='__main__':main()
