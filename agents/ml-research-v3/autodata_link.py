"""Connect the autodata agents to the V3 harness (agents/instructions.md, section 8).

With the ``autodata`` input, run.py does the following before the research program starts:

1. Spawn ``agents/autodata-inverse-llm``, or the free ``agents/autodata-inverse``, as a subagent. The agent's
   code is unchanged: ``autodata.inputs`` is passed through as its inputs, so anything its form accepts
   (scenarios, rounds, gates, solvers, limits, strategy, custom scenarios, ...) can be set from this agent's
   form. ``autodata.item`` skips the subagent and uses one line of an earlier run's dataset.jsonl instead.
2. Wait for it and read the accepted instances from its dataset.jsonl.
3. Pick one instance (``autodata.item_id``, or else the largest strong-minus-weak score gap) and turn it into
   the V3 simulator ``examples/autodata_fpt_simulator.py``: the same graph, observed set B, killing q, dt,
   horizon T and N walks per pair. V3 then learns the inverse map r' -> mu_U on that configuration.

The autodata subagent reports its own model usage to its own plan. Its report, result and dataset are
copied into this run's outputs as autodata_*.
"""
from __future__ import annotations

import json
import math
import shutil
import time
from pathlib import Path

AGENTS = ("autodata-inverse-llm", "autodata-inverse")
DEFAULT_AGENT = "autodata-inverse-llm"
DEFAULT_CHILD_INPUTS = {"scenario_ids": ["paper9_grid"], "max_rounds": 8}
DEFAULT_BUDGET_S = 1800
MIN_BUDGET_S, MAX_BUDGET_S = 120, 7200
CHILD_ID = "autodata"
STARTUP_SECONDS = 300               # container start and output writing on top of the child's time budget
QUEUE_SECONDS = 900                 # longest wait for the subagent to be scheduled
SIMULATOR_PATH = "examples/autodata_fpt_simulator.py"
REQUIRED_ARRAYS = ("W", "mu_true", "B", "q", "dt", "T", "N")
MAX_DATASET_COPY = 5 * 1024 * 1024
OPTION_KEYS = {"agent", "inputs", "connection", "server", "time_budget_seconds", "item", "item_id", "spread",
               "noise"}


class AutodataError(RuntimeError):
    """The autodata step produced no usable instance. ``info`` holds what is known about the subagent."""

    def __init__(self, message: str, info: dict | None = None):
        super().__init__(message)
        self.info = info or {}


def validate(opts) -> dict:
    """Check the ``autodata`` input and fill in defaults. Raises ValueError (an input error)."""
    if opts is True:
        opts = {}
    if not isinstance(opts, dict):
        raise ValueError("autodata must be an object")
    unknown = sorted(set(opts) - OPTION_KEYS)
    if unknown:
        raise ValueError(f"autodata: unknown fields {unknown}; allowed {sorted(OPTION_KEYS)}")
    o = dict(opts)
    o["agent"] = o.get("agent") or DEFAULT_AGENT
    if o["agent"] not in AGENTS:
        raise ValueError(f"autodata.agent must be one of {list(AGENTS)}")
    child = o.get("inputs")
    if child is None:
        child = dict(DEFAULT_CHILD_INPUTS)
    if not isinstance(child, dict):
        raise ValueError("autodata.inputs must be an object (the autodata agent's own inputs)")
    if child.get("mode", "run") != "run":
        raise ValueError("autodata.inputs.mode must be run: meta mode produces a strategy, not instances")
    o["inputs"] = child
    budget = o.get("time_budget_seconds", child.get("time_budget_seconds", DEFAULT_BUDGET_S))
    if isinstance(budget, bool) or not isinstance(budget, (int, float)) or not MIN_BUDGET_S <= budget <= MAX_BUDGET_S:
        raise ValueError(f"autodata.time_budget_seconds must be between {MIN_BUDGET_S} and {MAX_BUDGET_S}")
    o["time_budget_seconds"] = int(budget)
    spread = o.get("spread", 2.0)
    if isinstance(spread, bool) or not isinstance(spread, (int, float)) or not 1.05 <= spread <= 20:
        raise ValueError("autodata.spread must be between 1.05 and 20")
    o["spread"] = float(spread)
    if o.get("noise", "multinomial") not in ("multinomial", "exact"):
        raise ValueError("autodata.noise must be multinomial or exact")
    o["noise"] = o.get("noise", "multinomial")
    for key in ("connection", "server", "item_id"):
        if key in o and (not isinstance(o[key], str) or not o[key].strip() or len(o[key]) > 128):
            raise ValueError(f"autodata.{key} must be a non-empty string")
    if "item" in o:
        _check_item(o["item"])
    return o


def _check_item(item):
    arrays = item.get("arrays") if isinstance(item, dict) else None
    if not isinstance(arrays, dict):
        raise ValueError("autodata.item must be one dataset.jsonl line of an autodata run (with arrays)")
    missing = [k for k in REQUIRED_ARRAYS if k not in arrays]
    if missing:
        raise ValueError(f"autodata.item.arrays lacks {missing}")
    W, n = arrays["W"], len(arrays["mu_true"])
    if not (isinstance(W, list) and len(W) == n and all(isinstance(r, list) and len(r) == n for r in W)):
        raise ValueError("autodata.item.arrays.W must be an n x n matrix matching mu_true")
    if not arrays["B"] or len(arrays["B"]) >= n:
        raise ValueError("autodata.item has no unobserved vertices")


def _gap(item) -> float:
    try:
        return float(item["strong"]["avg"]) - float(item["weak"]["avg"])
    except (KeyError, TypeError, ValueError):
        return -math.inf


def pick_item(items: list[dict], item_id: str | None) -> dict:
    if not items:
        raise AutodataError("the autodata run accepted no instances (see autodata_report.md; try more rounds, "
                            "other scenarios or looser gates in autodata.inputs)")
    if item_id:
        for it in items:
            if it.get("item_id") == item_id:
                return it
        raise AutodataError(f"autodata.item_id {item_id!r} is not among the accepted items "
                            f"{[it.get('item_id') for it in items]}")
    return max(items, key=_gap)


def simulator_config(item: dict, opts: dict) -> dict:
    """The V3 ``simulator`` block for one accepted instance."""
    a = item["arrays"]
    W = a["W"]
    n = len(W)
    edges = [[x, y, float(W[x][y])] for x in range(n) for y in range(x + 1, n) if float(W[x][y]) > 0]
    return {"name": "python",
            "params": {"path": SIMULATOR_PATH, "function": "simulate", "n_vertices": n, "edges": edges,
                       "B": [int(b) for b in a["B"]], "q": [float(v) for v in a["q"]], "dt": float(a["dt"]),
                       "mu": [float(v) for v in a["mu_true"]], "T": int(a["T"]), "N": int(a["N"]),
                       "noise": opts["noise"], "spread": opts["spread"],
                       "source": f"autodata item {item.get('item_id', '?')} (scenario {item.get('scenario', '?')})"}}


def problem_text(item: dict, opts: dict) -> str:
    inst = item.get("instance") or {}
    a = item["arrays"]
    n, k = len(a["mu_true"]), len(a["B"])
    weak, strong = (item.get("weak") or {}).get("avg"), (item.get("strong") or {}).get("avg")
    scores = (f" On this instance autodata's weak solver scored {weak:.3f} and its strong solver {strong:.3f} "
              f"(score = exp(-relative error / err_ref))." if isinstance(weak, (int, float)) and
              isinstance(strong, (int, float)) else "")
    noise = ("exact first-passage probabilities" if opts["noise"] == "exact" else
             f"empirical probabilities from N = {int(a['N'])} random walks per ordered pair")
    return (f"Vertex-centrality inverse problem from an autodata-generated instance ({item.get('item_id', '?')}, "
            f"scenario {item.get('scenario', '?')}, {inst.get('family', 'graph')} with {n} vertices and "
            f"{inst.get('num_edges', '?')} edges). A random walk on a fixed weighted graph is observed only on "
            f"{k} vertices B. From the first-passage probabilities r'(t, i, j) between observed vertices for t = 1.."
            f"{int(a['T'])} ({noise}), recover the vertex centralities mu on the {n - k} unobserved vertices. "
            f"W, mu on B, the killing rates q and dt are known and fixed; mu on the unobserved vertices varies "
            f"between samples within a factor {opts['spread']:g} of the instance's values.{scores}")


def _child_inputs(opts: dict, budget: int) -> dict:
    child = dict(opts["inputs"])
    child["time_budget_seconds"] = int(min(int(child.get("time_budget_seconds") or budget), budget))
    return child


def _read_jsonl(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def run_child(swarm, opts: dict, budget: int, out: Path, log=print) -> tuple[list[dict], dict]:
    """Spawn the autodata agent, wait for it, copy its outputs; (accepted items, info)."""
    if not swarm.available():
        raise AutodataError("this run cannot start subagents, so the autodata agent cannot run here; pass an "
                            "accepted instance as autodata.item instead")
    agent = opts["agent"]
    kwargs = {"agent": agent, "inputs": _child_inputs(opts, budget), "timeout_seconds": budget + STARTUP_SECONDS}
    if agent == "autodata-inverse":
        kwargs["connection"] = "none"
    else:
        kwargs["connection"] = opts.get("connection") or "auto"
        if kwargs["connection"] == "auto":
            kwargs["tier"] = "sol"
    if opts.get("server"):
        kwargs["server"] = opts["server"]
    info = {"agent": agent, "child_id": CHILD_ID, "connection": kwargs["connection"], "server": opts.get("server"),
            "inputs": kwargs["inputs"], "time_budget_seconds": budget}
    log(f"autodata: spawning {agent} (connection {kwargs['connection']}"
        f"{', tier sol' if kwargs.get('tier') else ''}, budget {budget}s) with inputs {json.dumps(kwargs['inputs'])}")
    t0 = time.time()
    swarm.spawn(CHILD_ID, **kwargs)
    final = {"id": CHILD_ID, "status": "unknown"}
    try:
        for item in swarm.wait([CHILD_ID], timeout=budget + STARTUP_SECONDS + QUEUE_SECONDS):
            final = dict(item)
    except TimeoutError:
        swarm.cancel(CHILD_ID)
        final = {"id": CHILD_ID, "status": "timeout", "error": "the autodata subagent did not finish in time"}
    info.update(status=final.get("status"), error=final.get("error"), server=final.get("server") or info["server"],
                seconds=round(time.time() - t0, 1))
    if final.get("status") == "rejected":
        hint = (" (tick a sol account under Subagents at launch, or name one in autodata.connection)"
                if agent == "autodata-inverse-llm" else "")
        raise AutodataError(f"the autodata subagent was rejected: {final.get('error')}{hint}", info)
    outdir = Path(swarm.output_dir(CHILD_ID)) if final.get("status") not in ("timeout", "unknown") else None
    items = []
    if outdir is not None and outdir.is_dir():
        for name in ("report.md", "result.json", "rounds.jsonl"):
            if (outdir / name).is_file():
                shutil.copyfile(outdir / name, out / f"autodata_{name}")
        ds = outdir / "dataset.jsonl"
        items = _read_jsonl(ds)
        if ds.is_file() and ds.stat().st_size <= MAX_DATASET_COPY:
            shutil.copyfile(ds, out / "autodata_dataset.jsonl")
        try:
            child_result = json.loads((outdir / "result.json").read_text(encoding="utf-8"))
            info["summary"] = {k: (child_result.get("summary") or {}).get(k) for k in
                               ("scenarios", "scenarios_accepted", "items", "rounds", "status_counts")}
            info["stop_reason"] = child_result.get("stop_reason")
        except (OSError, ValueError):
            pass
    info["items"] = len(items)
    if final.get("status") != "succeeded" and not items:
        tail = (final.get("log_tail") or "")[-800:]
        raise AutodataError(f"the autodata subagent {final.get('status')}: {final.get('error') or 'no detail'}"
                            + (f"\n{tail}" if tail else ""), info)
    log(f"autodata: {final.get('status')} in {info['seconds']}s, {len(items)} accepted instance(s)")
    return items, info


def prepare(opts: dict, swarm, out: Path, budget_cap: float, log=print) -> tuple[dict, str, dict]:
    """(simulator block, problem text, info for result.json). Raises AutodataError."""
    info: dict = {"agent": opts["agent"]}
    if "item" in opts:
        items, info = [opts["item"]], {"agent": None, "source": "autodata.item input", "items": 1}
    else:
        budget = int(max(MIN_BUDGET_S, min(opts["time_budget_seconds"], budget_cap)))
        items, info = run_child(swarm, opts, budget, out, log)
    item = pick_item(items, opts.get("item_id"))
    _check_item(item)
    sim = simulator_config(item, opts)
    keep = {k: v for k, v in item.items() if k != "arrays"}
    keep["arrays"] = {k: v for k, v in item["arrays"].items() if k not in ("counts", "mu_weak", "mu_strong")}
    (out / "autodata_item.json").write_text(json.dumps(keep, indent=1, default=str), encoding="utf-8")
    p = sim["params"]
    info.update(item_id=item.get("item_id"), scenario=item.get("scenario"), instance=item.get("instance"),
                weak_avg=(item.get("weak") or {}).get("avg"), strong_avg=(item.get("strong") or {}).get("avg"),
                n_features=int(p["T"]) * len(p["B"]) ** 2, n_targets=p["n_vertices"] - len(p["B"]),
                noise=opts["noise"], spread=opts["spread"])
    log(f"autodata: using {item.get('item_id')} ({info['n_targets']} unknowns, {info['n_features']} features, "
        f"weak {info['weak_avg']}, strong {info['strong_avg']})")
    return sim, problem_text(item, opts), info


def cap_data_sizes(raw: dict, n_features: int, max_values: int = 6_000_000) -> str | None:
    """Scale the splits down so the feature matrices stay a few tens of MB (each worker loads them)."""
    data = raw.setdefault("data", {})
    sizes = {k: int(data.get(k, d)) for k, d in (("n_train", 2000), ("n_val", 500), ("n_test", 500))}
    total = sum(sizes.values())
    if total * max(n_features, 1) <= max_values:
        return None
    f = max_values / (total * n_features)
    for k, v in sizes.items():
        data[k] = max(50, int(v * f))
    return (f"data splits scaled to {data['n_train']}/{data['n_val']}/{data['n_test']} for {n_features} features "
            f"(at most {max_values:,} feature values)")
