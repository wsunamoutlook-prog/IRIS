import numpy as np
from .schemas import ModelSpec, Term


def proposals(seed, grammar="baseline"):
    """Finite grammar sampled without replacement. Coupling ratios are fixed benchmarks.
    Branches and matched equivalents are not counted as new NR operator structures.
    """
    if grammar == "expanded_elastic":
        scale={"O1":1e-9,"O4":1e-7,"O6":1e-5,"O10":1e-6,"O11":1e-7,
               "SS":1e-9,"VV":1e-9,"AA":2.5e-8,"SP":1e-6,"PS":5e-6,"PP":5e-4}
        models=[]
        groups=[(o,) for o in scale]+[("O4","O6"),("O1","O11"),("O1","O4"),("AA","PP")]
        for ops in groups:
            models.append(ModelSpec(model_level="NR_EFT" if ops[0].startswith("O") else "relativistic_EFT",
                terms=tuple(Term(operator=o,proton=scale[o],neutron=scale[o]) for o in ops),
                applicability="archived_one_body_elastic_low_energy",provenance="expanded-elastic-v2"))
        return [models[i] for i in np.random.default_rng(seed).permutation(len(models))]
    if grammar != "baseline":raise ValueError("Unknown grammar")
    t1 = Term(operator="O1",proton=1e-9,neutron=1e-9)
    t11 = Term(operator="O11",proton=1e-7,neutron=1e-7)
    models = [ModelSpec(terms=(t1,)),ModelSpec(terms=(t11,)),ModelSpec(terms=(t1,t11)),
              ModelSpec(terms=(t1,),splitting_keV=20),
              ModelSpec(terms=(t1,),splitting_keV=-20,initial_state_fraction=.5),
              ModelSpec(model_level="relativistic_EFT",terms=(Term(operator="SS",proton=1e-9,neutron=1e-9),))]
    models += [ModelSpec(terms=(Term(operator=op,proton=1e-9,neutron=1e-9),)) for op in ("O4","O6","O10")]
    return [models[i] for i in np.random.default_rng(seed).permutation(len(models))]
