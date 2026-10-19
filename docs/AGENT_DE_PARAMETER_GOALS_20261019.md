# Agent + DE parameter selection

Use the existing amplitude-first proposal -> DE -> evaluator -> memory loop.
The agent already controls permitted free-parameter subsets, bounded intervals,
initial values and discrete amplitude choices. DE optimizes only the selected
continuous coordinates; unselected values stay fixed for that proposal.

Add concrete parameter-optimization feedback to the next agent context:
declared/actual coordinate bounds, seed and best values, boundary proximity,
budget/termination information, and best reward by generation. Distinguish a
proposal-box boundary from the fixed run domain, branch endpoint and moving
halo threshold. Population convergence must never certify a global optimum.

The agent can use this feedback to widen/recenter an allowed box, release an
approved frozen coefficient, or repeat a structure with another initialization.
Each proposal still consumes the existing finite round and work budgets. No
agent modification of halo, background, data, physics gates or run budget.
No paid API call, cluster restart, automatic deployment, broad experimental
scan, new amplitude physics, or change to historical results.

Verify with a small deterministic mock plus real DE: a boundary-limited seed
must receive feedback, the mock must change its next interval/initialization,
and a later restart must reach the same state with/without a pause. Test all
three spin interfaces using synthetic objectives, explicitly not data fits.
Keep detailed evidence and distinguish existing capabilities from additions.
