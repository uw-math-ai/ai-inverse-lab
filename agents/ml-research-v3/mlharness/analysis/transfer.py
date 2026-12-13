"""Size / configuration transfer of a fitted run's model to a different simulator configuration.

Only structured (size-agnostic) members can be re-pointed at another network; others are reported
as non-transferable. New data are generated from the target configuration with a fresh seed, so the
original run's held-out split is never touched. The result is a post-hoc measurement outside the
original run's registered protocol and should be reported as such.
"""
from __future__ import annotations

import copy

import numpy as np


def transfer_evaluate(run_or_model, simulator_cfg: dict, n: int = 500, seed: int = 424242) -> dict:
    from .. import metrics as M
    from ..export import load_model
    from ..operator_models import find_structured
    from ..simulators import get_simulator
    from .stability import depth_profile
    fm = load_model(run_or_model)
    sim = get_simulator(simulator_cfg)
    if not hasattr(sim, "structure"):
        return {"available": False, "reason": "target simulator exposes no structure"}
    X, y = sim.generate(int(n), int(seed))
    preds, members = [], []
    for i, m in enumerate(getattr(fm, "members", [fm])):
        inner = find_structured(m)
        if inner is None:
            members.append({"member": i, "transferable": False})
            continue
        moved = inner.with_structure(sim.structure())
        p = np.asarray(moved.predict(X)).reshape(y.shape)
        preds.append(p)
        members.append({"member": i, "transferable": True, "type": type(inner).__name__,
                        "rel_l2": M.rel_l2(y, p)})
    out = {"available": bool(preds), "target_simulator": copy.deepcopy(simulator_cfg), "n": int(n), "seed": int(seed),
           "members": members, "protocol_note": "post-hoc transfer evaluation on freshly generated data"}
    if preds:
        p = np.mean(preds, axis=0)
        out["rel_l2"] = M.rel_l2(y, p)
        if hasattr(sim, "edge_depth"):
            out["depth_profile"] = depth_profile(y, p, sim.edge_depth)
    else:
        out["reason"] = "no structured (size-agnostic) member in this model"
    return out
