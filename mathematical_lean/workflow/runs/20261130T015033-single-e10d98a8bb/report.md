# Mathematical research run

Run: `20261130T015033-single-e10d98a8bb`
Mode: **single** · Backend: **openai**
Status: **completed** · Stop reason: formal_target_verified

> Lean certification applies only to the fixed formal target. Agent prose and simulator evidence require separate review.

## Benchmark

Over a field K, two linear measurements with determinant a*d-b*c≠0 identify both unknowns: if a*x+b*y=a*u+b*v and c*x+d*y=c*u+d*v, prove x=u and y=v.

## Agent evaluation by iteration

Scores use separate proof and skeptic rubrics. Provisional findings are not established progress. Lean does not validate a skeptic's diagnosis.

| Iteration | Role | Score | Evidence | Change | Tokens | Seconds |
| --- | --- | ---: | --- | --- | ---: | ---: |
| 1 | CA | 1 | provisional | baseline | 3840 | 10.447 |
| 1 | FA | 3 | lean_kernel | baseline | 3010 | 3.007 |

## Routing for iteration 1

```json
{
  "author": {
    "category": "submission",
    "suggested_action": "formalize",
    "reached_lean": false,
    "status": "rejected"
  },
  "final": {
    "category": "verified",
    "suggested_action": "preserve_proof",
    "reached_lean": true,
    "status": "verified"
  },
  "skeptic": "disabled_in_single_mode"
}
```

FA is certificate construction. Author and formalizer outcomes are scored separately; the prose is not automatically certified.

## Iteration 1

### Claim

Two linear measurements with determinant a*d-b*c ≠ 0 identify both unknowns: if a*x+b*y=a*u+b*v and c*x+d*y=c*u+d*v, then x=u and y=v.

### Assumptions

- K is an arbitrary field satisfying Lean.Grind.Field.
- Use exactly the quantified hypotheses in the fixed Lean target; do not add hypotheses.

### Proposed proof

Let K be a field and consider the equations given:
1. \( a \cdot x + b \cdot y = a \cdot u + b \cdot v \) (Equation 1)
2. \( c \cdot x + d \cdot y = c \cdot u + d \cdot v \) (Equation 2)

We also know that the determinant \( a \cdot d - b \cdot c \neq 0 \). This implies that the linear transformation associated with these equations is injective.

Let's rearrange Equation 1:
\[ a \cdot (x - u) + b \cdot (y - v) = 0 \]\
Since \( a \cdot d - b \cdot c \neq 0 \), we can consider the transformation as represented by the matrix:
\[\begin{pmatrix} a & b \\ c & d \end{pmatrix} \] 
This matrix is invertible as its determinant is non-zero.

If we denote \( z_1 = x - u \) and \( z_2 = y - v \), we have:
\[ a z_1 + b z_2 = 0 \]
This implies that the vector \( \begin{pmatrix} z_1 \\ z_2 \end{pmatrix} \) lies in the kernel of the transformation, which can only be the zero vector due to the injectivity of the transformation represented by the matrix. Therefore, it must be that \( z_1 = 0 \) and \( z_2 = 0 \).

Thus we find that \( x - u = 0 \) and \( y - v = 0 \), hence \( x = u \) and \( y = v \). 

We conclude that if both conditions hold, we have proved \( x = u \) and \( y = v \). Therefore, the statement is verified.

### Lean proof body

```lean
intro K inst a b c d x y u v ha h1 h2
grind
```

### Proof gaps and critique

[]

### Claimed repairs

[]

### Verification

```json
{
  "engine": "lean4",
  "status": "verified",
  "target": "formal_proof",
  "scope": "Only the repository-owned Lean statement; prose and experimental modelling require review.",
  "independently_verified": true,
  "certificate_valid": true,
  "checks": [
    {
      "kind": "lean_kernel",
      "passed": true
    },
    {
      "kind": "axiom_audit",
      "passed": true,
      "axioms": [
        "propext",
        "Classical.choice",
        "Quot.sound"
      ]
    }
  ],
  "gaps": [],
  "summary": "Lean verified the fixed formal target with only standard foundational axioms. This does not solve hidden-vertex recovery or certify the prose/model interpretation.",
  "benchmark_sha256": "72870f6e5b9b05f11aa1f2acb9143e8aa341d4715df2653b4b6c60a5e6fd4ca5",
  "target_id": "bench-two-measurements",
  "formal_target": "MathAILab.MeasurementsGoal",
  "narrative_alignment": {
    "claim_text_matches": false,
    "assumptions_text_match": true,
    "semantic_equivalence": "not_assessed",
    "blocks_formal_check": false
  },
  "target_binding": "repository_owned",
  "source": "import Lean\nnamespace MathAILab\ndef AffineGoal : Prop :=\n  \u2200 (K : Type) [Lean.Grind.Field K] (a b x y : K), a \u2260 0 \u2192 a*x+b=a*y+b \u2192 x=y\ndef MeasurementsGoal : Prop :=\n  \u2200 (K : Type) [Lean.Grind.Field K] (a b c d x y u v : K), a*d-b*c \u2260 0 \u2192 a*x+b*y=a*u+b*v \u2192 c*x+d*y=c*u+d*v \u2192 x=u \u2227 y=v\nend MathAILab\n\nopen MathAILab\nset_option maxHeartbeats 200000\nset_option maxRecDepth 512\ntheorem MathAILab.candidate : MathAILab.MeasurementsGoal := by\n  intro K inst a b c d x y u v ha h1 h2\n  grind\n\n#print axioms MathAILab.candidate\n",
  "source_sha256": "c2907d04dd4571fc264282618d10cce84bf7067a39058b50ea6ffbad6a0983a1",
  "toolchain": {
    "engine": "lean4",
    "required_version": "4.35.0",
    "available": true,
    "executable": "C:\\Users\\kevin\\.elan\\toolchains\\leanprover--lean4---v4.35.0\\bin\\lean.exe",
    "version": "Lean (version 4.35.0, x86_64-w64-windows-gnu, commit eb6cafb7290e8bd5f2937522d8d804f58f02bafc, Release)",
    "reason": null
  },
  "compiler": {
    "return_code": 0,
    "timed_out": false,
    "output_truncated": false,
    "output": "{\"caption\":\"\",\"data\":\"'MathAILab.candidate' depends on axioms: [propext, Classical.choice, Quot.sound]\",\"endPos\":{\"column\":6,\"line\":16},\"fileName\":\"Candidate.lean\",\"isSilent\":false,\"keepFullRange\":false,\"kind\":\"[anonymous]\",\"pos\":{\"column\":0,\"line\":16},\"severity\":\"information\"}\n",
    "elapsed_seconds": 1.0954
  },
  "axioms": [
    "propext",
    "Classical.choice",
    "Quot.sound"
  ]
}
```

**Score: 3 (verified or reviewed).** Lean checked the exact fixed formal target and audited its axioms. This score applies only to that formal statement, not prose or the broader inverse problem.

### CA evaluation

Proof attempt recorded; its correctness is not independently established.

```json
{
  "target_preserved": null,
  "assumptions_preserved": true,
  "prose_proof_submitted": true,
  "lean_proof_submitted": true,
  "proof_changed": null,
  "repair_links": [],
  "claim_text_matches": false,
  "assumptions_text_match": true
}
```

### FA evaluation

Lean checked the exact fixed formal target and audited its axioms. This score applies only to that formal statement, not prose or the broader inverse problem.

```json
{
  "certificate_submitted": true,
  "structured_plan_steps": 6,
  "plan_render_error": null,
  "certificate_origin": "formalizer_with_bounded_search",
  "tool_assisted": true,
  "author_prose_unchanged": true,
  "reached_lean": true,
  "author_verification_status": "rejected",
  "prose_correspondence": "not_assessed"
}
```

## Usage

```json
{
  "input_tokens": 6045,
  "output_tokens": 805,
  "total_tokens": 6850,
  "metadata_missing_calls": 0
}
```

Prompts, raw model responses, simulator results, and errors are in `events.jsonl`. Iteration snapshots are in `iterations.jsonl`. Self-contained agent training records are in `agent_evaluations.jsonl`. Independent reviews are stored separately.
