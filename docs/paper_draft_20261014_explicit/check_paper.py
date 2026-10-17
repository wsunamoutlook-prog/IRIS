"""Verify the bundled numeric/provenance claims without running a new search."""
from pathlib import Path
import hashlib
import json
import re

def main():
    p=Path(__file__).resolve().parent
    e=p/'evidence';manifest=json.loads((e/'manifest.json').read_text())
    for name,record in manifest['inputs'].items():
        assert hashlib.sha256((e/name).read_bytes()).hexdigest()==record['sha256'],name
    d=json.loads((e/'selected_results.json').read_text())
    expected=[(8.284397156972545,7.984397156972546),
              (8.424698127236525,8.124698127236524),
              (8.618906935477298,8.318906935477298),
              (8.523081885574129,7.848081885574129),
              (8.584714526202106,7.759714526202106),
              (8.52272201565279,7.322722015652789)]
    for row,(q,r) in zip(d['rows'],expected):
        v=row['result']
        assert abs(v['likelihood_improvement']-q)<1e-9
        assert abs(v['reward']-r)<1e-9
        assert abs(q-2*(v['null_nll']-v['best_nll']))<1e-9
        assert abs(r-q+.15*v['complexity']['score'])<1e-9
        assert v['dataset_hash']==manifest['dataset_hash']
    assert d['DE_calls']==684 and d['full_evaluator_calls']==35
    assert d['global_pvalue'] is None and not d['global_optimizer_convergence']
    validation=json.loads((e/'validation_summary.json').read_text())
    assert validation['passed']==656 and validation['failed']==0
    assert validation['source_hash']==manifest['current_source_hash']
    from make_explicit_amplitudes import main as check_explicit
    check_explicit()
    source='\n'.join((p/name).read_text() for name in
                    ['Proposal.tex','appendices.tex','amplitude_catalogue.tex','amplitude_parameters.tex','explicit_amplitudes.tex'])
    bib=(p/'AMPLITUDE_FIRST_DM_THEORY_SPACE_PROPOSAL_PRL_v3.bib').read_text()
    cited=set(k.strip() for group in re.findall(r'\\cite(?:\[[^]]*\])?\{([^}]+)\}',source) for k in group.split(','))
    present=set(re.findall(r'@\w+\{([^,]+),',bib))
    assert cited<=present,sorted(cited-present)
    labels=re.findall(r'\\label\{([^}]+)\}',source)
    assert len(labels)==len(set(labels))
    assert set(re.findall(r'\\(?:eqref|ref)\{([^}]+)\}',source))<=set(labels)
    from make_amplitude_catalogue import main as check_catalogue
    check_catalogue()
    out=dict(status='passed',evidence_hashes=len(manifest['inputs']),result_rows=6,
             catalogue_rows=18,full_evaluation_records=35,DE_trial_records=684,
             complete_amplitudes=4,explicit_coefficient_pairs=8,
             citations_resolved=len(cited),physics_source_changed=False,
             new_search_performed=False,scope='numeric transcription and artifact integrity, not new physical validation')
    (e/'paper_checks.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps(out,indent=2))

if __name__=='__main__':main()
