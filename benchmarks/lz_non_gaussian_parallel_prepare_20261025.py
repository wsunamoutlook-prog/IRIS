"""Four local workers; same validated integrals, resumable energy chunks."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import argparse,hashlib,json
import numpy as np
import lz_non_gaussian_fixed_20261025 as fixed
from lz_eft2024_non_gaussian import EFTLatentResponse
from dm_discovery.schemas import digest

def job(args):
 kind,energy,x,y,kwargs,directory,key,index=args
 directory=Path(directory);p=directory/f'{key}_{index:03d}.npy'
 r=EFTLatentResponse()
 identity=dict(response_hash=r.sha256,kind=kind,energy=energy.tolist(),x=x.tolist(),y=y.tolist(),kwargs=kwargs)
 if p.exists():
  m=json.loads(p.with_suffix('.json').read_text())
  if m['identity']!=identity or m['sha256']!=hashlib.sha256(p.read_bytes()).hexdigest():raise ValueError('Stale parallel chunk')
 else:
  v=r.kernel(kind,energy,x,y,**kwargs,logarithmic=True);np.save(p,v,allow_pickle=False)
  p.with_suffix('.json').write_text(json.dumps(dict(identity=identity,sha256=hashlib.sha256(p.read_bytes()).hexdigest()),indent=2)+'\n')
 return str(p)

class ParallelResponse(EFTLatentResponse):
 pool=None;directory=None
 def kernel(self,kind,energy,x,y,*,logarithmic=False,**kwargs):
  energy=np.asarray(energy,float);x=np.asarray(x,float);y=np.asarray(y,float)
  kwargs=dict(width=1.,order=12,g1=.110,g2=34.5)|kwargs
  key=digest(dict(response=self.sha256,kind=kind,e=energy.tolist(),x=x.tolist(),y=y.tolist(),kwargs=kwargs))
  if key not in self.cache:
   chunks=np.array_split(energy,max(1,int(np.ceil(len(energy)/35))))
   jobs=[(kind,e,x,y,kwargs,str(self.directory),key,i) for i,e in enumerate(chunks)]
   rows=[]
   for i,p in enumerate(self.pool.map(job,jobs)):
    rows.append(np.load(p));print(json.dumps(dict(kind=kind,chunk=i+1,total=len(jobs))),flush=True)
   self.cache[key]=np.concatenate(rows)
  v=self.cache[key];return v.copy() if logarithmic else np.exp(v)

def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--chunks',type=Path,required=True);a=p.parse_args()
 a.chunks.mkdir(parents=True,exist_ok=True)
 with ProcessPoolExecutor(max_workers=4) as pool:
  ParallelResponse.pool=pool;ParallelResponse.directory=a.chunks;fixed.EFTLatentResponse=ParallelResponse
  m=fixed.prepare(a.output,'latent')
 m['parallel_driver_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
 fixed.write(a.output/'manifest.json',m)
if __name__=='__main__':main()
