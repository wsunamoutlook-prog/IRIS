"""Create a new isolated shared source/input checkout, with independent runs."""
from pathlib import Path
import tarfile
BASE=Path('/oscar/scratch/wsun47/aimplitude_ac100_sonnet55_20261028')
OLD=Path('/oscar/scratch/wsun47/aimplitude_abc100_20261024_v0260/project_A')


def main():
    root=BASE/'project';root.mkdir(exist_ok=False)
    # Old reference inputs may satisfy optional historical dependencies. Never
    # write through those links; the new payload uses copies for current assets.
    for name in ('.venv-cluster','.venv-wimpydd'):
        (root/name).symlink_to((OLD/name).resolve(),target_is_directory=True)
    for archive in ('assets.tar.gz','code.tar.gz'):
        with tarfile.open(BASE/archive) as t:t.extractall(root,filter='data')
    # Old banks that were not read by the current evaluator are available only
    # as explicit read-only reference links for historical test helpers.
    for p in (OLD/'benchmarks').iterdir():
        target=root/'benchmarks'/p.name
        if not target.exists() and p.is_dir():target.symlink_to(p.resolve(),target_is_directory=True)
    (root/'logs').mkdir(exist_ok=True);(root/'cache').mkdir(exist_ok=True)
    (BASE/'scheduler_logs').mkdir(exist_ok=True)
    print(root)


if __name__=='__main__':main()
