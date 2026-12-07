"""Learned start, exact physics: a graph network proposes mu, then the exact forward model refines it."""
from functools import partial

import gym
import nets
import numpy as np


def fit(ctx):
    return nets.train(ctx, 0.85 * ctx.seconds_left())


def refine(pair):
    inst, start = pair
    a = gym.map_fit(inst, init=np.log(start))
    b = gym.map_fit(inst)
    return gym.posterior_mean(inst, a if a["cost"] <= b["cost"] else b)


def predict(ctx, model, instances):
    return ctx.map(refine, list(zip(instances, nets.predict(ctx, model, instances))))
