"""Share identical immutable detector buffers across forwarding classes."""
import numpy as np


def share_kernel_buffers(run):
    root=run.scalar_forward
    for obj in (run.fermion_forward,run.complete_forward):
        if obj is None:continue
        if obj.hash!=root.hash:raise ValueError('Cannot share different detector kernels')
        for name in ('logs','offset','scaled','grid','acceptance'):
            value=getattr(root,name)
            if not np.array_equal(value,getattr(obj,name)):raise ValueError('Detector buffer mismatch')
            setattr(obj,name,value)
    # Separate bank objects and forwarding methods remain unchanged. Only
    # input buffers are shared, and the forwarding methods never mutate them.
