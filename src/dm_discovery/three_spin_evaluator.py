"""Common native gates/likelihood for the three-spin A/B/C/D protocol."""
from .unified_evaluator import UnifiedEvaluator
from .contact_adapter import roundtrip_audit, coverage
from .schemas import digest


class ThreeSpinEvaluator(UnifiedEvaluator):
    def __init__(self,root,config,ledger):
        super().__init__(root,config,ledger)
        self.response_manifest=None
        if config.detector_response=='eft2024_moments':
            from .lz_eft2024 import manifest,install_experiment
            self.response_manifest=manifest(self.root)
            self.exp=install_experiment(self.exp,self.response_manifest)
            self.contract.update(dataset_hash=self.exp.make(self.dummy,config.background).dataset_hash,
                kernel_hash=digest(self.response_manifest),background_hash=self.exp.background_hash,
                auxiliary_and_template_hash=digest(dict(manifests=self.exp.manifests,spec=self.exp.spec.model_dump(mode='json'),cfg=self.exp.cfg)),
                background_scope='EFT2024 upstream quanta moments, inherited conditional EC/tail/selection model; not released selected background PDFs')
        self.contract.update(detector_response=config.detector_response,
            response_manifest=self.response_manifest,
            three_spin_bridge=dict(dirac=coverage(),scalar='Native ScalarSpace plus per-point matching',
                vector='Native VectorSpace plus per-point irreducible matching',
                contact_only=False,registered_scalar_t_poles=True,loops=False,complete_all_spin_contact_space=False))

    def load_forward(self):
        if self.forwards:return
        if self.response_manifest is None:return super().load_forward()
        from .lz_eft2024 import install_forwards
        install_forwards(self,self.response_manifest)

    def _evaluate(self,item,card):
        check=roundtrip_audit(card) if item.family=='fermion' else None
        return dict(super()._evaluate(item,card),contact_adapter=check)
