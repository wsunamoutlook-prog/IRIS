"""Audited validation scheduling; no tolerances or scientific code are changed."""
from collections import Counter
from datetime import datetime,timezone
import importlib.util,json,os,re,subprocess,sys,time,uuid
from pathlib import Path
import xml.etree.ElementTree as ET
import yaml
from .storage import write_json
from .search import source_fingerprint

NESTED=re.compile(r'\b(?:de_workers|workers)\b|ParallelDEPool|ProcessPool|multiprocessing|subprocess|run_validation')


def available_cpus():
    available=len(os.sched_getaffinity(0)) if hasattr(os,'sched_getaffinity') else (os.cpu_count() or 1)
    if os.environ.get('SLURM_CPUS_PER_TASK'):
        available=min(available,int(os.environ['SLURM_CPUS_PER_TASK']))
    return available


def plan(root,workers):
    if workers<1 or workers>available_cpus():raise ValueError('Validation workers exceed allocated CPUs')
    directory=Path(root)/'tests'
    files=sorted(set(directory.rglob('test_*.py'))|set(directory.rglob('*_test.py')))
    if not files:raise ValueError('No test files found')
    if workers==1:return [('serial',1,files)]
    if importlib.util.find_spec('xdist') is None:
        raise ValueError('Install requirements-validation.lock before parallel validation')
    nested=[p for p in files if NESTED.search(p.read_text())]
    ordinary=[p for p in files if p not in nested]
    result=[('parallel',workers,ordinary),('internal_pools',1,nested)]
    assert Counter(p for _,_,paths in result for p in paths)==Counter(files)
    return [(name,n,paths) for name,n,paths in result if paths]


def run_validation(root,config_path,workers=1):
    root=Path(root).resolve();cfg=yaml.safe_load(Path(config_path).read_text())
    if cfg!={'suite':'all','official_reproduction':'blocked_until_payload_validated'}:
        raise ValueError('Unknown validation configuration; tolerances are fixed in tests')
    phases=plan(root,workers);before=source_fingerprint(root);logs=root/'logs';logs.mkdir(exist_ok=True)
    run=logs/'validation_runs'/(datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'_'+uuid.uuid4().hex[:8]);run.mkdir(parents=True)
    write_json(run/'plan.json',dict(source_hash=before,requested_workers=workers,allocated_cpus=available_cpus(),
        phases=[dict(name=n,workers=w,files=[str(p.relative_to(root)) for p in fs]) for n,w,fs in phases]))
    write_json(logs/'validation_summary.json',dict(status='running',source_hash=before,run_directory=str(run)))
    env=dict(os.environ);env.pop('PYTEST_ADDOPTS',None)
    for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):env[key]='1'
    env['PYTHONUNBUFFERED']='1'
    env['PYTHONPATH']=os.pathsep.join([str(Path(__file__).resolve().parents[1]),env.get('PYTHONPATH','')])
    all_collected=[];all_finished=[];results=[];suites=ET.Element('testsuites');bad=False;start=time.monotonic()
    for name,n,files in phases:
        phase=run/name;phase.mkdir();xml=phase/'pytest.xml'
        cmd=[sys.executable,'-u','-m','pytest','-v','--tb=short','--override-ini','addopts=',
             '-p','dm_discovery.validation_observer','--validation-audit-dir',str(phase),
             '--junitxml',str(xml),*map(str,files)]
        if n>1:cmd+=['-n',str(n),'--dist','worksteal','--max-worker-restart','0']
        print(f'VALIDATION PHASE {name}: {len(files)} files, {n} pytest workers',flush=True)
        t=time.monotonic()
        with (phase/'pytest.log').open('w') as log:
            process=subprocess.Popen(cmd,cwd=root,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,bufsize=1)
            for line in process.stdout:
                log.write(line);log.flush();print(line,end='',flush=True)
            code=process.wait()
        collected=json.loads((phase/'collected.json').read_text()) if (phase/'collected.json').exists() else []
        finished=json.loads((phase/'finished.json').read_text()) if (phase/'finished.json').exists() else []
        coverage=bool(collected) and Counter(collected)==Counter(finished) and len(set(collected))==len(collected)
        bad |= code!=0 or not coverage or (phase/'collection_mismatch.json').exists()
        all_collected+=collected;all_finished+=finished
        if xml.exists():
            tree=ET.parse(xml).getroot()
            for suite in (list(tree) if tree.tag=='testsuites' else [tree]):suites.append(suite)
        else:bad=True
        results.append(dict(name=name,pytest_workers=n,exit_code=code,coverage_complete=coverage,
            collected=len(collected),finished=len(finished),wall_seconds=time.monotonic()-t))
        write_json(run/'phase_results.json',results)
    source_same=source_fingerprint(root)==before
    bad |= not source_same or len(all_collected)!=len(set(all_collected))
    ET.ElementTree(suites).write(run/'pytest.xml',encoding='utf-8',xml_declaration=True)
    total=sum(int(s.get('tests',0)) for s in suites);fail=sum(int(s.get('failures',0))+int(s.get('errors',0)) for s in suites)
    skip=sum(int(s.get('skipped',0)) for s in suites)
    bad |= fail>0 or total!=len(all_finished)
    summary=dict(status='failed' if bad else 'passed',tests=total,failed=fail,skipped=skip,passed=total-fail-skip,
        source_hash=before,source_unchanged=source_same,official_reproduction='blocked',
        requested_workers=workers,wall_seconds=time.monotonic()-start,phases=results,run_directory=str(run),
        coverage_complete=Counter(all_collected)==Counter(all_finished) and len(all_collected)==len(set(all_collected)),
        unsupported=['natural-Xe archive completion','high-energy LZ reproduction','general UV grammar','live-provider search-quality validation'])
    write_json(run/'summary.json',summary);write_json(logs/'validation_summary.json',summary)
    (logs/'pytest.xml').write_bytes((run/'pytest.xml').read_bytes())
    with (logs/'pytest.log').open('w') as out:
        for name,_,_ in phases:out.write((run/name/'pytest.log').read_text())
    (logs/'validation_report.md').write_text(f"# Validation\n\nEngineering: {summary['status']}. {summary['passed']} passed, {fail} failed, {skip} skipped.\n\nOfficial reproduction remains blocked; see {run}/summary.json for phase and coverage evidence.\n")
    return 1 if bad else 0
