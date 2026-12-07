"""Reproducible exact-data scale checks for the hidden-q inverse algorithm."""
from fractions import Fraction as F
import json
from pathlib import Path
from time import perf_counter

from .q_zero_forcing import first_passage, recover


CASES = (
    ("path-8", 8, [(x, x + 1) for x in range(7)], [0]),
    ("path-16", 16, [(x, x + 1) for x in range(15)], [0]),
    ("path-24", 24, [(x, x + 1) for x in range(23)], [0]),
    ("ladder-2x6", 12,
     [(x, x + 1) for x in range(5)] +
     [(x + 6, x + 7) for x in range(5)] +
     [(x, x + 6) for x in range(6)], list(range(6))),
    ("ladder-2x10", 20,
     [(x, x + 1) for x in range(9)] +
     [(x + 10, x + 11) for x in range(9)] +
     [(x, x + 10) for x in range(10)], list(range(10))),
)


def run():
    results = []
    for name, n, edges, B in CASES:
        weights = [[F(0) for _ in range(n)] for _ in range(n)]
        for x, y in edges:
            weights[x][y] = weights[y][x] = F(1, 8)
        capacity = [1 - sum(weights[x]) for x in range(n)]
        q = [capacity[x] * F((3 * x + 1) % 7, 8) for x in range(n)]
        hidden = n - len(B)
        full_T = hidden + 1
        started = perf_counter()
        observations = first_passage(weights, q, B, 2 * full_T - 1)
        forward_seconds = perf_counter() - started
        for label, T in (("partial", max(2, full_T // 2)), ("full", full_T)):
            horizon = 2 * T - 1
            data = {pair: series[:horizon] for pair, series in observations.items()}
            started = perf_counter()
            answer = recover(weights, B, {x: q[x] for x in B}, data, T)
            inverse_seconds = perf_counter() - started
            error = sum((answer["estimate"][x] - q[x]) ** 2
                        for x in range(n) if x not in B)
            recovered_correct = all(answer["estimate"][x] == q[x]
                                    for x in answer["recovered_vertices"])
            passed = (recovered_correct and error <= answer["squared_l2_error_bound"]
                      and answer["full_recovery"] == (label == "full")
                      and len(answer["trace"]) == min(T - 1, hidden))
            results.append({
                "case": name, "mode": label, "vertices": n, "observed_vertices": len(B),
                "hidden_vertices": hidden, "T": T, "horizon": horizon,
                "observation_values": horizon * len(B) ** 2,
                "recovered_hidden": len(answer["trace"]),
                "unrecovered_vertices": answer["unrecovered_vertices"],
                "actual_squared_error": str(error),
                "squared_error_bound": str(answer["squared_l2_error_bound"]),
                "forward_seconds": round(forward_seconds, 4),
                "inverse_seconds": round(inverse_seconds, 4),
                "passed": passed,
            })
            if not passed:
                raise AssertionError(results[-1])
    return results


def main():
    destination = Path(__file__).parent / "runs" / "q-large-validation-20261206"
    destination.mkdir(parents=True, exist_ok=True)
    results = run()
    (destination / "results.json").write_text(
        json.dumps({"method": "exact rational forward data; hidden q withheld from inverse",
                    "weight": "1/8", "potential_rule": "capacity[x] * ((3*x+1)%7)/8",
                    "results": results}, indent=2) + "\n", encoding="utf-8")
    lines = ["# Larger hidden-q reconstruction tests", "",
             "Ten exact-data reconstructions passed: five graph families, each at a partial and full horizon.", "",
             "The inverse received only graph weights, observed vertices, observed q, and first-hit data. "
             "The hidden q values were used only to generate data and evaluate estimates. "
             "All arithmetic was rational. Edge weights were 1/8 and "
             "q[x] = capacity[x] * ((3*x+1)%7)/8, giving nonzero hidden potentials.", "",
             "| Graph | Vertices | Observed | T | Values supplied | Hidden recovered | Squared error | Bound | Inverse time (s) |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for r in results:
        lines.append(f"| {r['case']} ({r['mode']}) | {r['vertices']} | {r['observed_vertices']} | "
                     f"{r['T']} | {r['observation_values']} | {r['recovered_hidden']}/{r['hidden_vertices']} | "
                     f"{r['actual_squared_error']} | {r['squared_error_bound']} | {r['inverse_seconds']} |")
    lines += ["", "The full-horizon cases recovered every q coordinate exactly. "
              "At partial horizons, recovered coordinates were exact and the measured squared error met the stated bound.", "",
              "These tests exercise larger exact-data inputs, up to 24 vertices and 47 time steps. "
              "They do not test stability under Monte Carlo noise or establish performance for substantially larger graphs. "
              "The saved empirical tensor from forwardSimulation is rejected by the algorithm's exact symmetry check.", "",
              "[Machine-readable results](results.json) · [Reproducible validation code](../../q_large_validation.py)"]
    (destination / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"cases": len(results), "passed": sum(r["passed"] for r in results),
                      "max_vertices": max(r["vertices"] for r in results),
                      "max_observation_values": max(r["observation_values"] for r in results),
                      "report": str((destination / "report.md").resolve())}, indent=2))


if __name__ == "__main__":
    main()
