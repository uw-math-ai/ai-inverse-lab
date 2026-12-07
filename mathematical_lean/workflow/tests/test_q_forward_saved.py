"""Exercise the inverse with the actual saved forward-simulation tensor."""
import json
from fractions import Fraction
from pathlib import Path
import unittest

from workflow.q_zero_forcing import first_passage, recover


SAVED = Path(__file__).resolve().parents[2] / "forwardSimulation" / "default-run.json"


class SavedForwardRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.saved = json.loads(SAVED.read_text(encoding="utf-8"))
        cls.observed = cls.saved["observed"]
        cls.n = len(cls.saved["config"]["q"])
        cls.weights = [[Fraction(0) for _ in range(cls.n)] for _ in range(cls.n)]
        weight = Fraction(cls.saved["graph"]["edge_weight"])
        for u, v in cls.saved["graph"]["edges"]:
            cls.weights[u][v] = cls.weights[v][u] = weight
        cls.truth = [Fraction(q) for q in cls.saved["config"]["q"]]

    def observations(self, key, horizon):
        return {
            (x, y): [self.saved[key][t][i][j] for t in range(horizon)]
            for i, x in enumerate(self.observed)
            for j, y in enumerate(self.observed)
        }

    def test_saved_exact_tensor_matches_independent_rational_forward(self):
        saved = self.observations("r_exact", 17)
        generated = first_passage(self.weights, self.truth, self.observed, 17)
        for pair, values in saved.items():
            self.assertEqual([Fraction(v) for v in values], generated[pair])

    def test_all_available_exact_horizons_and_error_bounds(self):
        for T in range(1, 10):
            with self.subTest(T=T):
                answer = recover(
                    self.weights,
                    self.observed,
                    {x: self.truth[x] for x in self.observed},
                    self.observations("r_exact", 2 * T - 1), T,
                )
                self.assertEqual(len(answer["trace"]), min(T - 1, self.n - len(self.observed)))
                self.assertTrue(all(answer["estimate"][x] == self.truth[x]
                                    for x in answer["recovered_vertices"]))
                error = sum((answer["estimate"][x] - self.truth[x]) ** 2
                            for x in range(self.n) if x not in self.observed)
                self.assertLessEqual(error, answer["squared_l2_error_bound"])
                self.assertEqual(answer["full_recovery"], T >= 6)

    def test_nonzero_potential_on_saved_graph(self):
        q = [(1 - sum(self.weights[x])) * Fraction((3 * x + 1) % 7, 8)
             for x in range(self.n)]
        observations = first_passage(self.weights, q, self.observed, 17)
        answer = recover(self.weights, self.observed,
                         {x: q[x] for x in self.observed}, observations, 9)
        self.assertEqual([answer["estimate"][x] for x in range(self.n)], q)

    def test_saved_empirical_tensor_is_rejected_as_inexact(self):
        with self.assertRaisesRegex(ValueError, "Boundary moments are not symmetric"):
            recover(self.weights, self.observed,
                    {x: self.truth[x] for x in self.observed},
                    self.observations("r_empirical", 17), 9)


if __name__ == "__main__":
    unittest.main()
