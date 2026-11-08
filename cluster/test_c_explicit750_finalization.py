import copy,hashlib,json
from pathlib import Path
import pytest
from cluster.c_explicit750_finalization_guard import verify_artifacts,verify_parent_exit,SOURCE,CHECKS,XML_COUNTS


def fixture(tmp_path):
 r=tmp_path/'project';files={}
 def add(rel,data):
  p=r/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(data);files[rel]={'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
 add('logs/validation_summary.json',json.dumps(dict(source_hash=SOURCE,status='passed',source_unchanged=True,coverage_complete=True,tests=1825,passed=1825,failed=0,skipped=0)))
 add('logs/explicit750_parent_pause.json',json.dumps(dict(status='boundary_pause_requested',job='8118704',parent=str(tmp_path/'run_C_context1'))))
 add('deployment_manifest.json','{}');add('cluster/c_explicit750_prepare.sbatch','verified script')
 for n,count in XML_COUNTS.items():add('logs/'+n,f'<testsuites><testsuite tests="{count}" errors="0" failures="0" skipped="0" /></testsuites>')
 basics=copy.deepcopy(files)
 for name in ('inventory','poles','fixed'):add(f'{CHECKS}/{name}/summary.json',json.dumps(dict(status='passed',source_hash=SOURCE)))
 return r,dict(files=basics,check_files={k:v for k,v in files.items() if k not in basics})


def test_verified_checks_can_be_reused_without_claiming_rerun(tmp_path):
 r,s=fixture(tmp_path);v=verify_artifacts(r,s)
 assert v['validation_job']=='8192875' and v['new_api_calls']==0

@pytest.mark.parametrize('kind',['missing','tamper','failed_xml','wrong_source','missing_physics'])
def test_missing_or_bad_proof_fails_closed(tmp_path,kind):
 r,s=fixture(tmp_path)
 if kind=='missing':s['files'].pop('logs/schema_transport_tests.xml')
 elif kind=='missing_physics':s['check_files'].pop(f'{CHECKS}/fixed/summary.json')
 else:
  name='logs/schema_transport_tests.xml' if kind in ('tamper','failed_xml') else 'logs/validation_summary.json';p=r/name
  p.write_text(p.read_text().replace('failures="0"','failures="1"') if kind!='wrong_source' else p.read_text().replace(SOURCE,'wrong'))
  if kind!='tamper':s['files'][name]['sha256']=hashlib.sha256(p.read_bytes()).hexdigest()
 with pytest.raises(ValueError):verify_artifacts(r,s)

@pytest.mark.parametrize('text',['','8118704|RUNNING|0:0','8118704|FAILED|1:0','8118704|COMPLETED|0:0','8192875|FAILED|75:0'])
def test_unclosed_or_unexpected_parent_is_not_resumed(text):
 with pytest.raises(ValueError):verify_parent_exit(text)


def test_expected_boundary_exit_is_allowed():
 assert verify_parent_exit('8118704|FAILED|75:0\n8118704.batch|FAILED|75:0')[2]=='75:0'
