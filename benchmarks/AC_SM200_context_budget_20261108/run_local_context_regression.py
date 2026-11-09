"""Run exactly the cluster suite, with offline local process permissions."""
import shlex,subprocess,sys
from pathlib import Path
root=Path.cwd();folder=Path(__file__).resolve().parent
line=next(s for s in (root/'cluster/ac_sm200_context_prepare.sbatch').read_text().splitlines() if ' -m pytest ' in s)
args=shlex.split(line)[1:]
args=[('--junitxml='+str(folder/'context_related_v2.xml')) if v.startswith('--junitxml=') else v for v in args]
assert all((root/v).is_file() for v in args if v.startswith('cluster/test_'))
with (folder/'context_related_v2.log').open('w') as f:
 result=subprocess.run([sys.executable,*args],stdout=f,stderr=subprocess.STDOUT)
raise SystemExit(result.returncode)
