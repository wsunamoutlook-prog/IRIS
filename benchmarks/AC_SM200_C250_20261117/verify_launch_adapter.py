"""Credential-flow checks using only a mocked loader and mocked continuation."""
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import runpy
import sys
from unittest.mock import patch

HERE=Path(__file__).resolve().parent

def main():
    launch=HERE/'launch_C250.py';entry=runpy.run_path(str(launch))['main']
    with patch('dm_discovery.contact_claude.load_private_key') as loader,patch.object(sys,'argv',['launcher','resume']):
        try:entry()
        except ValueError:pass
        else:raise AssertionError('Missing live opt-in accepted')
        loader.assert_not_called()
    for fail in (False,True):
        def fake_resume():
            assert os.environ.get('ANTHROPIC_API_KEY')=='offline-test-placeholder'
            if fail:raise RuntimeError('offline simulated failure')
            return 0
        with patch.dict(os.environ,{},clear=True),patch.object(sys,'argv',['launcher','resume','--allow-live']), \
             patch('dm_discovery.contact_claude.load_private_key',return_value='offline-test-placeholder') as loader, \
             patch('cluster.ac_sm200_c250.main',side_effect=fake_resume):
            try:
                assert entry()==0
            except RuntimeError:
                if not fail:raise
            else:
                if fail:raise AssertionError('Expected synthetic exception')
            assert 'ANTHROPIC_API_KEY' not in os.environ
            loader.assert_called_once_with('/users/wsun47/.anthropic_env')
    r=dict(status='passed',checks=3,at_utc=datetime.now(timezone.utc).isoformat(),
        launcher_sha256=hashlib.sha256(launch.read_bytes()).hexdigest(),
        credential_files_read=0,real_api_calls=0,physical_scores=0,
        scope='Mocked authentication flow: explicit live opt-in; cleanup on success and error')
    with (HERE/'launch_adapter_check.json').open('x') as f:json.dump(r,f,indent=2)
    print(json.dumps(r))

if __name__=='__main__':main()
