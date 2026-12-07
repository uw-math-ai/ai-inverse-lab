"""Direct inverse operator: one graph network maps the observed counts straight to mu."""
import nets


def fit(ctx):
    return nets.train(ctx, 0.85 * ctx.seconds_left())


def predict(ctx, model, instances):
    return nets.predict(ctx, model, instances)
