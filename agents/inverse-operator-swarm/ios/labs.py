"""The eight labs and the prompts for researchers, the orchestrator and the critic."""
from __future__ import annotations

import inspect
import json

from .jobs import KIT, ROOT
import job  # noqa: E402  (kit/job.py)

LABS = {
    "A": ("Direct operator", "One learned operator from data to mu: attention, DeepONet-style, spectral or message-passing designs, better features, losses and training."),
    "B": ("Learned start + exact physics", "A network supplies starting points or proposals, and the exact forward model refines them. Also differentiable physics inside training."),
    "C": ("Posterior methods", "Predict the whole posterior: several modes, better proposals, normalising flows, amortised importance sampling, posterior means."),
    "D": ("Neural correction", "Keep the exact-model fit and learn what it gets wrong, using its uncertainty. Unrolled solvers and learned regularisers belong here."),
    "E": ("Structure first", "Use the problem's algebra: renewal identity, transition matrices on B, moments, realisation theory (Ho-Kalman), symmetries; learn only what is left."),
    "F": ("Algorithm search", "Invent better reconstruction algorithms as plain programs, with little or no neural network. Change one idea at a time."),
    "G": ("Transfer", "One larger model that generalises across graph families and sizes: curricula, pretraining, fine-tuning, test-time adaptation."),
    "H": ("Wild card", "Try what no other lab would. You are rewarded for being different and informative, not only for being best."),
}


def starter(lab) -> str:
    return (ROOT / "starters" / f"{lab}.py").read_text(encoding="utf-8")


def manual() -> str:
    """The fixed first part of every researcher prompt. It never changes, so providers can cache it."""
    src = {n: (KIT / n).read_text(encoding="utf-8") for n in ("gym.py", "nets.py")}
    return f"""You are a researcher in one of eight competing labs working on a graph inverse problem.

You submit ONE Python file, method.py, with two top-level functions:
    fit(ctx) -> model                      train or prepare; must respect ctx.seconds_left()
    predict(ctx, model, instances) -> list one array of mu_U (length len(inst["U"])) per instance, in order

Rules
- It runs in an isolated job: no internet. Available: Python 3.12, NumPy, SciPy, scikit-learn, gym (below) and, if your file mentions torch or nets, PyTorch on one 24 GB GPU.
- Prefer work that does not need PyTorch when the idea does not need it: GPU time is the scarce resource.
- Functions given to ctx.sample or ctx.map must be top-level functions of method.py (or functools.partial of one), because they run in other processes.
- Use ctx.sample for training data. Evaluation instances have no mu_U. Evaluation cases are HARD ones: noisy data, weakly visible vertices.
- Leave at least 10% of the time unused. A timeout scores nothing.
- Score per case = exp(-relative_error / {job.gym.ERR_REF}), compared with gym.reference (exact-model fit + posterior mean), which is strong. Being much faster than gym.reference at equal accuracy also counts as a win.

ctx (from the job runner):
{inspect.getsource(job.Context)}

=== gym.py ===
{src['gym.py']}

=== nets.py ===
{src['nets.py']}
"""


def propose_prompt(lab, view) -> str:
    title, brief = LABS[lab]
    return f"""{manual()}
=== YOUR LAB: {lab}, {title} ===
{brief}
Orchestrator's direction for you: {view['directive'] or 'none yet'}

Leaderboard (gain = score minus the baseline's score; ms = milliseconds per case):
{view['leaderboard']}

Your lab's recent attempts, including failures:
{view['history']}

Where the current best method holds up or breaks (gain against the baseline under each change):
{view['assumptions']}

Training time for this job: {view['seconds']:.0f} seconds.

Your lab's best method so far:
```python
{view['code']}
```

Propose ONE new method that tests a clear hypothesis. Do not repeat a failed idea without a reason. Reply with exactly two blocks:
```json
{{"title": "...", "hypothesis": "what should improve and why", "assumption": "the assumption this depends on most"}}
```
```python
# complete method.py
```"""


def repair_prompt(code, error) -> str:
    return f"""{manual()}
This method.py failed. Fix the bug and change nothing else about the idea. Reply with one ```python block holding the complete corrected file.

```python
{code}
```

Error:
{error}"""


def orchestrator_prompt(view) -> str:
    labs = "\n".join(f"{k}: {t}. {b}" for k, (t, b) in LABS.items() if k in view["labs"])
    return f"""You direct eight competing research labs on a graph inverse problem: recover hidden vertex weights mu from first-passage counts. Move effort toward what the evidence supports, keep at least two different approaches alive, and force a change of direction when an assumption breaks.

Labs:
{labs}

State of the pilot:
{json.dumps(view['state'], indent=1)}

Leaderboard:
{view['leaderboard']}

Stress tests of the current best method (gain against the baseline):
{view['assumptions']}

Reply with one JSON object:
{{"weights": {{"A": 0-5, ...}}, "directives": {{"A": "one or two concrete sentences", ...}}, "stop": false, "reason": "short"}}
Set stop to true only if no remaining experiment could plausibly change the conclusion."""


def critic_prompt(result) -> str:
    return f"""You are an independent critic. Below are the final results of an automated research pilot on a graph inverse problem. The finalists were chosen on validation data and then scored once on a sealed test set.

State plainly, in under 300 words: (1) which conclusions the numbers support, (2) which tempting conclusions they do NOT support, (3) the single most useful next experiment. Treat a gain whose interval includes zero as no gain. Do not claim novelty: no literature check was made.

{json.dumps(result, indent=1)}"""
