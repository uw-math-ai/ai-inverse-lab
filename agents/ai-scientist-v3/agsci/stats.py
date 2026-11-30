"""Comparison statistics for replicated evaluations (Welch's t; paired when seeds match)."""
from __future__ import annotations

import math


def compare(a: list[float], b: list[float], *, paired: bool = False) -> dict:
    """Difference mean(a) - mean(b) with a 95% confidence interval and a two-sided p-value."""
    out = {"n_a": len(a), "n_b": len(b), "mean_a": _mean(a), "mean_b": _mean(b), "delta": None,
           "ci_low": None, "ci_high": None, "p_value": None, "test": None, "relative_change_pct": None}
    if not a or not b:
        return out
    out["delta"] = out["mean_a"] - out["mean_b"]
    if out["mean_b"]:
        out["relative_change_pct"] = 100.0 * out["delta"] / abs(out["mean_b"])
    try:
        from scipy import stats as st
    except ImportError:  # pragma: no cover
        return out
    if paired and len(a) == len(b) and len(a) >= 2:
        diffs = [x - y for x, y in zip(a, b)]
        sd = _std(diffs)
        out["test"] = "paired t"
        if sd == 0:
            out.update(ci_low=out["delta"], ci_high=out["delta"], p_value=0.0 if out["delta"] else 1.0)
            return out
        se = sd / math.sqrt(len(diffs))
        df = len(diffs) - 1
    elif len(a) >= 2 and len(b) >= 2:
        va, vb = _std(a) ** 2 / len(a), _std(b) ** 2 / len(b)
        out["test"] = "Welch t"
        se = math.sqrt(va + vb)
        if se == 0:
            out.update(ci_low=out["delta"], ci_high=out["delta"], p_value=0.0 if out["delta"] else 1.0)
            return out
        df = (va + vb) ** 2 / ((va ** 2) / (len(a) - 1) + (vb ** 2) / (len(b) - 1))
    else:
        return out
    t = st.t.ppf(0.975, df)
    out["ci_low"], out["ci_high"] = out["delta"] - t * se, out["delta"] + t * se
    out["p_value"] = float(2 * st.t.sf(abs(out["delta"] / se), df))
    return out


def _mean(xs: list[float]) -> float | None:
    return sum(xs) / len(xs) if xs else None


def _std(xs: list[float]) -> float:
    if len(xs) < 2:
        return 0.0
    m = sum(xs) / len(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))
