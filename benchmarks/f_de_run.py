"""Execute one predeclared assistant-feedback DE round, with frozen data."""
import os
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'
from pathlib import Path
import argparse
from dm_discovery.f_de import Round, run_round

p = argparse.ArgumentParser()
p.add_argument('--proposal', type=Path, required=True)
p.add_argument('--output', type=Path, required=True)
a = p.parse_args()
run_round(Path(__file__).resolve().parents[1], a.output, Round.model_validate_json(a.proposal.read_text()))
