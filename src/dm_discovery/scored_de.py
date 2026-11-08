"""Pinned SciPy DE with a scored-population convergence guard, not new physics.

SciPy 1.18.1 treats an all-infinite population as not yet initialized and
reevaluates it on subsequent generations. Retain the historical finite
optimizer sentinel and change only the convergence predicate. Regression
tests cover exact budgets, valid-trajectory parity and serial/parallel replay.
"""
from scipy.optimize._differentialevolution import DifferentialEvolutionSolver


class ScoredDifferentialEvolutionSolver(DifferentialEvolutionSolver):
    def __init__(self,*args,can_converge,**kwargs):
        self.can_converge=can_converge
        super().__init__(*args,**kwargs)

    def converged(self):
        return bool(self.can_converge()) and super().converged()


def differential_evolution(func,bounds,*,can_converge,**kwargs):
    """Use the locked SciPy solver unchanged except for the extra guard."""
    with ScoredDifferentialEvolutionSolver(func,bounds,can_converge=can_converge,**kwargs) as solver:
        return solver.solve()
