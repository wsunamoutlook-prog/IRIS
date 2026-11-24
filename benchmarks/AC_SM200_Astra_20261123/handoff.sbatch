#!/bin/bash
#SBATCH --job-name=AImplitude-Astra-handoff
#SBATCH --partition=batch
#SBATCH --cpus-per-task=1
#SBATCH --mem=1G
#SBATCH --time=00:10:00
set -euo pipefail
umask 077
stage=${2:?handoff directory}
unset OPENAI_API_KEY ANTHROPIC_API_KEY DM_OPENAI_ENV_FILE DM_ANTHROPIC_ENV_FILE
cd "$stage"
python3 -I - <<'PY'
import hashlib,json,os,subprocess,time
from pathlib import Path
def read(name):
    return json.loads(Path(name).read_text())
s=read('submission.json')
assert s['stage']=='handoff' and not s['paid_search'] and s['job_id']==os.environ['SLURM_JOB_ID']
assert read('manifest.json')==s['files_sha256'] and set(s['files_sha256'])=={'activate.py','handoff.sbatch'}
for name,h in s['files_sha256'].items():
    if hashlib.sha256(Path(name).read_bytes()).hexdigest()!=h:
        raise SystemExit('Changed handoff program')
# afterok has fired. Wait briefly for the accounting database to publish the batch steps.
for _ in range(18):
    jobs=[s['preparation_job_id'],s['model_access_job_id']]
    rows=subprocess.check_output(['sacct','-j',','.join(jobs),'-nP','--format=JobIDRaw,State,ExitCode'],text=True).splitlines()
    if all(j+suffix+'|COMPLETED|0:0' in rows for j in jobs for suffix in ('','.batch')):
        break
    time.sleep(10)
else:
    raise SystemExit('Prerequisite accounting not available; no search submitted')
PY
exec python3 -I "$stage/activate.py"
