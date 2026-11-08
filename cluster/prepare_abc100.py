"""Make new isolated roots; never change the reference deployment or its jobs."""
from pathlib import Path
import shutil
import tarfile

BASE=Path('/oscar/scratch/wsun47/aimplitude_abc100_20261024_v0260')
OLD=Path('/oscar/scratch/wsun47/aimplitude_contact_compare_20261023_v0250/project')

def main():
    shared=BASE/'shared_payload'
    shared.mkdir(exist_ok=False)
    with tarfile.open(BASE/'payload.tar.gz') as tar:
        tar.extractall(shared,filter='data')
    with tarfile.open(BASE/'overlay.tar.gz') as tar:
        tar.extractall(shared,filter='data')
    for arm in 'ABC':
        root=BASE/f'project_{arm}'
        root.mkdir(exist_ok=False)
        for path in OLD.iterdir():
            if path.name.startswith('.') or path.name in ('src','tests','benchmarks','logs','cache','cluster','configs','data','vendor','calibrations','docs'):
                continue
            if path.is_file():shutil.copy2(path,root/path.name)
            elif path.is_dir():(root/path.name).symlink_to(path.resolve(),target_is_directory=True)
        for name in ('.venv-cluster','.venv-wimpydd'):
            (root/name).symlink_to((OLD/name).resolve(),target_is_directory=True)
        for name in ('src','tests','cluster','configs'):
            shutil.copytree(shared/name,root/name)
        for name in ('data','vendor','calibrations'):
            (root/name).symlink_to(shared/name,target_is_directory=True)
        doc=root/'docs';doc.mkdir()
        for path in (OLD/'docs').iterdir():
            if not (shared/'docs'/path.name).exists():
                (doc/path.name).symlink_to(path.resolve(),target_is_directory=path.is_dir())
        for path in (shared/'docs').iterdir():shutil.copy2(path,doc/path.name)
        bench=root/'benchmarks';bench.mkdir()
        for path in (OLD/'benchmarks').iterdir():
            if path.is_dir() and path.name not in ('nuclear_closure_20261024','joint_search_20261024'):
                (bench/path.name).symlink_to(path.resolve(),target_is_directory=True)
        for path in (shared/'benchmarks').iterdir():
            if path.is_file():shutil.copy2(path,bench/path.name)
            else:shutil.copytree(path,bench/path.name)
        for path in shared.iterdir():
            if path.is_file():shutil.copy2(path,root/path.name)
        # New output paths only, never inherited historical logs/cache.
        (root/'logs').mkdir();(root/'cache').mkdir()
        print(root,flush=True)
    (BASE/'scheduler_logs').mkdir(exist_ok=False)

if __name__=='__main__':main()
