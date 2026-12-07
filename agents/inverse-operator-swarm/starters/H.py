"""Wild card: no neural network. Trees learn when and how the exact-model fit is wrong, vertex by vertex."""
import gym
import numpy as np
from sklearn.ensemble import ExtraTreesRegressor


def rows(inst):
    f, W, U, B = gym.map_fit(inst), inst["W"], inst["U"], inst["B"]
    wd = W.sum(1)
    base = f["z"] - np.log(wd[U]) - gym.PRIOR_MEAN
    sd = np.sqrt(np.diag(np.linalg.inv(f["H"])))
    near = W[np.ix_(U, B)].sum(1) / wd[U]
    nb = W[np.ix_(U, U)] @ base / wd[U]
    X = np.stack([base, sd, near, nb, np.full(len(U), np.log(inst["N"])), np.full(len(U), len(U)), (W[U] > 0).sum(1)], 1)
    y = np.log(inst["mu_U"]) - f["z"] if "mu_U" in inst else None
    return X, y, f["z"]


def fit(ctx):
    data = ctx.sample(3000, rows)
    model = ExtraTreesRegressor(300, min_samples_leaf=20, n_jobs=ctx.workers, random_state=0)
    return model.fit(np.concatenate([d[0] for d in data]), np.concatenate([d[1] for d in data]))


def predict(ctx, model, instances):
    data = ctx.map(rows, instances)
    fix = np.split(model.predict(np.concatenate([d[0] for d in data])), np.cumsum([len(d[2]) for d in data])[:-1])
    return [np.maximum(np.exp(d[2] + f), gym.mu_floor(i)) for d, f, i in zip(data, fix, instances)]
