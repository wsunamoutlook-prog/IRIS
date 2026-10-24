"""Typed capability gaps are not failed physical hypotheses."""

class MissingNuclearResponse(NotImplementedError):
    def __init__(self, message, **witness):
        super().__init__(message)
        self.feedback = dict(stage='nuclear_response', code='missing_nuclear_response',
            category='capability_gap', witness=witness,
            physical_exclusion=False, preference_update='none',
            remedy='Supply and independently validate the missing nuclear inputs; do not tune away or drop terms.')


FEEDBACK_RULE = (
    'missing_nuclear_response is a capability gap, with q/reward=null: not a bad '
    'theory, not a physical rejection, and no negative physical-family preference '
    'update. Keep it in the missing-input queue separately from physical_rejection '
    'and numerical_unresolved. A covered domain can be tested, but never remove '
    'unsupported terms or isotopes to obtain a score.')


def capability_queue(memory):
    """Compact typed gaps across full memory, before bounded prompt selection."""
    found={}
    for row in memory:
        for failure in row.get('failures',[]):
            f=failure.get('failure',{})
            if f.get('category')!='capability_gap':continue
            import json
            key=json.dumps(f,sort_keys=True)
            if key not in found:found[key]=dict(f,occurrences=0)
            found[key]['occurrences']+=1
    return list(found.values())[:16]
