"""Algorithm search: the exact-model fit as a program, with its settings chosen on simulated data."""
from functools import partial

import gym
import numpy as np

OPTIONS = [(std, samples) for std in (0.25, 0.305, 0.4) for samples in (0, 256)]


def solve(inst, std=0.305, samples=256):
    f = gym.map_fit(inst, std=std, restarts=3)
    return gym.posterior_mean(inst, f, std=std, samples=samples) if samples else np.exp(f["z"])


def trial(inst, options=OPTIONS):
    return [gym.score(gym.relative_error(solve(inst, *o), inst["mu_U"])) for o in options]


def fit(ctx):
    scores = np.array(ctx.sample(400, trial))
    best = OPTIONS[int(scores.mean(0).argmax())]
    ctx.log(f"chose std, samples = {best}")
    return best


def predict(ctx, model, instances):
    return ctx.map(partial(solve, std=model[0], samples=model[1]), instances)
