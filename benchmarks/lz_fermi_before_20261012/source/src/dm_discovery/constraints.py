from .physics import validate_physics


def evaluate(model):
    validate_physics(model)
    result = [{"name":"TheoryValidity","status":"pass","scope":model.applicability,
               "source":"docs/PHYSICS.md","assumptions":"one-body, ground state, q guards checked by evaluator"}]
    for name in ("DirectDetection","RelicDensity","SolarCapture_IceCube","IndirectDetection","Collider"):
        result.append({"name":name,"status":"missing_data" if name == "DirectDetection" else "unsupported",
                       "scope":"No point or structure exclusion inferred","source":None,
                       "assumptions":"Requires experiment-specific data and a compatible full model"})
    return result

