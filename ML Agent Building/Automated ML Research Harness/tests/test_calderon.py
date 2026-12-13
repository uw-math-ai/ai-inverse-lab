"""Discrete Calderón (resistor-network DtN) support: simulator, exact Jacobian, structured models,
grouped metrics, stability / modulus / sweep / transfer tools. Small fixtures only."""
from __future__ import annotations

import importlib.util
import json
import pickle
import tempfile
import unittest
from pathlib import Path

import numpy as np

from mlharness import methods as ML
from mlharness import methods_v2 as M2
from mlharness.analysis import stability as ST
from mlharness.analysis import sweep as SW
from mlharness.problem import ProblemContext
from mlharness.runner import _group_rel_l2
from mlharness.simulators import get_simulator
from mlharness.simulators.resistor_dtn import square_network, unpack_dtn

HAS_TORCH = importlib.util.find_spec("torch") is not None


def cfg(**params):
    base = {"graph": {"family": "square", "n": 3}, "prior": {"kind": "uniform", "low": 0.5, "high": 2.0}}
    base.update(params)
    return {"name": "resistor_dtn", "params": base}


class ResistorSimulatorTests(unittest.TestCase):
    def test_square_network_counts(self):
        for n in (1, 3, 20):
            N, edges, boundary, coords = square_network(n)
            self.assertEqual(len(edges), 2 * n * (n + 1))
            self.assertEqual(len(boundary), 4 * n)
            self.assertEqual(N, n * n + 4 * n)
            self.assertEqual(coords.shape, (N, 2))

    def test_dtn_is_symmetric_conservative_and_signed(self):
        sim = get_simulator(cfg())
        g = sim.sample_parameters(4, np.random.default_rng(0))
        L = sim.dtn(g)
        self.assertLess(np.abs(L - L.transpose(0, 2, 1)).max(), 1e-12)
        self.assertLess(np.abs(L.sum(axis=2)).max(), 1e-12)
        off = L - np.einsum("sii->si", L)[:, :, None] * np.eye(sim.b)
        self.assertLessEqual(off.max(), 1e-14)

    def test_dense_and_sparse_solvers_agree(self):
        g = get_simulator(cfg()).sample_parameters(3, np.random.default_rng(1))
        a = get_simulator(cfg(solver="dense")).dtn(g)
        b = get_simulator(cfg(solver="sparse")).dtn(g)
        self.assertLess(np.abs(a - b).max(), 1e-12)

    def test_exact_jacobian_matches_finite_differences(self):
        for layout, extra in (("full", {}), ("triu", {}), ("full", {"sources": "half", "receivers": "alternate"})):
            sim = get_simulator(cfg(layout=layout, **extra))
            g = sim.sample_parameters(1, np.random.default_rng(2))
            J = sim.jacobian(g)[0]
            f = sim.forward_model()
            h = 1e-6
            for e in (0, sim.E // 2, sim.E - 1):
                gp, gm = g.copy(), g.copy()
                gp[0, e] += h
                gm[0, e] -= h
                fd = (f(gp) - f(gm))[0] / (2 * h)
                self.assertLess(np.abs(fd - J[:, e]).max(), 1e-7, (layout, extra, e))

    def test_layout_partial_data_and_unpack(self):
        sim = get_simulator(cfg(layout="triu"))
        X, y = sim.generate(3, 0)
        self.assertEqual(X.shape[1], sim.b * (sim.b + 1) // 2)
        full = unpack_dtn(X, sim.structure())
        self.assertLess(np.abs(full - sim.dtn(y)).max(), 1e-12)
        part = get_simulator(cfg(sources="half", receivers="all"))
        Xp, _ = part.generate(2, 0)
        self.assertEqual(Xp.shape[1], sim.b * ((sim.b + 1) // 2))
        with self.assertRaises(ValueError):
            get_simulator(cfg(layout="triu", sources="half"))

    def test_generation_is_deterministic_and_dtype(self):
        sim = get_simulator(cfg(noise=0.05, dtype="float32"))
        X1, y1 = sim.generate(5, 7)
        X2, y2 = sim.generate(5, 7)
        self.assertEqual(X1.dtype, np.float32)
        np.testing.assert_array_equal(X1, X2)
        np.testing.assert_array_equal(y1, y2)

    def test_noise_level_relative_frobenius(self):
        clean = get_simulator(cfg())
        noisy = get_simulator(cfg(noise=0.1))
        Xc, y = clean.generate(50, 3)
        Xn, yn = noisy.generate(50, 3)
        np.testing.assert_array_equal(y, yn)
        rel = np.linalg.norm(Xn - Xc, axis=1) / np.linalg.norm(Xc, axis=1)
        self.assertAlmostEqual(float(np.median(rel)), 0.1, delta=0.02)

    def test_priors_bounds_and_dimension(self):
        grf = get_simulator(cfg(prior={"kind": "grf", "k": 5, "low": 0.5, "high": 2.0}))
        _, y = grf.generate(20, 0)
        self.assertTrue((y > 0.5).all() and (y < 2.0).all())
        self.assertEqual(grf.prior_dimension(), 5)
        self.assertEqual(grf.prior_basis().shape, (grf.E, 5))
        inc = get_simulator(cfg(graph={"family": "square", "n": 6}, prior={"kind": "inclusions", "max_inclusions": 2}))
        _, y = inc.generate(10, 0)
        self.assertTrue((y >= 0.8).all() and (y <= 4.0).all())

    def test_depth_groups_partition_edges(self):
        sim = get_simulator(cfg(graph={"family": "square", "n": 5}))
        groups = sim.target_groups()
        idx = sorted(i for v in groups.values() for i in v)
        self.assertEqual(idx, list(range(sim.E)))
        self.assertEqual(len(groups["depth_0"]), 4 * 5)        # one pendant edge per boundary node

    def test_random_walk_simulator_shares_square_networks(self):
        fpt = get_simulator({"name": "graph_fpt", "params": {"graph": {"family": "square", "n": 3}, "T": 4,
                                                             "walks_per_pair": 0}})
        dtn = get_simulator(cfg())
        self.assertEqual(fpt.edges, dtn.edges)
        self.assertEqual(sorted(fpt.B.tolist()), sorted(dtn.boundary.tolist()))

    def test_grid_and_custom_families(self):
        grid = get_simulator(cfg(graph={"family": "grid", "rows": 4, "cols": 5}))
        self.assertEqual(grid.b, 2 * 4 + 2 * 5 - 4)
        X, _ = grid.generate(2, 0)
        self.assertTrue(np.isfinite(X).all())
        custom = get_simulator(cfg(graph={"family": "custom", "n": 4, "edges": [[0, 1], [1, 2], [2, 3], [3, 0], [1, 3]],
                                          "boundary": [0, 2]}))
        self.assertEqual(custom.dtn(np.ones((1, 5))).shape, (1, 2, 2))


class ContextAndMetricsTests(unittest.TestCase):
    def test_context_exposes_exact_jacobian_structure_and_groups(self):
        ctx = ProblemContext(cfg(noise=0.01), authorized=True, max_forward_evals=10)
        self.assertTrue(ctx.jacobian_available)
        self.assertIn("edges", ctx.structure)
        self.assertIn("depth_0", ctx.target_groups)
        J = ctx.jacobian(np.ones((2, 24)), transform="log")
        self.assertEqual(J.shape[0], 2)
        self.assertEqual(ctx.forward_evals, 2)
        denied = ProblemContext(cfg(), authorized=False)
        self.assertFalse(denied.jacobian_available)
        self.assertIsNotNone(denied.structure)            # geometry is known even without forward access

    def test_describe_stays_short_for_many_parameters(self):
        ctx = ProblemContext(cfg(graph={"family": "square", "n": 12}), authorized=False)
        self.assertLess(len(ctx.describe()), 1500)
        self.assertLess(len(json.dumps(ctx.public_summary(), default=str)), 4000)

    def test_group_rel_l2(self):
        y = np.ones((4, 3))
        p = y.copy()
        p[:, 2] += 1.0
        out = _group_rel_l2(y, p, {"a": [0, 1], "b": [2]})
        self.assertEqual(out["a"], 0.0)
        self.assertAlmostEqual(out["b"], 1.0)

    def test_structured_methods_filtered_by_capability(self):
        self.assertNotIn("torch_dtn_gnn", ML.methods_for("regression", capabilities=set()))
        if HAS_TORCH:
            self.assertIn("torch_dtn_gnn", ML.methods_for("regression", capabilities={"dtn_structure"}))
        self.assertTrue(M2.wants_gpu({"kind": "library", "method": "torch_dtn_operator"}))
        self.assertFalse(M2.wants_gpu({"kind": "library", "method": "ridge"}))

    def test_structured_cost_estimate_scales_and_respects_accelerator(self):
        ms = {"kind": "library", "method": "torch_dtn_gnn", "params": {"epochs": 100}}
        small = M2.estimate_seconds(ms, 100, 1000, 40, None)
        big = M2.estimate_seconds(ms, 100, 1000, 840, None)
        self.assertGreater(big, 20 * small)
        try:
            M2.set_accelerator(True)
            self.assertAlmostEqual(M2.estimate_seconds(ms, 100, 1000, 40, None), small / M2.ASSUMED_GPU_SPEEDUP)
        finally:
            M2.set_accelerator(False)

    def test_physics_inversion_uses_exact_jacobian(self):
        sim = get_simulator(cfg(noise=0.0))
        X, y = sim.generate(3, 5)
        ctx = ProblemContext(cfg(noise=0.0), authorized=True)
        ms, _, err = M2.normalize({"kind": "physics", "params": {"iters": 30, "multistart": 1}},
                                  ML.methods_for("regression"), ["raw"], X.shape[1], 3)
        self.assertFalse(err)
        model = M2.build(ms, "regression", sim.feature_shape, X.shape[1], context=ctx)
        model.fit(X, y)
        p = model.predict(X)
        self.assertLess(np.linalg.norm(p - y) / np.linalg.norm(y), 1e-3)
        self.assertLess(ctx.forward_evals, 3 * 31 * 3)   # no 2p finite-difference evaluations per step


@unittest.skipUnless(HAS_TORCH, "torch not installed")
class StructuredModelTests(unittest.TestCase):
    def _fit(self, key, sim, X, y):
        ctx = ProblemContext(cfg(layout="triu"), authorized=False)
        ms, notes, err = M2.normalize({"kind": "library", "method": key, "params": {}, "scaler": "standard", "pca": 3},
                                      ML.methods_for("regression", capabilities={"dtn_structure"}), ["raw"], X.shape[1], len(X))
        self.assertFalse(err)
        self.assertEqual((ms["scaler"], ms["pca"]), ("none", 0))
        ms["params"].update(epochs=3, width=16)
        model = M2.build(ms, "regression", sim.feature_shape, X.shape[1], context=ctx)
        model.fit(X, y)
        return model

    def test_models_fit_predict_pickle_and_transfer(self):
        from mlharness.operator_models import find_structured
        sim = get_simulator(cfg(layout="triu"))
        X, y = sim.generate(80, 0)
        bigger = get_simulator(cfg(layout="triu", graph={"family": "square", "n": 4}))
        Xb, yb = bigger.generate(5, 1)
        for key in ("torch_dtn_operator", "torch_dtn_gnn"):
            model = self._fit(key, sim, X, y)
            p = model.predict(X[:7])
            self.assertEqual(p.shape, (7, sim.E))
            self.assertTrue(np.isfinite(p).all() and (p > 0).all())
            again = pickle.loads(pickle.dumps(model))
            np.testing.assert_allclose(again.predict(X[:7]), p, rtol=1e-5)
            moved = find_structured(model).with_structure(bigger.structure())
            self.assertEqual(moved.predict(Xb).shape, yb.shape)

    def test_missing_structure_is_a_clear_error(self):
        from mlharness.operator_models import DtNOperatorNet
        with self.assertRaises(ValueError):
            DtNOperatorNet(structure=None, epochs=1).fit(np.zeros((4, 3)), np.zeros((4, 2)))


class AnalysisToolTests(unittest.TestCase):
    def test_jacobian_profile_groups_and_prior_restriction(self):
        out = ST.jacobian_profile(cfg(graph={"family": "square", "n": 4}, noise=0.01,
                                      prior={"kind": "grf", "k": 4}), n_samples=2)
        self.assertTrue(out["available"])
        self.assertEqual(out["jacobian"], "exact")
        self.assertIn("depth_0", out["crb_std_by_group"])
        self.assertEqual(out["prior_restricted"]["prior_dimension"], 4)
        crb = out["crb_std_by_group"]
        self.assertGreater(crb["depth_2"]["median"], crb["depth_0"]["median"])   # deep edges are less determined

    def test_fit_modulus_prefers_the_generating_law(self):
        d = np.array([1e-4, 1e-3, 1e-2, 3e-2, 1e-1, 2e-1])
        holder = ST.fit_modulus(d, 0.01 + 0.8 * d ** 0.5)
        self.assertEqual(holder["ranking_by_aic"][0], "holder")
        self.assertAlmostEqual(holder["fits"]["holder"]["alpha"], 0.5, delta=0.05)
        log = ST.fit_modulus(d, 0.02 + 1.5 / np.abs(np.log(d)) ** 2)
        self.assertEqual(log["ranking_by_aic"][0], "logarithmic")
        self.assertFalse(ST.fit_modulus([0.1, 0.2], [1, 2])["available"])

    def test_depth_profile_growth_factor(self):
        depth = np.array([0, 0, 1, 1, 2, 2])
        y = np.ones((10, 6))
        p = y + np.array([0.01, 0.01, 0.1, 0.1, 1.0, 1.0])
        out = ST.depth_profile(y, p, depth)
        self.assertAlmostEqual(out["error_growth_factor_per_layer"], 10.0, places=6)

    def test_sweep_plan_expands_and_projects_costs(self):
        base = {"name": "b", "simulator": cfg(), "data": {"n_train": 10, "n_val": 5, "n_test": 5, "seed": 0},
                "budget": {"compute_seconds": 60}}
        grid = SW.parse_grid(["simulator.params.graph.n=2,3", "simulator.params.noise=0,0.01"])
        with tempfile.TemporaryDirectory() as tmp:
            rows = SW.plan(base, grid, Path(tmp), probe_n=4)
            self.assertEqual(len(rows), 4)
            self.assertEqual(len({r["tag"] for r in rows}), 4)
            self.assertTrue(all(Path(r["spec"]).exists() for r in rows))
            self.assertTrue(all(r["cost"]["samples"] == 20 for r in rows))
            summary = SW.collect(Path(tmp), modulus_axis="simulator.params.noise")
            self.assertEqual({r["status"] for r in summary["rows"]}, {"missing"})
        self.assertEqual(SW.parse_set(["params.prior={kind: grf, k: 8}"])["params.prior"], {"kind": "grf", "k": 8})


if __name__ == "__main__":
    unittest.main()
