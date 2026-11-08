"""Narrow numerical-migration guards and offline continuation accounting."""
import hashlib
import json
from pathlib import Path
import pytest

from cluster.c_transition_repair_20261030 import verify_repair_files,certificate,verify_parent_target,OLD_SOURCE
from cluster.c_novelty_resume import clone
from cluster.c_novelty_20261029 import context_factory,protocol
from dm_discovery import joint_search as js
from dm_discovery.joint_policy import JointConfig

ROOT=Path(__file__).resolve().parents[1]


def fixture(tmp_path):
    old,new=tmp_path/'before',tmp_path/'after'
    for p in (old,new):(p/'src').mkdir(parents=True)
    for p in (old,new):(p/'src/other.py').write_text('unchanged')
    (old/'src/solver.py').write_text('old');(new/'src/solver.py').write_text('new')
    expected={'src/solver.py':tuple(hashlib.sha256((p/'src/solver.py').read_bytes()).hexdigest() for p in (old,new))}
    return old,new,expected


def test_only_exact_reviewed_numeric_delta_is_allowed(tmp_path):
    old,new,expected=fixture(tmp_path)
    assert set(verify_repair_files(old,new,expected))=={'src/solver.py'}
    (new/'src/other.py').write_text('different gate')
    with pytest.raises(ValueError,match='Unrelated source'):verify_repair_files(old,new,expected)


@pytest.mark.parametrize('problem',['missing','altered','added'])
def test_undeclared_or_changed_patch_rejected(tmp_path,problem):
    old,new,expected=fixture(tmp_path)
    if problem=='missing':(new/'src/solver.py').unlink()
    if problem=='altered':(new/'src/solver.py').write_text('third code')
    if problem=='added':(new/'src/new.py').write_text('new physics')
    with pytest.raises(ValueError):verify_repair_files(old,new,expected)


def test_numeric_migration_is_not_a_generic_allowlist(tmp_path):
    with pytest.raises(ValueError,match='investigated flatrows3'):
        certificate(ROOT,ROOT,dict(source_hash='unrelated',evaluator_version='deterministic-evaluator-0.28.1'))


def test_closed_mock_continuation_retains_every_charged_attempt(tmp_path):
    cfg=JointConfig(arm='C',theory_scope='three_spin_contact',pole_search=True,
        structure_policy='novelty_first_v1',rounds=2,api_budget=2,batch_size=1000,point_budget=2000)
    old,new=tmp_path/'old',tmp_path/'new'
    js.run(ROOT,cfg,old,pause_after_round=True)
    journal=(old/'work.jsonl').read_bytes();first=(old/'rounds/0001.json').read_bytes()
    rec=clone(ROOT,old,new,migration_tag='transition_bracket_20261030')
    assert rec['next_round']==2 and rec['inherited_point_attempts']==1000
    assert rec['inherited_provider_reservations']==1 and rec['remaining_provider_slots']==1
    done=js.run(ROOT,cfg,new,resume=True,context_factory=context_factory(),protocol=protocol(ROOT))
    assert done['point_evaluations']==2000 and done['mock_calls']==2
    assert (old/'work.jsonl').read_bytes()==journal
    assert (new/'work.jsonl').read_bytes().startswith(journal)
    assert (new/'rounds/0001.json').read_bytes()==first
    context=json.loads((new/'contexts/0002.json').read_text())
    from dm_discovery import EVALUATOR_VERSION
    assert context['numerical_revision']['evaluator_version']==EVALUATOR_VERSION


def test_preparation_checks_precede_boundary_pause():
    script=(ROOT/'cluster/c_novelty_prepare_20261029.sbatch').read_text()
    assert script.index('-m dm_discovery validate')<script.index('-m benchmarks.ac_cluster_fixed_20261028')<script.index('--pause-parent')<script.index('record=clone(')
    assert 'scancel --signal' not in script  # separate narrowly checked helper


@pytest.mark.parametrize('changed',[None,'job','output','project','source_hash','command'])
def test_real_slurm_command_without_argv_is_bound_to_receipt(tmp_path,changed):
    parent=tmp_path/'run_C_flatrows3';prior=tmp_path/'project_flatrows3'
    command='Command='+str(prior/'cluster/c_novelty_run_20261029.sbatch')
    receipt=dict(search_job='8108833',output=str(parent),project=str(prior),source_hash=OLD_SOURCE)
    details='JobId=8108833\n   '+command+'\nWorkDir=/old/parent\n'
    if changed=='command':details=details.replace('flatrows3','unrelated')
    elif changed=='job':receipt['search_job']='wrong'
    elif changed is not None:receipt[changed]='wrong'
    if changed is None:verify_parent_target(details,parent,'8108833',receipt,dict(source_hash=OLD_SOURCE))
    else:
        with pytest.raises(ValueError,match='investigated C parent'):
            verify_parent_target(details,parent,'8108833',receipt,dict(source_hash=OLD_SOURCE))
