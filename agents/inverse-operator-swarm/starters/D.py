"""Neural correction: run the full exact-model fit first, then let a network correct what it gets wrong."""
import gym
import nets
import numpy as np


def make(inst):
    f = gym.map_fit(inst)
    return nets.features(inst, fit=(f["z"], np.linalg.inv(f["H"])))


def fit(ctx):
    return nets.train(ctx, 0.8 * ctx.seconds_left(), make=make, pool=6000, refresh=0.2)


def predict(ctx, model, instances):
    return nets.predict(ctx, model, instances, make=make)
