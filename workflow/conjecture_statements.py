"""A small, non-executable algebra language for generated, frozen statements."""
import ast
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import itertools
import json
import random
import re
from typing import Literal

from pydantic import Field, create_model

from .schemas import StructuredModel, LeanStep, Formalization
from .proof_language import public_language
from .records import digest
from .verification import _compile, _axioms, _proof_error, _LeanReceipt, lean_status, STANDARD_AXIOMS

VARIABLES = ("a", "b", "c", "d", "x", "y", "u", "v")


class Relation(StructuredModel):
    left: str = Field(min_length=1, max_length=300)
    relation: Literal["eq", "ne"]
    right: str = Field(min_length=1, max_length=300)


class ConjectureDraft(StructuredModel):
    title: str = Field(min_length=1, max_length=160)
    claim: str = Field(min_length=1, max_length=6000)
    assumptions: list[Relation] = Field(max_length=6)
    conclusions: list[Relation] = Field(min_length=1, max_length=3)
    motivation: str = Field(min_length=1, max_length=4000)
    proof_idea: str = Field(max_length=4000)
    possible_failure: str = Field(max_length=4000)


class ConjectureBatch(StructuredModel):
    candidates: list[ConjectureDraft] = Field(min_length=1, max_length=3)


class FollowupBatch(StructuredModel):
    candidates: list[ConjectureDraft] = Field(min_length=1, max_length=1)


class StatementReview(StructuredModel):
    alignment: Literal["aligned", "mismatch", "uncertain"]
    worth_pursuing: bool
    explanation: str = Field(min_length=1, max_length=5000)
    objection: str = Field(max_length=3000)
    proposed_test: str = Field(max_length=3000)
    novelty: Literal["not_assessed", "appears_standard", "uncertain"]


class StatementEncoding(StructuredModel):
    supported: bool
    assumptions: list[Relation] = Field(max_length=6)
    conclusions: list[Relation] = Field(min_length=1, max_length=3)
    symbol_mapping: list[str] = Field(max_length=8)
    explanation: str = Field(min_length=1, max_length=4000)


class LemmaApplication(StructuredModel):
    result_name: str = Field(min_length=1, max_length=40)
    after_step: int = Field(ge=1, le=60, description="Insert after this original step at a closed top-level boundary, after all required facts are defined and before the main goal is closed. A nested have is available after its last proof step, not its header.")
    scalar_arguments: list[str] = Field(max_length=8)
    hypothesis_proofs: list[str] = Field(max_length=6)


class RepairIntent(StructuredModel):
    diagnostic: str = Field(min_length=1, max_length=1200)
    cause: str = Field(min_length=1, max_length=1600)
    change: str = Field(min_length=1, max_length=1600)
    expected_check: str = Field(min_length=1, max_length=1200)


class ConjectureProof(StructuredModel):
    argument: str = Field(max_length=12000)
    steps: list[LeanStep] = Field(max_length=60)
    unresolved: list[str] = Field(max_length=10)
    claimed_lemma_use: str = Field(max_length=3000)
    applications: list[LemmaApplication] = Field(default_factory=list, max_length=2)
    repair_intent: RepairIntent | None = None


class ConjectureFormalization(Formalization):
    applications: list[LemmaApplication] = Field(default_factory=list, max_length=2)
    repair_intent: RepairIntent | None = None


def proof_schema(base, parent_packet=None):
    """Provider schema comes from the actual checked signature, never a template proof."""
    fields = {"repair_intent": (RepairIntent, Field(...))}
    if parent_packet:
        application = create_model("CheckedLemmaApplication", __base__=LemmaApplication,
            result_name=(str, Field(min_length=1, max_length=40, pattern=r"^[A-Za-z][A-Za-z0-9_]*$")),
            scalar_arguments=(list[str], Field(min_length=len(parent_packet["variables"]), max_length=len(parent_packet["variables"]))),
            hypothesis_proofs=(list[str], Field(min_length=len(parent_packet["assumptions"]), max_length=len(parent_packet["assumptions"]))))
        fields["applications"] = (list[application], Field(min_length=1, max_length=2))
    return create_model("Repair" + base.__name__, __base__=base, **fields)


def application_obligations(applications, parent):
    """Read back model-selected substitutions, without solving or asserting them."""
    from copy import deepcopy
    packet = parent.packet()
    result = []
    for application in applications:
        arguments = application["scalar_arguments"]
        if len(arguments) != len(packet["variables"]):
            continue
        replacements = dict(zip(packet["variables"], map(expression, arguments)))
        class Substitute(ast.NodeTransformer):
            def visit_Name(self, node):
                return deepcopy(replacements.get(node.id, node))
        def render(relation):
            left = lean_expression(Substitute().visit(expression(relation["left"])))
            right = lean_expression(Substitute().visit(expression(relation["right"])))
            return left + (" = " if relation["relation"] == "eq" else " ≠ ") + right
        def substituted(relation):
            return {"left": ast.unparse(Substitute().visit(expression(relation["left"]))),
                    "relation": relation["relation"],
                    "right": ast.unparse(Substitute().visit(expression(relation["right"])))}
        draft = parent.value()["draft"]
        result.append({"result_name": application["result_name"], "after_step": application["after_step"],
                       "obligations": [{"expected_type": render(r), "relation": substituted(r), "supplied_proof": proof}
                            for r, proof in zip(draft["assumptions"], application["hypothesis_proofs"])],
                       "conclusion": [render(r) for r in draft["conclusions"]],
                       "status": "instantiated_types_only_not_verified"})
    return result


def probe_obligations(obligations, frozen, limit=3):
    """Bounded algebra probes; never certify the original target or a local proof name."""
    from copy import deepcopy
    count = 0
    for application in obligations:
        for obligation in application["obligations"]:
            if count >= limit:
                obligation["probe"] = {"status": "not_checked", "reason": "probe_budget"}
                continue
            count += 1
            draft = deepcopy(frozen.value()["draft"])
            draft.update(title="Diagnostic lemma hypothesis", claim=obligation["expected_type"],
                         conclusions=[obligation["relation"]])
            diagnostic = FrozenConjecture.create(draft, {"kind": "assistant", "note": "Automatically derived diagnostic obligation; not a replacement research target."})
            packet = diagnostic.packet()
            proposal = {"certificate": {"kind": "lean4", "target_id": packet["id"], "proof": packet["intro_scaffold"] + "\ngrind"}}
            checked = verify_frozen(proposal, diagnostic)
            obligation["probe"] = {"status": checked["status"], "source_sha256": checked.get("source_sha256"),
                                   "scope": "Consequence of frozen assumptions via grind; does not validate the supplied local proof reference.",
                                   "interpretation": "Verified consequence" if checked["status"] == "verified" else "Not established by this bounded tactic; not a refutation"}
    return obligations


def render_research_plan(steps, applications, parent_packet=None):
    from .formalization import render_plan
    from .proof_language import LOCAL_NAME, FORBIDDEN_WORDS
    from .application_scope import insertion_sites, validate_application
    if applications and parent_packet is None:
        raise ValueError("No checked supporting lemma is available.")
    insertions = {}
    names = set()
    rendered = render_plan(steps).splitlines()
    sites = insertion_sites(steps)
    for application in sorted(applications, key=lambda item: item['after_step']):
        name = application["result_name"]
        index = application["after_step"]
        if not LOCAL_NAME.fullmatch(name) or name in FORBIDDEN_WORDS or name in names:
            raise ValueError("Lemma result names must be distinct simple local names.")
        if not 1 <= index <= len(steps):
            raise ValueError("Lemma application must follow an existing plan step.")
        if len(application["scalar_arguments"]) != len(parent_packet["variables"]):
            raise ValueError("Scalar argument count must match the supporting lemma's ordered variables.")
        if len(application["hypothesis_proofs"]) != len(parent_packet["assumptions"]):
            raise ValueError("Supply one proof reference per supporting-lemma hypothesis.")
        scalar = ["(" + lean_expression(expression(value)) + ")" for value in application["scalar_arguments"]]
        proofs = []
        required = {'K'}
        for value in application['scalar_arguments']:
            required.update(node.id for node in ast.walk(expression(value)) if isinstance(node, ast.Name))
        for value in application["hypothesis_proofs"]:
            if value in ("grind", "assumption"):
                proofs.append("(by " + value + ")")
            elif LOCAL_NAME.fullmatch(value) and value not in FORBIDDEN_WORDS:
                proofs.append(value)
                required.add(value)
            else:
                raise ValueError("Hypothesis proofs must be local names, grind, or assumption.")
        validate_application(application, sites, required, names)
        line = "have " + name + " := MathAILab.lemma0 K " + " ".join(scalar + proofs)
        insertions.setdefault(index, []).append(line)
        names.add(name)
    lines = []
    for index, line in enumerate(rendered, 1):
        lines.append(line)
        lines.extend(insertions.get(index, []))
    return "\n".join(lines)


def expression(text: str) -> ast.expr:
    if len(text) > 300:
        raise ValueError("Expression is too long.")
    try:
        node = ast.parse(text.strip(), mode="eval").body
    except (SyntaxError, ValueError) as exc:
        raise ValueError("Use polynomial expressions with +, -, *, parentheses, and permitted variables.") from exc
    if len(list(ast.walk(node))) > 80:
        raise ValueError("Expression is too complex.")
    def validate(item):
        if isinstance(item, ast.Name) and item.id in VARIABLES:
            return
        if isinstance(item, ast.Constant) and type(item.value) is int and 0 <= item.value <= 9:
            return
        if isinstance(item, ast.UnaryOp) and isinstance(item.op, ast.USub):
            validate(item.operand)
            return
        if isinstance(item, ast.BinOp) and isinstance(item.op, (ast.Add, ast.Sub, ast.Mult)):
            validate(item.left)
            validate(item.right)
            return
        raise ValueError("Only variables a,b,c,d,x,y,u,v, integers 0..9, unary minus, +, -, and * are allowed.")
    validate(node)
    return node


def lean_expression(node: ast.expr) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Constant):
        return str(node.value)
    if isinstance(node, ast.UnaryOp):
        return "(-" + lean_expression(node.operand) + ")"
    op = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*"}[type(node.op)]
    return f"({lean_expression(node.left)} {op} {lean_expression(node.right)})"


def evaluate(node: ast.expr, values: dict[str, Fraction]) -> Fraction:
    if isinstance(node, ast.Name):
        return values[node.id]
    if isinstance(node, ast.Constant):
        return Fraction(node.value)
    if isinstance(node, ast.UnaryOp):
        return -evaluate(node.operand, values)
    a, b = evaluate(node.left, values), evaluate(node.right, values)
    return a + b if isinstance(node.op, ast.Add) else a - b if isinstance(node.op, ast.Sub) else a * b


def normalized(draft: dict) -> dict:
    validated = ConjectureDraft.model_validate(draft).model_dump()
    for group in ("assumptions", "conclusions"):
        for atom in validated[group]:
            for side in ("left", "right"):
                atom[side] = lean_expression(expression(atom[side]))
    return validated


def statement(draft: dict) -> tuple[str, list[str]]:
    draft = normalized(draft)
    used = {n.id for group in ("assumptions", "conclusions") for atom in draft[group]
            for side in ("left", "right") for n in ast.walk(expression(atom[side])) if isinstance(n, ast.Name)}
    names = [name for name in VARIABLES if name in used]
    def relation(atom):
        return f"({atom['left']} {'=' if atom['relation'] == 'eq' else '≠'} {atom['right']})"
    conclusion = " ∧ ".join(relation(atom) for atom in draft["conclusions"])
    body = " → ".join([*(relation(atom) for atom in draft["assumptions"]), "(" + conclusion + ")"])
    quantifiers = "∀ (K : Type) [Lean.Grind.Field K]" + (" (" + " ".join(names) + " : K)" if names else "")
    return quantifiers + ", " + body, names


def screen(draft: dict, limit: int = 1024) -> dict:
    draft = normalized(draft)
    goal, names = statement(draft)
    def holds(atom, values):
        equal = evaluate(expression(atom["left"]), values) == evaluate(expression(atom["right"]), values)
        return equal if atom["relation"] == "eq" else not equal
    values = [Fraction(-2), Fraction(-1), Fraction(-1, 2), Fraction(0), Fraction(1, 2), Fraction(1), Fraction(2)]
    rng = random.Random(2026)
    trials = [dict.fromkeys(names, value) for value in values]
    if len(names) <= 3:
        trials += [dict(zip(names, row)) for row in itertools.product(values, repeat=len(names))]
    else:
        trials += [{name: rng.choice(values) for name in names} for _ in range(limit - len(trials))]
    satisfying = 0
    for index, assignment in enumerate(trials[:limit], 1):
        if all(holds(atom, assignment) for atom in draft["assumptions"]):
            satisfying += 1
            if not all(holds(atom, assignment) for atom in draft["conclusions"]):
                return {"status": "counterexample", "samples": index, "satisfying_samples": satisfying,
                        "witness": {name: str(value) for name, value in assignment.items()},
                        "evidence_kind": "exact_rational_evaluation", "lean_verified": False}
    return {"status": "no_counterexample_found", "samples": min(len(trials), limit),
            "satisfying_samples": satisfying, "witness": None,
            "note": "Finite rational screening is not a proof over arbitrary fields; other characteristics remain unchecked."}


@dataclass(frozen=True)
class FrozenConjecture:
    """Canonical JSON prevents mutable statements from changing after approval."""
    serialized: str
    fingerprint: str

    @classmethod
    def create(cls, draft: dict, review: dict, dependency: str | None = None):
        if review.get("kind") not in ("assistant", "human") or not review.get("note", "").strip():
            raise ValueError("An explicit statement review with provenance and a note is required.")
        value = {"version": 1, "draft": normalized(draft), "review": review, "dependency": dependency}
        return cls(json.dumps(value, sort_keys=True, ensure_ascii=False), digest(value))

    def value(self):
        value = json.loads(self.serialized)
        if digest(value) != self.fingerprint or normalized(value["draft"]) != value["draft"]:
            raise ValueError("Frozen statement fingerprint mismatch.")
        if value.get("version") != 1 or value.get("review", {}).get("kind") not in ("assistant", "human") or not value.get("review", {}).get("note", "").strip():
            raise ValueError("Invalid frozen statement.")
        return value

    def packet(self) -> dict:
        value = self.value()
        draft = value["draft"]
        goal, names = statement(draft)
        identifier = "generated-" + self.fingerprint[:24]
        language = public_language()
        if value["dependency"]:
            language["allowed_identifiers"] = sorted([*language["allowed_identifiers"], "MathAILab.lemma0"])
        return {"id": identifier, "title": draft["title"], "statement": goal,
                "claim_prose": draft["claim"], "assumptions": [f"{a['left']} {'=' if a['relation'] == 'eq' else '≠'} {a['right']}" for a in draft["assumptions"]],
                "variables": names, "fingerprint": self.fingerprint,
                "review": value["review"], "dependency": value["dependency"],
                "intro_scaffold": "intro K inst " + " ".join(names + ["h" + str(i + 1) for i in range(len(draft["assumptions"]))]),
                "verification_contract": {"target_binding": "frozen_generated", "target_id": identifier,
                    "target": "MathAILab.ConjectureGoal", "status": "ready", "proof_language": language,
                    "specification": "import Lean\nnamespace MathAILab\ndef ConjectureGoal : Prop :=\n  " + goal + "\nend MathAILab\n"}}


def verify_frozen(proposal: dict, frozen: FrozenConjecture, supporting: tuple[FrozenConjecture, str] | None = None) -> dict:
    packet = frozen.packet()
    result = {"engine": "lean4", "status": "rejected", "target": "formal_proof", "target_id": packet["id"],
              "formal_target": "MathAILab.ConjectureGoal", "statement_sha256": frozen.fingerprint,
              "target_binding": "frozen_generated", "checks": [], "gaps": [], "independently_verified": False,
              "certificate_valid": False, "scope": "Only the frozen generated statement; relevance and novelty are separate assessments."}
    cert = proposal.get("certificate") or {}
    if cert.get("target_id") != packet["id"] or cert.get("kind") != "lean4":
        return {**result, "gaps": ["Certificate must name the exact frozen target."]}
    definitions = ""
    allowed = frozenset()
    if supporting:
        parent, parent_body = supporting
        if parent.value().get("dependency") is not None:
            return {**result, "gaps": ["This pilot supports one level of checked lemma reuse."]}
        if packet["dependency"] != parent.fingerprint:
            return {**result, "gaps": ["Supporting lemma does not match the frozen dependency."]}
        parent_packet = parent.packet()
        parent_proposal = {"certificate": {"kind": "lean4", "target_id": parent_packet["id"], "proof": parent_body}}
        parent_check = verify_frozen(parent_proposal, parent)
        if parent_check["status"] != "verified":
            return {**result, "gaps": ["The supporting lemma failed a fresh check."]}
        goal, _ = statement(parent.value()["draft"])
        definitions = "theorem MathAILab.lemma0 : " + goal + " := by\n" + "\n".join("  " + line for line in parent_body.splitlines()) + "\n"
        allowed = frozenset({"MathAILab.lemma0"})
    elif packet["dependency"]:
        return {**result, "gaps": ["The frozen supporting lemma must be supplied and rechecked."]}
    error = _proof_error(cert.get("proof"), extra_identifiers=allowed)
    if error:
        return {**result, "gaps": [error]}
    body = "\n".join("  " + line for line in cert["proof"].strip().splitlines())
    source = (packet["verification_contract"]["specification"] + "\n" + definitions +
              "set_option maxHeartbeats 200000\nset_option maxRecDepth 512\n" +
              "theorem MathAILab.candidate : MathAILab.ConjectureGoal := by\n" + body +
              "\n#print axioms MathAILab.candidate\n" + ("#print MathAILab.candidate\n" if supporting else ""))
    compiler = lean_status()
    result.update(source=source, source_sha256=hashlib.sha256(source.encode()).hexdigest(), toolchain=compiler)
    if not compiler["available"]:
        return {**result, "status": "unavailable", "gaps": [compiler["reason"]]}
    checked = _compile(source, compiler["executable"])
    result["compiler"] = checked
    if checked["timed_out"] or checked["output_truncated"]:
        return {**result, "status": "inconclusive", "gaps": ["Compiler limit reached."]}
    if checked["return_code"]:
        return {**result, "status": "failed", "gaps": ["The submitted proof did not close the frozen statement."]}
    axioms = _axioms(checked["output"])
    if axioms is None or set(axioms) - STANDARD_AXIOMS:
        return {**result, "gaps": ["Axiom audit failed."]}
    proof_prints = []
    for line in checked["output"].splitlines():
        try:
            message = json.loads(line)
            if message.get("severity") == "information" and ":=" in message.get("data", ""):
                proof_prints.append(message["data"].split(":=", 1)[1])
        except ValueError:
            pass
    referenced = any(re.search(r"\bMathAILab\.lemma0\b", text) for text in proof_prints)
    result.update(status="verified", certificate_valid=True, independently_verified=True, axioms=axioms,
                  reused_lemma_in_printed_term=referenced,
                  checks=[{"kind": "lean_kernel", "passed": True}, {"kind": "axiom_audit", "passed": True, "axioms": axioms}],
                  summary="Lean verified the exact frozen generated statement. Novelty and usefulness are not certified.")
    return _LeanReceipt(result, proposal)
