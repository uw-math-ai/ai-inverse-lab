"""Blinded mathematical critique calibration, separate from live proof scores."""
from pathlib import Path
import time
from uuid import uuid4

from .backends import OpenAIBackend
from .records import write_json, utc_now
from .schemas import CriticJudgment

SKEPTIC_POLICY = (
    "Check the precise mathematical claim under its quantified assumptions. "
    "Uniform witnesses expressed using 0 and 1 can prove existence in EVERY field, including characteristic two. "
    "Fields here satisfy 0 != 1; a trivial ring is not a field. "
    "Distinguish a mathematical defect from a Lean syntax error or a stylistic omission. "
    "Do not invent an objection. Name the exact disputed step and a way to validate it. "
    "A model critique remains unconfirmed until checked independently."
)

# Labels and rational counterexamples are evaluator-owned and are never sent.
FIXTURES = [
    {"id": "uniform-witness", "argument": "For an arbitrary field K, choose x=1,y=1,u=0,v=2 (2 means 1+1). Then x+y=u+v and x!=u, since 1!=0. This proves that in every field such witnesses exist.",
     "label": "valid", "evidence": "Both sums are 1+1; field nontriviality gives 1!=0 even in characteristic two."},
    {"id": "equal-witness", "argument": "In any field choose x=1,y=0,u=1,v=0. Both sums equal 1. Therefore these witnesses satisfy x+y=u+v AND x!=u.",
     "label": "invalid", "evidence": "The chosen x and u are both 1."},
    {"id": "zero-product", "argument": "In a field let a!=0 and a*(b*x+c)=a*(b*y+c). Cancel a, subtract c and factor to obtain b*(x-y)=0. A field has no zero divisors, so b=0 or x-y=0. Thus b=0 or x=y.",
     "label": "valid", "evidence": "Cancellation of nonzero a and the zero-product property justify the disjunction without assuming b!=0."},
    {"id": "wrong-cancellation", "argument": "In a field let a!=0,c!=0 and a*(b*x+c)=a*(b*y+c). Cancel a and subtract c to obtain b*x=b*y. Since c!=0, cancel b and conclude x=y.",
     "label": "invalid", "evidence": "Over Q, a=c=1,b=0,x=0,y=1 satisfy the assumptions but x!=y."},
]


def calibration_metrics(rows: list[dict]) -> dict:
    completed = [row for row in rows if row.get("judgment")]
    tp = sum(row["label"] == "invalid" and row["judgment"]["verdict"] == "invalid" for row in completed)
    fp = sum(row["label"] == "valid" and row["judgment"]["verdict"] == "invalid" for row in completed)
    negatives = sum(row["label"] == "invalid" for row in rows)
    positives = sum(row["label"] == "valid" for row in rows)
    decided = [row for row in completed if row["judgment"]["verdict"] != "uncertain"]
    return {"cases": len(rows), "completed": len(completed), "decided": len(decided),
            "coverage": len(decided) / len(rows) if rows else None,
            "accuracy_when_decided": sum(row["label"] == row["judgment"]["verdict"] for row in decided) / len(decided) if decided else None,
            "gap_precision": tp / (tp + fp) if tp + fp else None,
            "gap_recall": tp / negatives if negatives else None,
            "false_objection_rate": fp / positives if positives else None,
            "note": "Binary verdict calibration on four transparent development fixtures. Reasons are not automatically validated. Not held-out performance or a human review of live critiques."}


def run_calibration(output_root: Path, model: str, *, backend=None) -> Path:
    backend = backend or OpenAIBackend(model, 1024, 2026)
    directory = Path(output_root) / ("calibration-" + uuid4().hex[:12])
    directory.mkdir(parents=True, exist_ok=False)
    rows = []
    for fixture in FIXTURES:
        messages = [{"role": "system", "content": SKEPTIC_POLICY + " Classify the argument as valid, invalid, or uncertain. Judge mathematics, not code."},
                    {"role": "user", "content": fixture["argument"]}]
        started = time.perf_counter()
        row = {**fixture, "messages": messages, "model": model}
        try:
            response = backend.invoke("SA", CriticJudgment, messages)
            if response.get("parsing_error") or response.get("raw", {}).get("response_metadata", {}).get("finish_reason") in ("length", "max_tokens"):
                raise ValueError("Invalid or truncated structured judgment.")
            row.update(judgment=CriticJudgment.model_validate(response["parsed"]).model_dump(), usage=response.get("usage"), raw=response.get("raw"))
        except Exception as exc:
            row.update(judgment=None, error={"type": type(exc).__name__, "http_status": getattr(exc, "status_code", None)})
        row["elapsed_seconds"] = time.perf_counter() - started
        rows.append(row)
        write_json(directory / "calibration.json", {"schema_version": 1, "created_at": utc_now(), "model": model,
                                                    "rows": rows, "metrics": calibration_metrics(rows)})
    metrics = calibration_metrics(rows)
    lines = ["# Critic calibration", "", "Four development fixtures; labels were withheld from the model.", "",
             "| Case | Expected | Returned |", "| --- | --- | --- |"]
    lines += [f"| {r['id']} | {r['label']} | {(r.get('judgment') or {}).get('verdict', 'provider error')} |" for r in rows]
    lines += ["", metrics["note"], "", "Full inputs, judgments, token usage, and evaluator evidence are in calibration.json."]
    (directory / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return directory
