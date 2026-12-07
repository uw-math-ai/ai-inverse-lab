"""Evidence for the parallel-forcing conjecture in workflow/q_parallel_forcing.py.

These tests are evidence, not a proof: the Lean theorem covers sequential forcing.
"""
import random
import unittest

from workflow import hidden_q_reference as ref
from workflow import q_parallel_forcing as par


def grid(m, n):
    return ([(r*n+c, r*n+c+1) for r in range(m) for c in range(n-1)]
            + [(r*n+c, (r+1)*n+c) for r in range(m-1) for c in range(n)])


class ParallelForcing(unittest.TestCase):
    def test_random_instances_recover_from_2R_plus_1(self):
        shorter = 0
        for w, q, B, forces in ref.instances(seed=21, count=300, sizes=(2, 9)):
            schedule = par.rounds(w, B)
            self.assertIsNotNone(schedule)
            self.assertTrue(par.check(w, q, B, schedule, 2 * len(schedule) + 1))
            shorter += len(schedule) < len(forces)
        self.assertGreater(shorter, 30)

    def test_graph_families(self):
        rng = random.Random(4)
        cases = [('3x3 grid', 9, grid(3, 3), [0, 3, 6], 2),
                 ('3x5 grid', 15, grid(3, 5), [0, 5, 10], 4),
                 ('cycle C8', 8, [(i, (i+1) % 8) for i in range(8)], [0, 1], 3),
                 ('path P7', 7, [(i, i+1) for i in range(6)], [0], 6)]
        for name, N, edges, B, expected_rounds in cases:
            with self.subTest(name):
                w = ref.weighted_graph(N, edges, rng)
                q = ref.random_potential(w, rng)
                schedule = par.rounds(w, B)
                self.assertEqual(len(schedule), expected_rounds)
                self.assertTrue(par.check(w, q, B, schedule, 2 * expected_rounds + 1))


if __name__ == '__main__':
    unittest.main()
