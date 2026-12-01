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

During the research program the orchestrator can call autodata again as a tool (``AutodataTool``, actions
``generate_data`` and ``benchmark`` of mlharness/scheduler_v3.py). Each request runs another autodata subagent in
the background with inputs the orchestrator chooses. Every accepted instance becomes its own dataset (its own
graph, so its own feature size): ``development`` batches can be benchmarked with any executed arm during the
program; ``test`` batches stay sealed and are evaluated once, with the exported model, after the program stops.
"""
from __future__ import annotations

import json
import math
import re
import shutil
import time
from pathlib import Path

AGENTS = ("autodata-inverse-llm", "autodata-inverse")
DEFAULT_AGENT = "autodata-inverse-llm"
DEFAULT_CHILD_INPUTS = {"scenario_ids": ["paper9_grid"], "max_rounds": 8}
DEFAULT_BUDGET_S = 1800
MIN_BUDGET_S, MAX_BUDGET_S = 120, 14400     # the autodata agents' own timeout is 14,400 s
CHILD_ID = "autodata"
STARTUP_SECONDS = 300               # container start and output writing on top of the child's time budget
QUEUE_SECONDS = 900                 # longest wait for the subagent to be scheduled
SIMULATOR_PATH = "examples/autodata_fpt_simulator.py"
REQUIRED_ARRAYS = ("W", "mu_true", "B", "q", "dt", "T", "N")
MAX_DATASET_COPY = 5 * 1024 * 1024
OPTION_KEYS = {"agent", "inputs", "connection", "server", "time_budget_seconds", "item", "item_id", "spread",
               "noise", "tool"}
TOOL_DEFAULTS = {"enabled": True, "max_requests": 12, "max_concurrent": 2, "max_instances": 6,
                 "time_budget_seconds": DEFAULT_BUDGET_S, "final_reserve_seconds": 1200}
TOOL_LIMITS = {"max_requests": (1, 100), "max_concurrent": (1, 6), "max_instances": (1, 20),
               "time_budget_seconds": (MIN_BUDGET_S, MAX_BUDGET_S), "final_reserve_seconds": (0, 14400)}
PURPOSES = ("development", "test")
MAX_CHILD_INPUT_BYTES = 60 * 1024
AGENTS_DIR = Path(__file__).resolve().parent.parent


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
    tool = o.get("tool", {})
    if isinstance(tool, bool):
        tool = {"enabled": tool}
    if not isinstance(tool, dict) or set(tool) - set(TOOL_DEFAULTS):
        raise ValueError(f"autodata.tool must be an object with fields {sorted(TOOL_DEFAULTS)}")
    tool = {**TOOL_DEFAULTS, **tool}
    if not isinstance(tool["enabled"], bool):
        raise ValueError("autodata.tool.enabled must be true or false")
    for key, (lo, hi) in TOOL_LIMITS.items():
        v = tool[key]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
            raise ValueError(f"autodata.tool.{key} must be between {lo} and {hi}")
        tool[key] = int(v)
    o["tool"] = tool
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


def fingerprint(item: dict) -> str:
    """Identity of an instance: graph, mu, observed set, killing, dt, T and N."""
    import hashlib
    a = item["arrays"]
    blob = json.dumps([a["W"], a["mu_true"], a["B"], a["q"], a["dt"], a["T"], a["N"]], default=float)
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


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


def _spawn_kwargs(opts: dict, inputs: dict, budget: int) -> dict:
    agent = opts["agent"]
    kwargs = {"agent": agent, "inputs": inputs, "timeout_seconds": budget + STARTUP_SECONDS}
    if agent == "autodata-inverse":
        kwargs["connection"] = "none"
    else:
        kwargs["connection"] = opts.get("connection") or "auto"
        if kwargs["connection"] == "auto":
            kwargs["tier"] = "sol"
    if opts.get("server"):
        kwargs["server"] = opts["server"]
    return kwargs


def _copy_child_outputs(outdir: Path, dest: Path, prefix: str) -> list[dict]:
    """Copy report/result/rounds (and dataset.jsonl when small) to dest; return the accepted items."""
    dest.mkdir(parents=True, exist_ok=True)
    for name in ("report.md", "result.json", "rounds.jsonl", "HANDOFF.md"):     # HANDOFF.md: its plan ran low
        if (outdir / name).is_file():
            shutil.copyfile(outdir / name, dest / f"{prefix}{name}")
    ds = outdir / "dataset.jsonl"
    if ds.is_file() and ds.stat().st_size <= MAX_DATASET_COPY:
        shutil.copyfile(ds, dest / f"{prefix}dataset.jsonl")
    return _read_jsonl(ds)


def run_child(swarm, opts: dict, budget: int, out: Path, log=print) -> tuple[list[dict], dict]:
    """Spawn the autodata agent, wait for it, copy its outputs; (accepted items, info)."""
    if not swarm.available():
        raise AutodataError("this run cannot start subagents, so the autodata agent cannot run here; pass an "
                            "accepted instance as autodata.item instead")
    agent = opts["agent"]
    kwargs = _spawn_kwargs(opts, _child_inputs(opts, budget), budget)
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
        items = _copy_child_outputs(outdir, out, "autodata_")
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
                noise=opts["noise"], spread=opts["spread"], fingerprint=fingerprint(item))
    log(f"autodata: using {item.get('item_id')} ({info['n_targets']} unknowns, {info['n_features']} features, "
        f"weak {info['weak_avg']}, strong {info['strong_avg']})")
    return sim, problem_text(item, opts), info


def _split_sizes(sizes: dict, n_features: int, max_values: int = 6_000_000) -> dict:
    total = sum(sizes.values())
    if total * max(n_features, 1) <= max_values:
        return dict(sizes)
    f = max_values / (total * n_features)
    return {k: max(50, int(v * f)) for k, v in sizes.items()}


class AutodataTool:
    """The orchestrator's data-generation tool (the ``data_tool`` hook of mlharness/scheduler_v3.py).

    ``request`` starts an autodata subagent in the background and returns at once; ``poll`` collects finished
    ones without blocking; ``wait`` blocks for one batch; ``dataset`` turns one accepted instance into a V3
    dataset file (train and held-out splits drawn from examples/autodata_fpt_simulator.py on that instance).
    Records returned to the scheduler are JSON and hold no arrays, so they can go into model prompts.
    """

    def __init__(self, swarm, opts: dict, out: Path, work: Path, data: dict, seed: int, deadline: float,
                 log=print, clock=time.monotonic, seen=()):
        self.swarm, self.opts, self.log, self.clock = swarm, opts, log, clock
        self.cfg = opts["tool"]
        self.out, self.work = Path(out) / "autodata_generated", Path(work)
        self.work.mkdir(parents=True, exist_ok=True)
        self.sizes = {"n_train": int(data.get("n_train", 2000)), "n_val": int(data.get("n_val", 500))}
        self.seed, self.deadline = int(seed), float(deadline)
        self.batches: dict[str, dict] = {}       # public records
        self.items: dict[str, dict] = {}         # instance id -> accepted dataset.jsonl line (with arrays)
        self.datasets: dict[str, dict] = {}
        self.started: dict[str, float] = {}
        self.seen = {s for s in seen if s}       # fingerprints of the primary instance and kept instances

    # -- what the orchestrator is told -----------------------------------------------------------------
    def describe(self) -> dict:
        used = len(self.batches)
        return {
            "agent": self.opts["agent"],
            "how": "generate_data starts an autodata subagent in the background (it takes minutes); its accepted "
                   "instances appear in program.datasets when it finishes. Each instance is a different graph, so "
                   "methods are re-trained per instance: benchmark trains an executed arm's exact method on the "
                   "instance's own training split and scores it on that instance's held-out split.",
            "purposes": {"development": "benchmark any executed arms on it during the program, as often as needed",
                         "test": "sealed: no benchmark during the program; after the program stops, the exported "
                                 "model's methods are evaluated once on every test instance"},
            "inputs": "the autodata agent's own inputs (merged over this run's defaults); see autodata_inputs. "
                      "Without a seed each request gets a fresh one. Instances identical to the primary instance or "
                      "to an earlier batch are dropped.",
            "autodata_inputs": _agent_inputs_hint(self.opts["agent"]),
            "scenarios": _scenario_list(),
            "defaults": self.opts["inputs"],
            "limits": {"requests_left": max(0, self.cfg["max_requests"] - used),
                       "running_at_most": self.cfg["max_concurrent"],
                       "instances_per_batch": self.cfg["max_instances"],
                       "time_budget_seconds_max": self.cfg["time_budget_seconds"]}}

    # -- requests --------------------------------------------------------------------------------------
    def request(self, req: dict) -> dict:
        """Start one autodata subagent. Raises ValueError (the action is rejected) on a bad or unaffordable request."""
        purpose = req.get("purpose") or "development"
        if purpose not in PURPOSES:
            raise ValueError(f"purpose must be one of {list(PURPOSES)}")
        if len(self.batches) >= self.cfg["max_requests"]:
            raise ValueError(f"data request limit reached ({self.cfg['max_requests']})")
        running = [b for b in self.poll() if b["status"] == "running"]
        if len(running) >= self.cfg["max_concurrent"]:
            raise ValueError(f"{len(running)} data requests are still running (at most {self.cfg['max_concurrent']} "
                             f"at once): benchmark or wait for {[b['batch_id'] for b in running]} first")
        extra = req.get("inputs") or {}
        if not isinstance(extra, dict):
            raise ValueError("generate_data.inputs must be an object of autodata inputs")
        inputs = {**self.opts["inputs"], **extra}
        if "seed" not in extra:          # a deterministic agent would otherwise return the same instances
            inputs["seed"] = int(self.opts["inputs"].get("seed") or 0) + 1000 * (len(self.batches) + 1)
        if inputs.get("mode", "run") != "run":
            raise ValueError("autodata inputs.mode must be run")
        left = self.deadline - self.clock() - STARTUP_SECONDS
        want = req.get("time_budget_seconds") or inputs.get("time_budget_seconds") or self.cfg["time_budget_seconds"]
        try:
            want = float(want)
        except (TypeError, ValueError):
            raise ValueError("time_budget_seconds must be a number") from None
        budget = int(min(want, self.cfg["time_budget_seconds"], left))
        if budget < MIN_BUDGET_S:
            raise ValueError(f"too little run time left for another autodata request ({max(0, int(left))} s)")
        inputs["time_budget_seconds"] = budget
        if len(json.dumps(inputs)) > MAX_CHILD_INPUT_BYTES:
            raise ValueError("autodata inputs are too large")
        batch_id = f"D{len(self.batches) + 1:02d}"
        cid = f"autodata-gen-{batch_id.lower()}"
        kwargs = _spawn_kwargs(self.opts, inputs, budget)
        self.swarm.spawn(cid, **kwargs)
        self.started[batch_id] = self.clock()
        rec = {"batch_id": batch_id, "purpose": purpose, "status": "running", "child_id": cid,
               "goal": str(req.get("goal") or "")[:500], "inputs": inputs, "time_budget_seconds": budget,
               "instances": [], "error": None}
        self.batches[batch_id] = rec
        self.log(f"autodata tool: {batch_id} ({purpose}) spawned {kwargs['agent']} with inputs {json.dumps(inputs)}")
        return dict(rec)

    def poll(self) -> list[dict]:
        for rec in self.batches.values():
            if rec["status"] == "running":
                self._check(rec, 0)
        return [dict(r) for r in self.batches.values()]

    def wait(self, batch_id: str, timeout: float) -> dict:
        rec = self.batches[batch_id]
        if rec["status"] == "running":
            self._check(rec, max(0.0, float(timeout)))
        return dict(rec)

    def _check(self, rec: dict, timeout: float):
        cid = rec["child_id"]
        try:
            final = None
            for item in self.swarm.wait([cid], timeout=timeout):
                final = dict(item)
        except TimeoutError:
            limit = rec["time_budget_seconds"] + STARTUP_SECONDS + QUEUE_SECONDS
            if self.clock() - self.started[rec["batch_id"]] > limit:
                self.swarm.cancel(cid)
                rec.update(status="failed", error="the autodata subagent did not finish in time")
            return
        if final is None:
            return
        rec["seconds"] = round(self.clock() - self.started[rec["batch_id"]], 1)
        if final.get("status") == "rejected":
            hint = (" (tick a sol account under Subagents at launch, or name one in autodata.connection)"
                    if self.opts["agent"] == "autodata-inverse-llm" else "")
            rec.update(status="failed", error=f"rejected: {final.get('error')}{hint}")
            return
        items = []
        outdir = Path(self.swarm.output_dir(cid))
        if outdir.is_dir():
            items = _copy_child_outputs(outdir, self.out / rec["batch_id"], "")
        good = []
        for it in items:
            try:
                _check_item(it)
                good.append(it)
            except ValueError:
                continue
        good.sort(key=_gap, reverse=True)
        fresh = []
        for it in good:
            fp = fingerprint(it)
            if fp not in self.seen:
                self.seen.add(fp)
                fresh.append(it)
        rec["duplicates_dropped"] = len(good) - len(fresh)
        for it in fresh[: self.cfg["max_instances"]]:
            iid = f"{rec['batch_id']}/{it.get('item_id', len(rec['instances']))}"
            self.items[iid] = it
            rec["instances"].append(_public_instance(iid, it))
        rec["accepted"] = len(good)
        if rec["instances"]:
            rec["status"] = "ready"
        else:
            rec.update(status="failed", error=(f"the autodata subagent {final.get('status')}: "
                                               f"{final.get('error') or 'no accepted instances'}"
                                               + (f" ({rec['duplicates_dropped']} duplicate(s) of earlier instances "
                                                  "dropped; vary seed or scenarios)" if rec["duplicates_dropped"] else "")))
        self.log(f"autodata tool: {rec['batch_id']} {rec['status']} after {rec['seconds']}s, "
                 f"{len(rec['instances'])} instance(s)")

    # -- datasets --------------------------------------------------------------------------------------
    def dataset(self, instance_id: str) -> dict:
        if instance_id in self.datasets:
            return self.datasets[instance_id]
        if instance_id not in self.items:
            raise ValueError(f"unknown generated instance {instance_id!r}")
        import numpy as np
        from mlharness.simulators import get_simulator
        item = self.items[instance_id]
        sim_cfg = simulator_config(item, self.opts)
        sim_cfg["params"]["path"] = str(Path(__file__).resolve().parent / SIMULATOR_PATH)
        sim = get_simulator(sim_cfg)
        p = sim_cfg["params"]
        n_features = int(p["T"]) * len(p["B"]) ** 2
        sizes = _split_sizes(self.sizes, n_features)
        index = len(self.datasets) + 1
        data_seed = self.seed + 7919 * index
        X, y = sim.generate(sizes["n_train"] + sizes["n_val"], data_seed)
        k = sizes["n_train"]
        path = self.work / (re.sub(r"[^A-Za-z0-9_.-]", "_", instance_id) + ".npz")
        np.savez(path, X_train=X[:k], y_train=y[:k], X_val=X[k:], y_val=y[k:])
        ds = {"instance_id": instance_id, "data_path": str(path), "simulator": sim_cfg,
              "simulator_hash": sim.config_hash(), "feature_shape": sim.feature_shape, "data_seed": data_seed,
              "n_train": sizes["n_train"], "n_heldout": sizes["n_val"], "n_features": n_features}
        self.datasets[instance_id] = ds
        return ds

    # -- run.py side -----------------------------------------------------------------------------------
    def reserve_seconds(self) -> float:
        """Wall time to keep free at the end of the program for the sealed test evaluation."""
        if any(b["purpose"] == "test" and b["status"] in ("running", "ready") for b in self.batches.values()):
            return float(self.cfg["final_reserve_seconds"])
        return 0.0

    def cancel_running(self):
        for rec in self.batches.values():
            if rec["status"] == "running":
                try:
                    self.swarm.cancel(rec["child_id"])
                except Exception:      # noqa: BLE001  the parent is ending anyway
                    pass
                rec.update(status="cancelled", error="still running when the research run ended")

    def summary(self) -> dict:
        return {"agent": self.opts["agent"], "limits": self.cfg, "batches": [dict(b) for b in self.batches.values()]}


def _public_instance(iid: str, item: dict) -> dict:
    a, inst = item["arrays"], item.get("instance") or {}
    n, k = len(a["mu_true"]), len(a["B"])
    return {"instance_id": iid, "item_id": item.get("item_id"), "scenario": item.get("scenario"),
            "family": inst.get("family"), "n_vertices": n, "observed": k, "unknowns": n - k, "T": int(a["T"]),
            "N": int(a["N"]), "n_features": int(a["T"]) * k * k,
            "autodata_weak_score": (item.get("weak") or {}).get("avg"),
            "autodata_strong_score": (item.get("strong") or {}).get("avg")}


def _scenario_list() -> list[dict]:
    try:
        d = json.loads((AGENTS_DIR / "shared" / "autodata_core" / "scenarios.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    items = d if isinstance(d, list) else d.get("scenarios", list(d.values()) if isinstance(d, dict) else [])
    return [{"id": s.get("id"), "brief": str(s.get("brief", ""))[:200]} for s in items if isinstance(s, dict)]


def _agent_inputs_hint(agent: str) -> dict:
    """Names, types and (shortened) descriptions of the autodata agent's form inputs."""
    try:
        manifest = json.loads((AGENTS_DIR / agent / "agent.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    props = (manifest.get("inputs_schema") or {}).get("properties") or {}
    hint = {}
    for name, schema in props.items():
        if name in ("mode", "time_budget_seconds"):
            continue
        desc = str(schema.get("description") or schema.get("title") or "")
        hint[name] = {"type": schema.get("type"), "about": desc[:240]}
        for key in ("enum", "minimum", "maximum"):
            if key in schema:
                hint[name][key] = schema[key]
    return hint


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
