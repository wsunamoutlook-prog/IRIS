"""Resume after memory optimization; preserve and charge interrupted work."""
import argparse,json,shutil
from pathlib import Path
from scattering_search_20261016 import Search,ROOT
from shared_kernel_buffers_20261016 import share_kernel_buffers
from dm_discovery.f_nuclear import write,sha

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    parent=ROOT/'benchmarks/scattering_legacy_v1_20261016'
    old=json.loads((parent/'results.json').read_text())
    interrupted=ROOT/'benchmarks/scattering_legacy_resume_v1_20261016'
    parents=[parent]+([interrupted] if interrupted.exists() else [])
    reserved=sum(len(f.read_text().splitlines()) for pp in parents for f in pp.glob('*/reservations.jsonl'))
    completed=sum(len(f.read_text().splitlines()) for pp in parents for f in pp.glob('*/trials.jsonl'))
    r=Search(a.output,'legacy');share_kernel_buffers(r);r.maxcalls=900-reserved;r.results=old[:]
    done={x['key'] for x in old}
    contract=json.loads((r.out/'contract.json').read_text())
    contract.update(parent_directory=str(parent),interrupted_directories=[str(pp) for pp in parents],parent_reserved_calls=reserved,parent_completed_calls=completed,
        max_DE_calls=900,own_max_DE_calls=r.maxcalls,total_chain_ceiling=900,reason='Interrupted to share detector buffers and cap BLAS threads; completed cells retained, interrupted cell restarted with same policy and seed')
    write(r.out/'contract.json',contract)
    d=r.out/'runners';d.mkdir()
    for name in ('scattering_resume_20261016.py','scattering_search_20261016.py','scalar_space_search_20261016.py','shared_kernel_buffers_20261016.py'):shutil.copy2(ROOT/'benchmarks'/name,d/name)
    write(d/'hashes.json',{f.name:sha(f) for f in d.glob('*.py')})
    for spin in (0,.5):
        for branch in ('elastic','endothermic','exothermic'):
            x=None
            for seed in (20265016,20265017):
                key=f'spin{spin}_{branch}_{seed}'
                if key in done:x=next(z for z in old if z['key']==key)['best_x'];continue
                x=r.cell(spin,branch,seed,x)
    old_profiles=sum(len((pp/'profile_reservations.jsonl').read_text().splitlines()) for pp in parents)
    old_audits=sum(len(list(pp.glob('*/final*/result.json'))) for pp in parents)
    write(r.out/'summary.json',dict(r.metadata,mode='legacy',DE_calls=reserved+r.objectives,own_DE_calls=r.objectives,
        profile_starts=old_profiles+r.profiles,full_audits=old_audits+r.audits,cells=len(r.results),
        parent_directory=str(parent),interrupted_directories=[str(pp) for pp in parents],parent_reserved_calls=reserved,parent_completed_calls=completed,
        real_API_calls=0,toys=0,complete_nuclear_space=False,global_optimum_certified=False))
