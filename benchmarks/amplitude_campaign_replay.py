"""Replay the bounded saved campaign into a NEW directory; not fresh AI search."""
from pathlib import Path
import argparse
import json
from amplitude_lz_campaign import ROOT, prepare, run_round, sha, write, validate_current


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--original',default='benchmarks/amplitude_campaign_20261011')
    p.add_argument('--output',required=True)
    p.add_argument('--dry-run',action='store_true')
    a=p.parse_args();original=ROOT/a.original;out=ROOT/a.output
    if out.exists():raise ValueError('Choose a new output directory; historical results are immutable')
    memory=json.loads((original/'memory.json').read_text())
    validation=validate_current()
    contract=json.loads((original/'input_contract.json').read_text())
    if memory['source_hash']!=validation['source_hash']:
        raise ValueError('This replay requires the same validated source')
    if sha(Path(__file__).with_name('amplitude_lz_campaign.py'))!=contract['script_sha256']:
        raise ValueError('Campaign runner changed; define a new protocol')
    proposals=[]
    for n in [1,2,3]:
        file=original/f'round_{n:02d}'/'proposals.json'
        proposal=json.loads(file.read_text())
        if sha(file)!=memory['rounds'][n-1]['proposal_sha256']:
            raise ValueError('Original proposal changed')
        proposal['original_proposal_sha256']=sha(file)
        proposal['proposal_source']='frozen_replay_of_saved_assistant_proposals'
        proposal['feedback_basis']='FROZEN REPLAY, not a fresh adaptive decision. Original rationale: '+proposal['feedback_basis']
        proposals.append(proposal)
    plan=dict(rounds=3,candidate_cards=sum(len(p['candidates']) for p in proposals),
              max_profile_attempts=360,provider_calls=0,toys=0,
              new_adaptive_search=False,original=str(original),output=str(out))
    if a.dry_run:print(json.dumps(plan,indent=2));return
    prepare(out);write(out/'replay_metadata.json',plan)
    for proposal in proposals:
        if proposal['round']>1:proposal['parent_memory_sha256']=sha(out/'memory.json')
        file=out/f"replay_round_{proposal['round']}.json";write(file,proposal)
        run_round(out,file)


if __name__=='__main__':main()
