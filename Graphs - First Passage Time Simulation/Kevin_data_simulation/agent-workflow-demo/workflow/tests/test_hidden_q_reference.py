"""Exact tests of MathAILab.HiddenQRecoveryGoal and its Python implementation.

The Lean proof is checked by workflow.check_hidden_q. These tests check that the
proved statement means what it is meant to mean: the specification's definitions
agree with independent ground truth, the conclusions hold on concrete instances,
each main hypothesis is needed, and q_zero_forcing.py computes the same estimate
as the Lean definitions. Mutation tests confirm the checks can fail.
"""
from fractions import Fraction as F
import random
import unittest
from unittest import mock

from workflow import hidden_q_reference as ref
from workflow import q_zero_forcing as impl


def path(N, weight=F(1, 3)):
    w = [[F(0)] * N for _ in range(N)]
    for i in range(N - 1):
        w[i][i + 1] = w[i + 1][i] = weight
    return w


def check_goal(test, w, q, B, forces, T, junk=None):
    """Assert all three conclusions of HiddenQRecoveryGoal plus the moment invariant."""
    N = len(w)
    H = 2 * T - 1
    exact = ref.observations(w, q, B, H)
    data = exact if junk is None else (
        lambda n, x, y: exact(n, x, y) if (1 <= n <= H and x in B and y in B) else junk(n, x, y))
    known_q = [q[x] if x in B else F(-7, 3) for x in range(N)]  # off-B values must be ignored
    test.assertTrue(ref.valid_forcing(w, B, forces))
    C, M = ref.recovered_state(w, B, data, T, forces)
    horizon = H - 2 * len(forces[:T - 1])
    powers = ref.matrix_powers(ref.kernel(w, q), horizon)
    for n in range(horizon + 1):
        for x in C:
            for y in C:
                test.assertEqual(M(n, x, y), powers[n][x][y], f'moment invariant n={n} x={x} y={y}')
    qhat = ref.estimate(w, B, known_q, data, T, forces)
    test.assertTrue(all(qhat[x] == q[x] for x in C), 'recovered vertices are exact')
    test.assertLessEqual(ref.squared_error(B, qhat, q), ref.remaining_bound(w, C))
    if len(forces) < T:
        test.assertEqual(qhat, q, 'full recovery')
    test.assertEqual(len(C), len(B) + min(T - 1, len(forces)))
    return len(C) == N


class SpecificationMeaning(unittest.TestCase):
    def test_first_hit_recursion_equals_path_enumeration(self):
        for w, q, B, _ in ref.instances(seed=11, count=25, sizes=(2, 5)):
            P = ref.kernel(w, q)
            table = ref.first_hit_table(P, 5)
            for n in range(1, 6):
                for x in range(len(w)):
                    for y in range(len(w)):
                        self.assertEqual(table[n][x][y], ref.first_hit_brute_force(P, n, x, y))

    def test_boundary_moments_are_matrix_powers(self):
        for w, q, B, _ in ref.instances(seed=12, count=40):
            H = 7
            M = ref.boundary_moment(B, ref.observations(w, q, B, H))
            powers = ref.matrix_powers(ref.kernel(w, q), H)
            for n in range(H + 1):
                for x in B:
                    for y in B:
                        self.assertEqual(M(n, x, y), powers[n][x][y])


class RecoveryGoal(unittest.TestCase):
    def test_random_instances_every_horizon(self):
        rng = random.Random(1)
        full = partial = 0
        for w, q, B, forces in ref.instances(seed=1, count=150):
            for T in range(1, len(forces) + 3):
                junk = None
                if rng.random() < 0.5:
                    offset = rng.randint(-500, 500)
                    junk = lambda n, x, y, o=offset: F(o + 3 * n + x - y, 7)
                if check_goal(self, w, q, B, forces, T, junk):
                    full += 1
                else:
                    partial += 1
        self.assertGreater(full, 100)
        self.assertGreater(partial, 50)

    def test_graph_families(self):
        rng = random.Random(5)
        cycle = lambda n: [(i, (i + 1) % n) for i in range(n)]
        grid = ([(r * 3 + c, r * 3 + c + 1) for r in range(3) for c in range(2)]
                + [(r * 3 + c, (r + 1) * 3 + c) for r in range(2) for c in range(3)])
        complete = lambda n: [(a, b) for a in range(n) for b in range(a + 1, n)]
        cases = [
            ('cycle C6, adjacent pair', 6, cycle(6), [0, 1]),
            ('3x3 grid, one column', 9, grid, [0, 3, 6]),
            ('two triangles sharing an edge', 4, [(0, 1), (1, 2), (0, 2), (1, 3), (2, 3)], [0, 1]),
            ('complete K5, four observed', 5, complete(5), [0, 1, 2, 3]),
            ('star, all leaves but one', 5, [(0, i) for i in range(1, 5)], [1, 2, 3]),
            ('everything observed', 4, cycle(4), [0, 1, 2, 3]),
        ]
        for name, N, edges, B in cases:
            with self.subTest(name):
                w = ref.weighted_graph(N, edges, rng)
                q = ref.random_potential(w, rng)
                forces = ref.random_forcing(w, B, rng)
                self.assertIsNotNone(forces)
                self.assertTrue(check_goal(self, w, q, B, forces, len(forces) + 1))

    def test_non_zero_forcing_sets_are_rejected(self):
        rng = random.Random(6)
        cycle6 = ref.weighted_graph(6, [(i, (i + 1) % 6) for i in range(6)], rng)
        star = ref.weighted_graph(5, [(0, i) for i in range(1, 5)], rng)
        self.assertIsNone(ref.random_forcing(cycle6, [0, 3], rng))
        self.assertIsNone(ref.random_forcing(star, [0], rng))


class HypothesesAreNeeded(unittest.TestCase):
    def test_horizon_is_tight_on_three_vertex_path(self):
        w = path(3)
        a = ref.first_hit_table(ref.kernel(w, [F(1, 10), F(1, 5), F(0)]), 5)
        b = ref.first_hit_table(ref.kernel(w, [F(1, 10), F(1, 5), F(1, 3)]), 5)
        self.assertTrue(all(a[n][0][0] == b[n][0][0] for n in range(1, 4)))
        self.assertTrue(any(a[n][0][0] != b[n][0][0] for n in (4, 5)))

    def test_symmetry_is_needed(self):
        w = path(3)
        w[1][2] = F(1, 4)  # w[2][1] stays 1/3
        q = [F(1, 10), F(1, 6), F(1, 7)]
        B, forces, T = [0], [(0, 1), (1, 2)], 3
        self.assertNotEqual(ref.estimate(w, B, q, ref.observations(w, q, B, 5), T, forces), q)

    def test_zero_forcing_is_needed(self):
        third = F(1, 3)
        w = [[F(0), third, third], [third, F(0), F(0)], [third, F(0), F(0)]]
        a = ref.first_hit_table(ref.kernel(w, [F(0), F(1, 5), F(1, 2)]), 15)
        b = ref.first_hit_table(ref.kernel(w, [F(0), F(1, 2), F(1, 5)]), 15)
        self.assertTrue(all(a[n][0][0] == b[n][0][0] for n in range(1, 16)))

    def test_admissible_potential_is_needed_for_error_bound(self):
        w = path(3)
        q = [F(0), F(0), F(5)]
        B, forces, T = [0], [(0, 1), (1, 2)], 1
        data = ref.observations(w, q, B, 1)
        C, _ = ref.recovered_state(w, B, data, T, forces)
        qhat = ref.estimate(w, B, q, data, T, forces)
        self.assertGreater(ref.squared_error(B, qhat, q), ref.remaining_bound(w, C))


class ChecksCanFail(unittest.TestCase):
    """Deliberate bugs in the reconstruction must be caught by check_goal."""

    def assert_caught(self, target, replacement):
        with mock.patch.object(ref, target, replacement):
            with self.assertRaises(AssertionError):
                for w, q, B, forces in ref.instances(seed=3, count=60):
                    for T in range(1, len(forces) + 2):
                        check_goal(self, w, q, B, forces, T)

    def test_dropping_known_row_diagonal_is_caught(self):
        self.assert_caught('known_row', lambda w, M, u, t: w[u][t])

    def test_perturbed_cross_moments_are_caught(self):
        original = ref.cross_entry
        self.assert_caught('cross_entry', lambda *args: original(*args) * F(101, 100))

    def test_forcing_beyond_horizon_is_caught(self):
        def overreach(w, B, data, T, forces):
            moments = ref.boundary_moment(B, ref.truncate_data(B, 2 * T - 1, data))
            return ref.propagate(w, B, moments, forces[:T])
        self.assert_caught('recovered_state', overreach)


class ImplementationMatchesSpecification(unittest.TestCase):
    def test_q_zero_forcing_equals_lean_estimate(self):
        compared = 0
        for w, q, B, _ in ref.instances(seed=7, count=100):
            if len(B) == len(w):
                continue
            try:
                impl.validated_graph(w, B)
            except ValueError:
                continue
            sequence, stuck = impl.forcing_sequence(w, sorted(B))
            if stuck:
                continue
            for T in range(1, len(sequence) + 3):
                observed = impl.first_passage(w, q, B, 2 * T - 1)
                result = impl.recover(w, B, {b: q[b] for b in B}, observed, T)
                data = ref.observations(w, q, B, 2 * T - 1)
                for x in B:
                    for y in B:
                        self.assertEqual(observed[x, y], [data(n, x, y) for n in range(1, 2 * T)])
                expected = ref.estimate(w, sorted(B), q, data, T, sequence)
                self.assertEqual([result['estimate'][x] for x in range(len(w))], expected)
                compared += 1
        self.assertGreater(compared, 150)


if __name__ == '__main__':
    unittest.main()
