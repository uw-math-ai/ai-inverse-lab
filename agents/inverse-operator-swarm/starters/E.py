"""Structure first: two-step walks are linear in 1/mu next to B. Solve that exactly, then fit from there."""
import gym
import numpy as np


def peel(inst):
    """log mu_U from r(2, i, j) = known part + sum over U of K[i, u] K[u, j], which is linear in a = 1 / mu_U."""
    W, B, U, dt, N = inst["W"], inst["B"], inst["U"], inst["dt"], inst["N"]
    prior = gym.prior_mean(inst)
    K, r2 = gym.kernel(inst, np.exp(prior)), inst["counts"][1] / N
    known = K[np.ix_(B, B)] @ K[np.ix_(B, B)] - K[np.ix_(B, B)] * np.diag(K)[B]      # hidden vertices and x = j excluded
    A = (dt ** 2 * W[np.ix_(B, U)][:, None] * W[np.ix_(U, B)].T[None] / inst["mu_B"][:, None, None]).reshape(-1, len(U))
    w = np.sqrt(N / np.maximum(r2, 1.0 / N)).ravel()
    a0 = np.exp(-prior)
    reg = np.diag(1.0 / (gym.PRIOR_STD * a0) ** 2)
    a = np.linalg.solve((A * w[:, None] ** 2).T @ A + reg, (A * w[:, None] ** 2).T @ (r2 - known).ravel() + reg @ a0)
    return -np.log(np.clip(a, 0.2 * a0, 1.0 / gym.mu_floor(inst)))


def fit(ctx):
    return None


def solve(inst):
    fits = [gym.map_fit(inst)] + ([gym.map_fit(inst, init=peel(inst))] if inst["T"] > 1 else [])
    return gym.posterior_mean(inst, min(fits, key=lambda f: f["cost"]))


def predict(ctx, model, instances):
    return ctx.map(solve, instances)
