"""Workflow mode: lower a workflow to FormalAgent terms, predict each check, have Lean's kernel confirm it.

Python finds certificates (invariants, walks, closed sets, witnesses) and predicts each check's
answer. Lean then proves `check = true` or `check = false`. A disagreement is an internal error,
never a verdict.
"""
import math
from fractions import Fraction

STANDARD_AXIOMS = {"propext", "Classical.choice", "Quot.sound"}
MAX_NODES, MAX_FACTS, MAX_STEPS = 200, 4000, 500


class SpecError(ValueError):
    """The input is malformed."""


class CheckerDisagreement(RuntimeError):
    """Python and Lean disagree, so neither can be trusted."""


class Ids:
    """Interned names: user text never reaches generated Lean source."""

    def __init__(self):
        self.ids, self.names = {}, []

    def __call__(self, kind, name):
        key = (kind, name)
        if key not in self.ids:
            self.ids[key] = len(self.names)
            self.names.append(key)
        return self.ids[key]


# ---- predicates, as tuples mirroring FormalAgent.Pred ----

SIMPLE = {"present": "present", "string": "isStr", "number": "isNum", "integer": "isInt", "boolean": "isBool",
          "list": "isList", "object": "isObj", "non_empty": "nonEmpty"}


def _rational(x):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or (isinstance(x, float) and not math.isfinite(x)):
        raise SpecError(f"expected a finite number, got {x!r}")
    f = Fraction(x)
    return f.numerator, f.denominator


def parse_preds(spec, ids, depth=0) -> list[tuple]:
    """One JSON predicate -> list of Pred tuples (a conjunction)."""
    if depth > 12:
        raise SpecError("predicate nested too deeply")
    if isinstance(spec, str):
        if spec not in SIMPLE:
            raise SpecError(f"unknown predicate {spec!r}; use one of {sorted(SIMPLE)} or an object form")
        return [(SIMPLE[spec],)]
    if not isinstance(spec, dict) or len(spec) != 1:
        raise SpecError(f"a predicate is a name or an object with one key, got {spec!r}")
    (key, arg), = spec.items()
    if key == "claim" and isinstance(arg, str) and arg.strip():
        return [("claim", ids("claim", arg.strip()))]
    if key == "one_of" and isinstance(arg, list) and arg and all(isinstance(a, str) for a in arg):
        return [("oneOf", tuple(ids("str", a) for a in arg))]
    if key == "range" and isinstance(arg, list) and len(arg) == 2:
        (lo, lod), (hi, hid) = map(_rational, arg)
        return [("numRange", lo, lod, hi, hid)]
    if key == "fields" and isinstance(arg, dict) and arg:
        return [("hasField", ids("key", k), p) for k, sub in arg.items() for p in parse_all(sub, ids, depth + 1)]
    if key == "all_items":
        return [("allItems", p) for p in parse_all(arg, ids, depth + 1)]
    raise SpecError(f"bad predicate {spec!r}")


def parse_all(spec, ids, depth=0):
    out = [p for s in (spec if isinstance(spec, list) else [spec]) for p in parse_preds(s, ids, depth)]
    return list(dict.fromkeys(out)) or [("present",)]


def entails(p, q):
    if q[0] == "present" or p == q:
        return True
    if p[0] == q[0] == "hasField":
        return p[1] == q[1] and entails(p[2], q[2])
    if p[0] == q[0] == "allItems":
        return entails(p[1], q[1])
    if p[0] == q[0] == "oneOf":
        return set(p[1]) <= set(q[1])
    return (p[0], q[0]) in {("hasField", "isObj"), ("allItems", "isList"), ("isInt", "isNum"),
                            ("numRange", "isNum"), ("oneOf", "isStr")}


def weaken(p):
    """Consequences of p, so that joining two branches keeps what they share."""
    yield p
    yield ("present",)
    up = {"hasField": "isObj", "allItems": "isList", "isInt": "isNum", "numRange": "isNum", "oneOf": "isStr"}
    if p[0] in up:
        yield (up[p[0]],)
    if p[0] == "hasField":
        for q in weaken(p[2]):
            yield ("hasField", p[1], q)
    if p[0] == "allItems":
        for q in weaken(p[1]):
            yield ("allItems", q)


def has_claim(p):
    return p[0] == "claim" or any(has_claim(x) for x in p[1:] if isinstance(x, tuple) and x and isinstance(x[0], str))


def check_value(p, v):
    """Mirror of Pred.check on encoded values."""
    k = p[0]
    if k == "present":
        return True
    if k in ("isStr", "isNum", "isBool", "isList", "isObj"):
        return v[0] == {"isStr": "str", "isNum": "num", "isBool": "bool", "isList": "list", "isObj": "obj"}[k]
    if k == "isInt":
        return v[0] == "num" and v[2] == 1
    if k == "nonEmpty":
        return (v[0] == "str" and v[2] > 0) or (v[0] == "list" and bool(v[1]))
    if k == "numRange":
        return v[0] == "num" and p[1] * v[2] <= v[1] * p[2] and v[1] * p[4] <= p[3] * v[2]
    if k == "oneOf":
        return v[0] == "str" and v[1] in p[1]
    if k == "hasField":
        return v[0] == "obj" and p[1] in dict(v[1]) and check_value(p[2], dict(v[1])[p[1]])
    if k == "allItems":
        return v[0] == "list" and all(check_value(p[1], x) for x in v[1])
    return False


def encode(v, ids, depth=0):
    if depth > 40:
        raise SpecError("value nested too deeply")
    if v is None:
        return ("null",)
    if isinstance(v, bool):
        return ("bool", v)
    if isinstance(v, (int, float)):
        return ("num", *_rational(v))
    if isinstance(v, str):
        return ("str", ids("str", v), len(v))
    if isinstance(v, list):
        return ("list", tuple(encode(x, ids, depth + 1) for x in v))
    if isinstance(v, dict):
        return ("obj", tuple((ids("key", str(k)), encode(x, ids, depth + 1)) for k, x in v.items()))
    raise SpecError(f"unsupported value of type {type(v).__name__}")


def witness(preds, ids):
    """Try to build a value satisfying every predicate. None if the search fails."""
    preds = [p for p in preds if not has_claim(p)]
    kinds = {p[0] for p in preds} - {"present"}
    if kinds & {"hasField", "isObj"}:
        groups = {}
        for p in preds:
            if p[0] == "hasField":
                groups.setdefault(p[1], []).append(p[2])
        fields = [(k, witness(ps, ids)) for k, ps in groups.items()]
        value = None if any(x is None for _, x in fields) else ("obj", tuple(fields))
    elif kinds & {"allItems", "isList"}:
        item = witness([p[1] for p in preds if p[0] == "allItems"], ids)
        value = ("list", () if item is None else (item,))
    elif kinds & {"isNum", "isInt", "numRange"}:
        ranges = [p for p in preds if p[0] == "numRange"]
        lo = max((Fraction(p[1], p[2]) for p in ranges), default=None)
        hi = min((Fraction(p[3], p[4]) for p in ranges), default=None)
        x = lo if lo is not None else hi if hi is not None else Fraction(0)
        if "isInt" in kinds:
            x = Fraction(math.ceil(x) if lo is not None else math.floor(x))
        value = ("num", x.numerator, x.denominator)
    elif "isBool" in kinds:
        value = ("bool", True)
    else:
        options = [set(p[1]) for p in preds if p[0] == "oneOf"]
        pool = set.intersection(*options) if options else {ids("str", "x")}
        pool = [i for i in sorted(pool) if "nonEmpty" not in kinds or ids.names[i][1]]
        value = ("str", pool[0], len(ids.names[pool[0]][1])) if pool else None
    return value if value is not None and all(check_value(p, value) for p in preds) else None


# ---- rendering ----

def lean_pred(p):
    k = p[0]
    if k == "numRange":
        return f"(.numRange ({p[1]}) {p[2]} ({p[3]}) {p[4]})"
    if k == "oneOf":
        return f"(.oneOf {list(p[1])})"
    if k == "hasField":
        return f"(.hasField {p[1]} {lean_pred(p[2])})"
    if k in ("allItems", "claim"):
        return f"(.{k} {lean_pred(p[1]) if k == 'allItems' else p[1]})"
    return f".{k}"


def lean_value(v):
    k = v[0]
    if k == "null":
        return ".null"
    if k == "bool":
        return f"(.bool {str(v[1]).lower()})"
    if k == "num":
        return f"(.num ({v[1]}) {v[2]})"
    if k == "str":
        return f"(.str {v[1]} {v[2]})"
    if k == "list":
        return "(.list [" + ", ".join(map(lean_value, v[1])) + "])"
    return "(.obj [" + ", ".join(f"({i}, {lean_value(x)})" for i, x in v[1]) + "])"


def lean_facts(fs):
    return "[" + ", ".join(f"⟨{v}, {lean_pred(p)}⟩" for v, p in fs) + "]"


def show(fact, ids):
    def pred(p):
        k = p[0]
        if k == "hasField":
            return f"has field {ids.names[p[1]][1]!r} ({pred(p[2])})"
        if k == "allItems":
            return f"every item ({pred(p[1])})"
        if k == "oneOf":
            return "one of " + ", ".join(repr(ids.names[i][1]) for i in p[1])
        if k == "numRange":
            return f"in [{float(Fraction(p[1], p[2])):g}, {float(Fraction(p[3], p[4])):g}]"
        if k == "claim":
            return f"claim: {ids.names[p[1]][1]}"
        return {v: n for n, v in SIMPLE.items()}[k]
    kind, name = ids.names[fact[0]]
    label = {"var": f"variable {name!r}", "info": f"information {name!r} in the conversation history",
             "unseen": f"information {name!r} (a `task` cannot see the conversation history)"}[kind]
    return f"{label}: {pred(fact[1])}"


# ---- parsing ----

NODE_KEYS = {"id", "context", "instruction", "reads", "writes", "requires", "ensures", "needs_info", "gives_info",
             "achieves", "verifies"}
WORKFLOW_KEYS = {"name", "description", "parameters", "entry", "exits", "nodes", "edges", "goals", "independent"}


def _names(value, where):
    if not isinstance(value, list) or not all(isinstance(x, str) and x for x in value):
        raise SpecError(f"{where} must be a list of non-empty strings")
    return value


def _facts(spec, ids, where):
    if not isinstance(spec, dict):
        raise SpecError(f"{where} must be an object from variable to predicates")
    return [(ids("var", v), p) for v, ps in spec.items() for p in parse_all(ps, ids)]


class Workflow:
    def __init__(self, spec, ids):
        if not isinstance(spec, dict) or set(spec) - WORKFLOW_KEYS:
            raise SpecError(f"unknown workflow fields {sorted(set(spec) - WORKFLOW_KEYS)}"
                            if isinstance(spec, dict) else "workflow must be an object")
        self.ids, self.params = ids, _facts(spec.get("parameters", {}), ids, "parameters")
        nodes = spec.get("nodes")
        if not isinstance(nodes, list) or not 1 <= len(nodes) <= MAX_NODES:
            raise SpecError(f"workflow.nodes must list 1-{MAX_NODES} nodes")
        self.nodes, self.by_name, total = [], {}, len(self.params)
        for i, n in enumerate(nodes):
            if not isinstance(n, dict) or not isinstance(n.get("id"), str) or not n["id"]:
                raise SpecError(f"node {i} needs a string id")
            if set(n) - NODE_KEYS:
                raise SpecError(f"node {n['id']!r} has unknown fields {sorted(set(n) - NODE_KEYS)}")
            if n["id"] in self.by_name:
                raise SpecError(f"duplicate node id {n['id']!r}")
            context = n.get("context", "step")
            if context not in ("step", "task"):
                raise SpecError(f"node {n['id']!r}: context must be 'step' (sees history) or 'task' (isolated)")
            lists = {k: _names(n.get(k, []), f"node {n['id']!r} {k}")
                     for k in ("reads", "writes", "needs_info", "gives_info", "achieves", "verifies")}
            # A task neither reads nor extends the conversation history.
            seen = "info" if context == "step" else "unseen"
            pre = [(ids("var", v), ("present",)) for v in lists["reads"]]
            pre += _facts(n.get("requires", {}), ids, f"node {n['id']!r} requires")
            pre += [(ids(seen, x), ("present",)) for x in lists["needs_info"]]
            post = [(ids("var", v), ("present",)) for v in lists["writes"]]
            post += _facts(n.get("ensures", {}), ids, f"node {n['id']!r} ensures")
            writes = [ids("var", v) for v in lists["writes"]]
            if context == "step":
                post += [(ids("info", x), ("present",)) for x in lists["gives_info"]]
                writes += [ids("info", x) for x in lists["gives_info"]]
            node = {"index": i, "name": n["id"], "context": context, **lists, "pre": list(dict.fromkeys(pre)),
                    "post": list(dict.fromkeys(post)), "write_ids": list(dict.fromkeys(writes))}
            total += len(node["pre"]) + len(node["post"])
            self.nodes.append(node)
            self.by_name[n["id"]] = node
        if total > MAX_FACTS:
            raise SpecError(f"more than {MAX_FACTS} facts")
        self.edges = []
        edges = spec.get("edges", [])
        if not isinstance(edges, list):
            raise SpecError("workflow.edges must be a list")
        for e in edges:
            if not isinstance(e, list) or len(e) != 2:
                raise SpecError("each edge is [from, to]")
            self.edges.append(tuple(self._index(x, "edge") for x in e))
        self.edges = list(dict.fromkeys(self.edges))
        self.entry = self._index(spec.get("entry", self.nodes[0]["name"]), "entry")
        has_out = {a for a, _ in self.edges}
        exits = spec.get("exits", [n["name"] for n in self.nodes if n["index"] not in has_out])
        self.exits = [self._index(x, "exits") for x in _names(exits, "exits")]
        if not self.exits:
            raise SpecError("the workflow has no exit: every node has an outgoing edge and `exits` is not given")
        self.goals = spec.get("goals", [])
        if not isinstance(self.goals, list):
            raise SpecError("workflow.goals must be a list")
        for g in self.goals:
            if (not isinstance(g, dict) or not isinstance(g.get("name"), str) or set(g) - {"name", "verified", "retry"}
                    or not all(isinstance(g.get(k, False), bool) for k in ("verified", "retry"))):
                raise SpecError("each goal is {name, verified?, retry?} with boolean options")
        known = {g["name"] for g in self.goals}
        for n in self.nodes:
            for g in n["achieves"] + n["verifies"]:
                if g not in known:
                    raise SpecError(f"node {n['name']!r} refers to undeclared goal {g!r}")
        groups = spec.get("independent", [])
        if not isinstance(groups, list):
            raise SpecError("workflow.independent must be a list of lists of node ids")
        self.independent = [[self._index(x, "independent") for x in _names(g, "independent")] for g in groups]

    def _index(self, name, where):
        if not isinstance(name, str) or name not in self.by_name:
            raise SpecError(f"{where} refers to unknown node {name!r}")
        return self.by_name[name]["index"]

    def lean(self):
        nodes = "".join(f"def n{n['index']} : Node := ⟨{n['index']}, {lean_facts(n['pre'])}, {lean_facts(n['post'])}, "
                        f"{n['write_ids']}⟩\n" for n in self.nodes)
        return (f"def E : List (Nat × Nat) := {self.edges}\n{nodes}"
                f"def w : Workflow where\n  params := {lean_facts(self.params)}\n  entry := {self.entry}\n"
                f"  nodes := [{', '.join('n' + str(n['index']) for n in self.nodes)}]\n  edges := E\n")


# ---- certificates ----

def entailed(ctx, f):
    return any(v == f[0] and entails(p, f[1]) for v, p in ctx)


def after(node, ctx):
    return [f for f in ctx if f[0] not in node["write_ids"]] + node["post"]


def close(facts):
    return list(dict.fromkeys((v, q) for v, p in facts for q in weaken(p)))


def invariants(wf):
    """Greatest facts that hold on arrival at each node along every path."""
    inv = {wf.entry: close(wf.params)}
    todo = [wf.entry]
    while todo:
        a = todo.pop()
        out = close(after(wf.nodes[a], inv[a]))
        have = set(out)
        for x, b in wf.edges:
            if x != a:
                continue
            new = out if b not in inv else [f for f in inv[b] if f in have or entailed(out, f)]
            if b not in inv or len(new) != len(inv[b]):
                inv[b] = new
                todo.append(b)
    # Keep only maximal facts: smaller Lean terms, same meaning.
    return {n: [f for f in fs if not any(g != f and g[0] == f[0] and entails(g[1], f[1])
                                         and not entails(f[1], g[1]) for g in fs)] for n, fs in inv.items()}


def live_variables(wf):
    """Variables some later precondition reads before they are overwritten."""
    live = {n["index"]: {v for v, _ in n["pre"]} for n in wf.nodes}
    changed = True
    while changed:
        changed = False
        for a, b in wf.edges:
            more = live[b] - set(wf.nodes[a]["write_ids"]) - live[a]
            if more:
                live[a] |= more
                changed = True
    return live


def walk(edges, start, targets, proper=False):
    """Shortest walk from start to a target, as the nodes after start."""
    if not proper and start in targets:
        return []
    paths, seen = [(start, [])], set()
    while paths:
        a, path = paths.pop(0)
        for x, b in edges:
            if x == a and b not in seen:
                if b in targets:
                    return path + [b]
                seen.add(b)
                paths.append((b, path + [b]))
    return None


def reach_avoiding(edges, start, cut):
    found = set() if start in cut else {start}
    todo = list(found)
    while todo:
        a = todo.pop()
        for x, b in edges:
            if x == a and b not in cut and b not in found:
                found.add(b)
                todo.append(b)
    return sorted(found)


# ---- Lean session ----

class Session:
    """Collects checks, then has Lean's kernel confirm every predicted answer."""

    def __init__(self, lean, prelude):
        self.lean, self.prelude, self.items, self.extra = lean, prelude, [], []

    def check(self, layer, name, expr, predicted, detail_fail="", detail_ok="", **info):
        item = {"layer": layer, "name": name, "status": "passed" if predicted else "failed", "engine": "lean kernel",
                "detail": detail_ok if predicted else detail_fail, **info}
        self.items.append((item, expr, predicted))
        return predicted

    def note(self, layer, name, status, detail, engine="python", **info):
        self.items.append(({"layer": layer, "name": name, "status": status, "engine": engine, "detail": detail, **info},
                           None, None))
        return status == "passed"

    def source(self):
        lines = ["import FormalAgent", "open FormalAgent", "namespace Check", self.prelude]
        names = []
        for i, (_, expr, predicted) in enumerate(self.items):
            if expr is not None:
                lines.append(f"theorem c{i} : ({expr}) = {str(predicted).lower()} := by decide +kernel")
                names.append(f"c{i}")
        lines += [text for _, text in self.extra]
        names += [n for n, _ in self.extra]
        lines += [f"#print axioms {n}" for n in names] + ["end Check", ""]
        return "\n".join(lines), names

    def run(self):
        source, names = self.source()
        done = self.lean.compile("Check", source)
        if done["timed_out"]:
            return {"status": "inconclusive", "source": source, "axioms": []}
        exhausted = ("excessive memory", "memory limit", "deterministic) timeout", "maximum recursion depth", "deep recursion")
        if any(x in done["output"] for x in exhausted):
            return {"status": "inconclusive", "source": source, "axioms": []}
        errors = [m for m in done["messages"] if m["severity"] == "error"]
        audits = {}
        for m in done["messages"]:
            text = m["text"]
            if m["severity"] == "information" and text.startswith("'Check."):
                name = text[len("'Check."):text.index("'", 7)]
                audits[name] = {a.strip() for a in text[text.index("[") + 1:text.rindex("]")].split(",")} if "[" in text else set()
        axioms = sorted(set().union(*audits.values()) if audits else set())
        if errors or not done["ok"] or set(audits) != set(names) or set(axioms) - STANDARD_AXIOMS:
            raise CheckerDisagreement("Lean did not confirm every prediction: "
                                      + (errors[0]["text"][:600] if errors else done["output"][-600:]))
        return {"status": "confirmed", "source": source, "axioms": axioms}


# ---- the three layers ----

def check_workflow(lean, spec, trajectory=None):
    ids = Ids()
    wf = Workflow(spec, ids)
    known, live = invariants(wf), live_variables(wf)
    inv = {n: [f for f in fs if f[0] in live[n]] for n, fs in known.items()}
    cert = "def cert : Cert := [" + ", ".join(f"({n}, {lean_facts(fs)})" for n, fs in sorted(inv.items())) + "]\n"
    s = Session(lean, wf.lean() + cert)
    name = lambda i: wf.nodes[i]["name"]

    # Layer 1: structure
    for n in wf.nodes:
        i = n["index"]
        path = walk(wf.edges, wf.entry, {i})
        if path is None:
            S = reach_avoiding(wf.edges, wf.entry, [])
            s.check(1, "reachable", f"!cutOk E [] {S} {wf.entry} [{i}]", False, "no path from the entry", node=n["name"])
        else:
            s.check(1, "reachable", f"walkOk E {wf.entry} {path} {i}", True, node=n["name"])
        out = walk(wf.edges, i, set(wf.exits))
        if out is None:
            S = reach_avoiding(wf.edges, i, [])
            s.check(1, "can_finish", f"!cutOk E [] {S} {i} {wf.exits}", False, "no path to an exit", node=n["name"])
        else:
            s.check(1, "can_finish", f"walkOk E {i} {out} {out[-1] if out else i}", True, node=n["name"])
        stray = [f for f in n["post"] if f[0] not in n["write_ids"]]
        s.note(1, "writes_declared", "failed" if stray else "passed",
               "promises facts about variables it does not write: " + "; ".join(show(f, ids) for f in stray) if stray else "",
               node=n["name"])

    # Contract quality: an unsatisfiable promise would make everything after it vacuously true.
    for label, facts in [("parameters", wf.params)] + [(n["name"], n["post"]) for n in wf.nodes]:
        groups = {}
        for v, p in facts:
            if not has_claim(p):
                groups.setdefault(v, []).append(p)
        values = {v: witness(ps, ids) for v, ps in groups.items()}
        bad = [v for v, x in values.items() if x is None]
        if bad:
            s.note(2, "contract_satisfiable", "failed", "found no value meeting every promise about "
                   + ", ".join(repr(ids.names[v][1]) for v in bad) + "; later steps would be vacuously verified", node=label)
        elif groups:
            env = "[" + ", ".join(f"({v}, {lean_value(x)})" for v, x in values.items()) + "]"
            fs = [(v, p) for v, ps in groups.items() for p in ps]
            s.check(2, "contract_satisfiable", f"({lean_facts(fs)} : List Fact).all (·.check {env})", True, node=label)

    # Layer 2: contracts on every path
    s.check(2, "invariant_starts", "initOk w cert", all(entailed(wf.params, f) for f in inv[wf.entry]))
    for n in wf.nodes:
        ctx = inv.get(n["index"], [])
        for f in n["pre"]:
            ok = entailed(ctx, f)
            s.check(2, "precondition", f"entailed (cert.get {n['index']}) ⟨{f[0]}, {lean_pred(f[1])}⟩", ok,
                    "not guaranteed on every path: " + show(f, ids), show(f, ids), node=n["name"],
                    **({} if ok else {"available": [show(g, ids) for g in known.get(n['index'], [])][:30]}))
        if n["index"] in inv:
            good = all(entailed(after(n, ctx), f) for a, b in wf.edges if a == n["index"] for f in inv[b])
            s.check(2, "invariant_preserved", f"edgeOk w cert n{n['index']}", good, node=n["name"])

    # Layer 2: graph-level requirements
    for g in wf.goals:
        makers = [n["index"] for n in wf.nodes if g["name"] in n["achieves"]]
        S = reach_avoiding(wf.edges, wf.entry, makers)
        hit = [name(x) for x in wf.exits if x in S]
        s.check(2, "goal_on_every_path", f"cutOk E {makers} {S} {wf.entry} {wf.exits}", not hit,
                f"goal {g['name']!r} can be skipped: exit {hit} is reachable without achieving it",
                f"goal {g['name']!r}", goal=g["name"])
        checkers = [n["index"] for n in wf.nodes if g["name"] in n["verifies"]]
        for m in makers if g.get("verified") else []:
            cut = [c for c in checkers if c != m]   # a step does not verify itself
            S = reach_avoiding(wf.edges, m, cut)
            hit = [name(x) for x in wf.exits if x in S]
            s.check(2, "verified_before_exit", f"cutOk E {cut} {S} {m} {wf.exits}", not hit,
                    f"goal {g['name']!r} achieved at {name(m)!r} can reach exit {hit} without a separate verifying step",
                    f"goal {g['name']!r}", node=name(m), goal=g["name"])
        if g.get("retry"):
            if not checkers:
                s.note(2, "retry_possible", "failed", f"goal {g['name']!r} has no verifying step to retry from", goal=g["name"])
            for c in checkers:
                path = walk(wf.edges, c, set(makers), proper=True)
                if path is None:
                    s.note(2, "retry_possible", "failed", f"no path from verifier {name(c)!r} back to a step achieving "
                           f"{g['name']!r}", node=name(c), goal=g["name"])
                else:
                    s.check(2, "retry_possible", f"walkOk E {c} {path} {path[-1]}", True, node=name(c), goal=g["name"])
    for group in wf.independent:
        problems = []
        for i in group:
            n = wf.nodes[i]
            if n["context"] != "task":
                problems.append(f"{n['name']!r} sees the conversation history")
            for j in group:
                shared = {f[0] for f in n["pre"]} & set(wf.nodes[j]["write_ids"])
                if i != j and shared:
                    problems.append(f"{n['name']!r} reads {sorted(ids.names[v][1] for v in shared)} written by {name(j)!r}")
        s.note(2, "independent_steps", "failed" if problems else "passed", "; ".join(problems), nodes=[name(i) for i in group])

    static_ok = not any(i["status"] == "failed" for i, _, _ in s.items)
    if static_ok:
        s.extra.append(("workflow_sound",
                        "theorem cert_ok : certOk w cert = true := by decide +kernel\n"
                        "theorem workflow_sound (C : Nat → Value → Prop) (n : Node) (e : Env) (r : Reach C w n e) :\n"
                        "    AllHold C n.pre e := sound cert_ok r"))
    claims = sorted({(where, show(f, ids)) for where, fs in [("parameters", wf.params)]
                     + [(n["name"], n["post"]) for n in wf.nodes] for f in fs if has_claim(f[1])})

    trace = check_trajectory(s, wf, trajectory) if trajectory is not None else None
    result = s.run()
    checks = [i for i, _, _ in s.items]
    out = {"mode": "workflow", "checks": checks, "axioms": result["axioms"], "static_ok": static_ok, "trajectory": trace,
           "claims": [{"node": a, "claim": b} for a, b in claims], "lean_sources": {"Check.lean": result["source"]}}
    if result["status"] == "inconclusive":
        for c in checks:
            if c["engine"] == "lean kernel":
                c["status"] = "inconclusive"
        return {**out, "verdict": "inconclusive", "summary": "Lean ran out of time or memory before confirming the checks."}
    if any(c["status"] == "failed" for c in checks):
        first = next(c for c in checks if c["status"] == "failed")
        bad = trace["first_failure"] if static_ok and trace else None
        return {**out, "verdict": "rejected", "summary":
                f"The run breaks the workflow's contract at step {bad['step']} ({bad['node']}): {bad['detail']}" if bad
                else f"The workflow fails {first['name']}" + (f" at {first['node']!r}" if first.get("node") else "") + f": {first['detail']}"}
    if claims:
        return {**out, "verdict": "verified_needs_review", "summary":
                f"Every Lean check passed. {len(claims)} natural-language claim(s) are assumed and need a human."}
    return {**out, "verdict": "verified", "summary": "Every check passed, assuming each step meets its declared contract."
            if trace is None else "Every check passed, and the recorded run meets every contract."}


def check_trajectory(s, wf, t):
    """Layer 3: did this run follow the graph and honour each contract? Localizes the first failure."""
    ids = wf.ids
    if (not isinstance(t, dict) or set(t) - {"initial", "steps", "complete"} or not isinstance(t.get("initial", {}), dict)
            or not isinstance(t.get("steps"), list) or not 1 <= len(t["steps"]) <= MAX_STEPS
            or not isinstance(t.get("complete", True), bool)):
        raise SpecError(f"trajectory is {{initial, steps, complete?}} with 1-{MAX_STEPS} steps")
    state, first, skipped, claims = {}, None, 0, []

    def record(ok, kind, detail, step, node):
        nonlocal first
        if not ok and first is None:
            first = {"step": step, "node": node, "kind": kind, "detail": detail}

    def facts(fs, kind, step, node, blame):
        nonlocal skipped
        for f in fs:
            if ids.names[f[0]][0] != "var":
                skipped += 1            # conversation history is not recorded
            elif has_claim(f[1]):
                claims.append({"step": step, "node": node, "claim": show(f, ids)})
            else:
                v = f[0]
                env = f"[({v}, {lean_value(state[v])})]" if v in state else "[]"
                ok = v in state and check_value(f[1], state[v])
                s.check(3, kind, f"Fact.check ⟨{v}, {lean_pred(f[1])}⟩ {env}", ok, f"{blame}: {show(f, ids)}",
                        show(f, ids), node=node, step=step)
                record(ok, kind, f"{blame}: {show(f, ids)}", step, node)

    state = {ids("var", k): encode(v, ids) for k, v in t.get("initial", {}).items()}
    facts(wf.params, "initial_state", 0, "parameters", "initial value does not satisfy")
    previous = None
    for k, step in enumerate(t["steps"], 1):
        if (not isinstance(step, dict) or set(step) - {"node", "writes"} or step.get("node") not in wf.by_name
                or not isinstance(step.get("writes", {}), dict)):
            raise SpecError(f"trajectory step {k} is {{node, writes?}} with a known node")
        n = wf.by_name[step["node"]]
        i = n["index"]
        ok = i == wf.entry if previous is None else (previous, i) in wf.edges
        detail = f"the workflow has no transition to {n['name']!r} here"
        s.check(3, "follows_graph", f"{i} == w.entry" if previous is None else f"E.contains ({previous}, {i})", ok,
                detail, node=n["name"], step=k)
        record(ok, "follows_graph", detail, k, n["name"])
        facts(n["pre"], "precondition_observed", k, n["name"], "started without")
        updates = {ids("var", key): encode(v, ids) for key, v in step.get("writes", {}).items()}
        stray = [v for v in updates if v not in n["write_ids"]]
        detail = f"wrote undeclared variables {sorted(ids.names[v][1] for v in stray)}"
        s.check(3, "writes_only_declared", f"({list(updates)} : List Nat).all (({n['write_ids']} : List Nat).contains ·)",
                not stray, detail, node=n["name"], step=k)
        record(not stray, "writes_only_declared", detail, k, n["name"])
        state.update(updates)
        facts(n["post"], "postcondition_observed", k, n["name"], "did not deliver")
        previous = i
    if t.get("complete", True):
        ok = previous in wf.exits
        detail = f"the run stopped at {wf.nodes[previous]['name']!r}, which is not an exit"
        s.check(3, "reaches_exit", f"({wf.exits} : List Nat).contains {previous}", ok, detail,
                node=wf.nodes[previous]["name"], step=len(t["steps"]))
        record(ok, "reaches_exit", detail, len(t["steps"]), wf.nodes[previous]["name"])
    return {"steps": len(t["steps"]), "first_failure": first, "claims_to_review": claims, "unobservable_facts": skipped}


# ---- canaries ----

def _wf(nodes, edges, **k):
    return {"nodes": nodes, "edges": edges, **k}


_SRC = {"id": "a", "writes": ["x"], "ensures": {"x": {"fields": {"snippets": "list"}}}}
_LIN = [["a", "b"]]
CANARIES = {
    "accepts_sound": (_wf([_SRC, {"id": "b", "requires": {"x": {"fields": {"snippets": "list"}}}}], _LIN), None, "verified", None),
    "rejects_schema_mismatch": (_wf([_SRC, {"id": "b", "requires": {"x": {"fields": {"passages": "list"}}}}], _LIN), None, "rejected", "precondition"),
    "rejects_stale_fact": (_wf([{"id": "a", "writes": ["x"], "ensures": {"x": "integer"}}, {"id": "m", "writes": ["x"]},
                                {"id": "b", "requires": {"x": "integer"}}], [["a", "m"], ["m", "b"]]), None, "rejected", "precondition"),
    "rejects_one_branch_only": (_wf([{"id": "s"}, {"id": "a", "writes": ["x"]}, {"id": "c"}, {"id": "b", "reads": ["x"]}],
                                    [["s", "a"], ["s", "c"], ["a", "b"], ["c", "b"]]), None, "rejected", "precondition"),
    "rejects_lost_context": (_wf([{"id": "a", "gives_info": ["fix"]}, {"id": "b", "context": "task", "needs_info": ["fix"]}], _LIN),
                             None, "rejected", "precondition"),
    "rejects_impossible_promise": (_wf([{"id": "a", "writes": ["x"], "ensures": {"x": ["string", "integer"]}},
                                        {"id": "b", "requires": {"x": "boolean"}}], _LIN), None, "rejected", "contract_satisfiable"),
    "rejects_unverified_goal": (_wf([{"id": "a", "achieves": ["g"], "verifies": ["g"]}, {"id": "b"}], _LIN,
                                    goals=[{"name": "g", "verified": True}]), None, "rejected", "verified_before_exit"),
    "localizes_broken_step": (_wf([{"id": "a", "writes": ["x"], "ensures": {"x": "integer"}}, {"id": "b", "requires": {"x": "integer"}}], _LIN),
                              {"steps": [{"node": "a", "writes": {"x": "oops"}}, {"node": "b"}]}, "rejected", "postcondition_observed"),
}


def run_canaries(lean):
    results = []
    for name, (spec, trajectory, expected, at) in CANARIES.items():
        out = check_workflow(lean, spec, trajectory)
        first = next((c["name"] for c in out["checks"] if c["status"] == "failed"), None)
        results.append({"name": name, "expected": f"{expected} at {at}", "got": f"{out['verdict']} at {first}",
                        "ok": out["verdict"] == expected and first == at})
    # Lean must refuse a false certificate, so a silent or stubbed Lean cannot pass.
    s = Session(lean, "")
    s.check(1, "false", "walkOk [(0, 1)] 1 [0] 0", True)
    try:
        s.run()
        refused = False
    except CheckerDisagreement:
        refused = True
    results.append({"name": "lean_refuses_false_certificate", "expected": "refused", "got": "refused" if refused else "accepted", "ok": refused})
    return results
