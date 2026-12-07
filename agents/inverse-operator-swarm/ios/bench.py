"""The benchmark: hidden answers, the baseline to beat and the best accuracy that is possible at all.

Hard cases are chosen with one noise draw (the exact-model fit does badly, but the same fit with 100 times more
walks does well) and scored on a NEW draw. Scoring on the selecting draw would punish the baseline for bad luck.
"""
from __future__ import annotations

import multiprocessing as mp
import os
from concurrent.futures import ProcessPoolExecutor
from functools import partial

import numpy as np

from . import jobs  # noqa: F401  (puts the kit on sys.path)
import gym  # noqa: E402


def _case(inst, ceiling=False) -> dict:
    case = {"inst": inst, "ref": gym.relative_error(gym.reference(inst), inst["mu_U"])}
    if ceiling:
        case["ceiling"] = gym.relative_error(exact_posterior_mean(inst), inst["mu_U"])
    return case


def hard_case(job) -> dict:
    regime, seed, ceiling = job
    best = None
    for s in np.random.SeedSequence(seed).spawn(25):
        rng = np.random.default_rng(s)
        inst = gym.make_instance(regime, int(rng.integers(2 ** 62)))
        err = gym.relative_error(gym.reference(inst), inst["mu_U"])
        rich = gym.observe(inst, rng, N=min(100 * inst["N"], 10 ** 9))
        easy = gym.relative_error(np.exp(gym.map_fit(rich)["z"]), inst["mu_U"])
        if best is None or err - easy > best[0]:
            best = (err - easy, inst, rng)
        if err > 0.08 and easy < 0.5 * err:
            break
    return _case(gym.observe(best[1], best[2]), ceiling)


def plain_case(job) -> dict:
    regime, seed, change = job
    inst = gym.make_instance(regime, seed)
    rng = np.random.default_rng(seed + 1)
    if change == "fewer_walks":
        inst = gym.observe(inst, rng, N=max(inst["N"] // 10, 100))
    elif change == "noisy_mu_on_B":
        inst = {**inst, "mu_B": inst["mu_B"] * np.exp(rng.normal(0, 0.05, len(inst["mu_B"])))}
    return _case(inst)


def exact_posterior_mean(inst, particles=1500, moves=6) -> np.ndarray:
    """Near-exact Bayesian answer by tempered sequential Monte Carlo under the true prior. Slow: the accuracy ceiling."""
    n, wd, rng = particles, inst["W"][inst["U"]].sum(1), np.random.default_rng(0)
    m, lo, hi = len(wd), np.maximum(gym.mu_floor(inst) / wd, 1.0), 1.0 + gym.SLACK

    def loglik(u):
        return -gym.neg_log_posterior(inst, gym.first_passage(inst, u * wd), 0.0 * u, 0.0, 1.0)

    def weights(t, L):
        w = np.exp(t * (L - L.max()))
        return w / w.sum()

    u, beta = rng.uniform(lo, hi, (n, m)), 0.0
    L = loglik(u)
    while beta < 1.0:
        a, c = beta, 1.0
        if 1 / (weights(1.0 - beta, L) ** 2).sum() < n / 2:
            for _ in range(40):
                h = (a + c) / 2
                a, c = (h, c) if 1 / (weights(h - beta, L) ** 2).sum() > n / 2 else (a, h)
            nxt = max(a, beta + 1e-9)
        else:
            nxt = 1.0
        keep = rng.choice(n, n, p=weights(nxt - beta, L))
        u, L, beta, scale = u[keep], L[keep], nxt, 2.0 / np.sqrt(m)
        chol = np.linalg.cholesky(np.cov(u.T).reshape(m, m) + 1e-14 * np.eye(m))
        for _ in range(moves):
            v = u + scale * rng.standard_normal((n, m)) @ chol.T
            ok = ((v >= lo) & (v <= hi)).all(1)
            Lv = loglik(np.where(ok[:, None], v, u))
            acc = ok & (np.log(rng.random(n)) < beta * (Lv - L))
            u[acc], L[acc] = v[acc], Lv[acc]
            scale *= np.exp(0.6 * (acc.mean() - 0.25))
    return u.mean(0) * wd


class Benchmark:
    """sets: name -> list of cases. Only Benchmark.questions (no answers) ever leaves this process."""

    def __init__(self, seed, sizes, log=print):
        self.sizes, self.workers = sizes, min(os.cpu_count() or 1, 16)
        seeds = dict(zip(("screen", "val", "test", "stress", "probe"), np.random.SeedSequence(seed).spawn(5)))
        R = gym.REGIMES
        self.sets = {}
        with ProcessPoolExecutor(self.workers, mp_context=mp.get_context("spawn")) as pool:
            for name in ("screen", "val", "test"):
                n, c = sizes[name], sizes["ceiling"] if name == "test" else 0
                keys = [int(s.generate_state(1, np.uint64)[0]) >> 2 for s in seeds[name].spawn(n)]
                self.sets[name] = list(pool.map(hard_case, [(R[i % len(R)], k, i < c) for i, k in enumerate(keys)]))
                log(f"benchmark: {n} {name} cases, baseline error {np.mean([c['ref'] for c in self.sets[name]]):.4f}")
            base = {"fewer_walks": R, "noisy_mu_on_B": R, **gym.SHIFTED}
            for (name, regimes), s in zip(base.items(), seeds["stress"].spawn(len(base))):
                keys = [int(x) >> 2 for x in s.generate_state(sizes["stress"], np.uint64)]
                self.sets["stress:" + name] = list(pool.map(plain_case, [(regimes[i % len(regimes)], k, name) for i, k in enumerate(keys)]))
        self._rng = np.random.default_rng(seeds["probe"])

    def questions(self, *names) -> dict:
        return {k: [gym.unlabelled(c["inst"]) for c in self.sets[k]] for k in names}

    def stress_names(self) -> list:
        return [k for k in self.sets if k.startswith("stress:")]

    def probe(self, n_regimes=5, each=10):
        """The adversary: mutated regimes, to find where the best operator trails the exact-model fit."""
        regimes = []
        while len(regimes) < n_regimes:
            try:
                r = mutate(gym.REGIMES[self._rng.integers(len(gym.REGIMES))], self._rng)
                cases = [_case(gym.make_instance(r, int(self._rng.integers(2 ** 62)))) for _ in range(each)]
                regimes.append((r, cases))
            except (ValueError, np.linalg.LinAlgError):
                continue
        return regimes

    def grade(self, name, predictions) -> dict:
        return grade(self.sets[name], predictions)

    def ceiling(self) -> dict | None:
        c = [x for x in self.sets["test"] if "ceiling" in x]
        return c and {"cases": len(c), "baseline_error": float(np.mean([x["ref"] for x in c])),
                      "ceiling_error": float(np.mean([x["ceiling"] for x in c])),
                      "headroom_score": float(np.mean([gym.score(x["ceiling"]) - gym.score(x["ref"]) for x in c]))} or None


def grade(cases, predictions) -> dict:
    """Error and score against the baseline, with a paired 95% bootstrap interval for the gain in score."""
    if len(predictions) != len(cases):
        raise ValueError("wrong number of predictions")
    errs = np.array([min(gym.relative_error(np.array([np.nan if v is None else v for v in p], dtype=float), c["inst"]["mu_U"]), 10.0)
                     for c, p in zip(cases, predictions)])
    d = np.array([gym.score(e) - gym.score(c["ref"]) for e, c in zip(errs, cases)])
    boot = d[np.random.default_rng(0).integers(len(d), size=(2000, len(d)))].mean(1)
    return {"error": float(errs.mean()), "score": float(np.mean([gym.score(e) for e in errs])), "gain": float(d.mean()),
            "gain_low": float(np.quantile(boot, 0.025)), "gain_high": float(np.quantile(boot, 0.975)),
            "baseline_error": float(np.mean([c["ref"] for c in cases]))}


def mutate(regime, rng) -> dict:
    import copy
    r = copy.deepcopy(regime)
    r["N"] = sorted(float(np.clip(v * 10 ** rng.uniform(-0.7, 0.7), 300, 1e6)) for v in r["N"])
    r["T"] = sorted(int(np.clip(v * rng.uniform(0.6, 1.5), 5, gym.LIMITS["T"])) for v in r["T"])
    r["graphs"]["weights"] = [{"dist": "uniform", "low": 0.1, "high": 1.0}, {"dist": "lognormal", "mean": 0.0, "sigma": 0.6},
                              {"dist": "constant", "value": 1.0}][rng.integers(3)]
    r["name"] = f"{regime['name']}~{int(rng.integers(1000)):03d}"
    return gym.check_regime(r)
