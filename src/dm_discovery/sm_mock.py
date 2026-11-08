"""Synthetic SM protocol fixture, never an experimental background model."""
from .joint_search import MockEvaluator
from .sm_competition import VERSION


class SMMockEvaluator(MockEvaluator):
    def __init__(self,*args):
        super().__init__(*args)
        self.contract['sm_competition']=VERSION

    def background(self,choice):
        return dict(status='scored',q=0.,reward=0.,scenario=choice.scenario,
            inference_tier='synthetic_test',global_pvalue=None,
            diagnostics=dict(samples={},auxiliary_nll=0.,nll=0.),
            meaning='Synthetic routing fixture; no experimental fit')

    def process(self,choice):
        from .sm_processes import CAPABILITIES
        def synthetic():
            cap=CAPABILITIES[choice.process.channel]
            return dict(status='scored' if cap['status']=='conditional_NR' else 'not_evaluable',
                process=choice.process.model_dump(mode='json'),q=None,reward=None,physical_exclusion=False,
                inference_tier='synthetic_test',global_pvalue=None,
                diagnostics=dict(samples={},auxiliary_nll=0.,nll=0.),
                meaning='Synthetic routing fixture; no experimental fit')
        return self.ledger.perform('physics',dict(sm_process=choice.process.model_dump(mode='json')),synthetic)['value']

    def evaluate(self,item,card):
        row=super().evaluate(item,card)
        return dict(row,background_scenario=item.sm_scenario,cross_background_model_rank=False)
