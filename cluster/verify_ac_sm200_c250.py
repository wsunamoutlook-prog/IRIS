"""Offline certificate for the explicit C250 continuation, including recent checks."""
import argparse
import json
from pathlib import Path
from cluster import verify_ac_sm200_feedback_v2 as base
from cluster.ac_sm200_c250 import VERSION, manifest

TESTS=(*base.TESTS,'cluster/test_ac_sm200_c250.py','cluster/test_recent_rounds_ledger.py')


def verify(root,output):
    previous=base.TESTS,base.VERSION,base.driver_manifest
    base.TESTS,base.VERSION,base.driver_manifest=TESTS,VERSION,manifest
    try:return base.verify(root,output)
    finally:base.TESTS,base.VERSION,base.driver_manifest=previous


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();r=verify(args.root,args.output)
    print(json.dumps({k:r[k] for k in ('status','tests','failed','skipped','source_unchanged')}))
    raise SystemExit(0 if r['status']=='passed' else 1)
