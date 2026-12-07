"""Posterior method, no training: many random starts, then a posterior mean over all the modes found."""
import gym
import numpy as np


def fit(ctx):
    return None


def solve(inst):
    fits = [gym.map_fit(inst, seed=s, restarts=1 if s else 0) for s in range(5)]
    cost = np.array([f["cost"] for f in fits])
    keep = [i for i in range(len(fits)) if not any(np.abs(fits[i]["z"] - fits[j]["z"]).max() < 1e-2 for j in range(i))]
    logw = np.array([-cost[i] - 0.5 * np.linalg.slogdet(fits[i]["H"])[1] for i in keep])
    w = np.exp(logw - logw.max())
    means = np.array([gym.posterior_mean(inst, fits[i], samples=256, seed=i) for i in keep])
    return (w[:, None] * means).sum(0) / w.sum()


def predict(ctx, model, instances):
    return ctx.map(solve, instances)
