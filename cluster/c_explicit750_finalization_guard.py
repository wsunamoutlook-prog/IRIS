"""Resume only an already validated migration after its boundary wait timed out.

No signal, cancellation, provider call, score, or new search budget. This helper
is deployed outside the validated project so its source and manifest stay fixed.
"""
import hashlib,json,subprocess,sys,xml.etree.ElementTree as ET
from pathlib import Path

SOURCE='8951f4c25d9cf29008b4a2afc8f03331196db88337923761fd78b2c576a3c905'
CHECKS='benchmarks/continuation_checks/8192875'
XML_COUNTS={'novelty_cluster_tests.xml':38,'named_coordinate_tests.xml':21,
 'mandatory_feedback_tests.xml':16,'schema_transport_tests.xml':17,
 'transition_bracket_tests.xml':40,'lossless_context_tests.xml':44,'explicit750_tests.xml':31}
REQUIRED={'logs/validation_summary.json','logs/explicit750_parent_pause.json',
 'deployment_manifest.json','cluster/c_explicit750_prepare.sbatch'}|{'logs/'+n for n in XML_COUNTS}


def verify_artifacts(root,snapshot):
 root=Path(root)
 if set(snapshot['files'])!=REQUIRED:raise ValueError('Incomplete gate evidence')
 proofs=snapshot['check_files']
 expected={f'{CHECKS}/{n}/summary.json' for n in ('inventory','poles','fixed')}
 if not expected<=set(proofs):raise ValueError('Missing physical checks')
 for rel,e in {**snapshot['files'],**proofs}.items():
  p=Path(rel)
  if p.is_absolute() or '..' in p.parts or not (root/p).resolve().is_relative_to(root.resolve()):raise ValueError('Unsafe gate path')
  if hashlib.sha256((root/p).read_bytes()).hexdigest()!=e['sha256']:raise ValueError('Changed gate: '+rel)
 v=json.loads((root/'logs/validation_summary.json').read_text())
 if (v.get('source_hash')!=SOURCE or v.get('status')!='passed' or not v.get('source_unchanged') or not v.get('coverage_complete')
     or v.get('tests')!=1825 or v.get('passed')!=1825 or v.get('failed')!=0 or v.get('skipped')!=0):raise ValueError('Full validation not passed for this source')
 for name,n in XML_COUNTS.items():
  suites=list(ET.parse(root/'logs'/name).getroot().iter('testsuite'))
  counts={k:sum(int(s.get(k,0)) for s in suites) for k in ('tests','failures','errors','skipped')}
  if counts!={'tests':n,'failures':0,'errors':0,'skipped':0}:raise ValueError('Regression failed: '+name)
 for rel in expected:
  d=json.loads((root/rel).read_text())
  if d.get('source_hash')!=SOURCE or d.get('status')!='passed':raise ValueError('Physical check not passed: '+rel)
 pause=json.loads((root/'logs/explicit750_parent_pause.json').read_text())
 if pause!={'status':'boundary_pause_requested','job':'8118704','parent':str(root.parent/'run_C_context1')}:
  raise ValueError('Not the previously requested parent boundary')
 return dict(status='verified_completed_gates',source_hash=SOURCE,validation_job='8192875',
   full_tests=1825,related_tests=XML_COUNTS,checks_directory=CHECKS,new_api_calls=0,
   interpretation='Existing successful checks reverified; only migration/startup stages will run')


def verify_parent_exit(rows):
 row=next((r.split('|') for r in rows.splitlines() if r.split('|')[0]=='8118704'),None)
 if row is None or row[1:3]!=['FAILED','75:0']:raise ValueError('Expected closed parent boundary exit75, got '+str(row))
 return row


def main():
 root=Path(sys.argv[1]).resolve();evidence=Path(sys.argv[2]).resolve()
 sys.path[:0]=[str(root/'src'),str(root)]
 from dm_discovery.search import source_fingerprint
 if source_fingerprint(root)!=SOURCE:raise ValueError('Validated source changed')
 record=verify_artifacts(root,json.loads(evidence.read_text()))
 rows=subprocess.run(['sacct','-j','8118704','-n','-P','--format=JobIDRaw,State,ExitCode'],check=True,capture_output=True,text=True).stdout
 record['parent_exit']=verify_parent_exit(rows)
 out=root.parent/'run_C_explicit750_20261031'
 if out.exists():raise ValueError('Output already exists; do not clone twice')
 jobs=subprocess.run(['squeue','-h','-u','wsun47','-o','%i|%j|%T'],check=True,capture_output=True,text=True).stdout
 if any('|AImplitude-C-novel-S55|RUNNING' in s for s in jobs.splitlines()):raise ValueError('Another C search is running')
 print(json.dumps(record,indent=2))

if __name__=='__main__':main()
