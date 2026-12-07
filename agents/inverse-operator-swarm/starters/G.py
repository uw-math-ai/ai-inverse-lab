"""Transfer: pretrain a larger network on every regime, then fine-tune at a low learning rate."""
import nets


def fit(ctx):
    total = ctx.seconds_left()
    model = nets.train(ctx, 0.6 * total, d=144, layers=6)
    return nets.train(ctx, 0.25 * total, model=model, lr=2e-4)


def predict(ctx, model, instances):
    return nets.predict(ctx, model, instances)
