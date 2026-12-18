import math
from dataclasses import dataclass
from numbers import Real
from typing import Any, List, Optional, Sequence

import numpy as np


LIBRARY = {
    "correlation": "Pearson correlation of two numeric columns",
    "coefficient_of_variation": "coefficient of variation of a column",
    "percentiles": "percentiles of a column",
    "z_scores": "z-score of each row of a column",
    "hhi": "concentration of a column (Herfindahl-Hirschman index)",
    "gini": "inequality of a column (Gini coefficient)",
    "growth_period_over_period": "percentage change from one row to the next",
    "growth_compound": "compound growth per period from first to last value",
    "moving_average": "moving average of a column",
}


def computation_rule() -> str:

    listed = "; ".join(f"{name} ({what})" for name, what in LIBRARY.items())
    return (
        "True only when the answer needs one of these statistics over the "
        "rows, overall or per group, which the query does not already "
        f"produce: {listed}. Nothing else can be computed; for anything else "
        "leave it false and answer from the rows."
    )


@dataclass(frozen=True)
class StatResult:
    value: Any
    reason: str = ""
    ignored: int = 0  


_NOT_NUMERIC = "a value is not a number"
_TOO_LARGE = "the result is too large to hold as a number"


def _fail(reason: str, ignored: int = 0) -> StatResult:
    return StatResult(None, reason, ignored)


def is_null(v: Any) -> bool:

    return v is None or (isinstance(v, float) and not math.isfinite(v))


def is_number(v: Any) -> bool:
    return isinstance(v, Real) and not isinstance(v, bool)


def _normalise(values: Sequence[Any]) -> Optional[List[Optional[float]]]:

    out: List[Optional[float]] = []
    for v in values:
        if is_null(v):
            out.append(None)
        elif is_number(v):
            f = float(v)
            out.append(f if math.isfinite(f) else None)
        else:
            return None
    return out


def _present(values: Sequence[Any]):

    norm = _normalise(values)
    if norm is None:
        return None, 0, _NOT_NUMERIC
    vals = [v for v in norm if v is not None]
    return vals, len(norm) - len(vals), ""


def _scale(vals: Sequence[float]) -> float:

    biggest = max((abs(v) for v in vals), default=0.0)
    return biggest or 1.0


def _finish(value: Any, ignored: int = 0) -> StatResult:


    if isinstance(value, dict):
        cleaned = {k: _finite_or_none(v) for k, v in value.items()}
        lost = sum(1 for k in value if value[k] is not None and cleaned[k] is None)
        return StatResult(cleaned, _lost_reason(lost), ignored)
    if isinstance(value, list):
        cleaned = [_finite_or_none(v) for v in value]
        lost = sum(1 for a, b in zip(value, cleaned) if a is not None and b is None)
        return StatResult(cleaned, _lost_reason(lost), ignored)
    if _finite_or_none(value) is None:
        return _fail(_TOO_LARGE, ignored)
    return StatResult(float(value), "", ignored)


def _finite_or_none(v: Any) -> Optional[float]:
    if v is None:
        return None
    v = float(v)
    return v if math.isfinite(v) else None


def _lost_reason(lost: int) -> str:
    return f"{lost} value(s) too large to hold as a number were left empty" if lost else ""


def correlation(xs: Sequence[Any], ys: Sequence[Any]) -> StatResult:


    if len(xs) != len(ys):
        return _fail("the two columns have different lengths")
    nx, ny = _normalise(xs), _normalise(ys)
    if nx is None or ny is None:
        return _fail(_NOT_NUMERIC)
    pairs = [(x, y) for x, y in zip(nx, ny) if x is not None and y is not None]
    ignored = len(nx) - len(pairs)
    if len(pairs) < 2:
        return _fail("needs at least two paired values", ignored)
    x = np.array([p[0] for p in pairs])
    y = np.array([p[1] for p in pairs])
    x, y = x / _scale(x), y / _scale(y)
    dx, dy = x - x.mean(), y - y.mean()
    denom = math.sqrt(float((dx * dx).sum()) * float((dy * dy).sum()))
    if denom == 0:
        return _fail("one column does not vary, so correlation is undefined", ignored)
    return _finish(float((dx * dy).sum()) / denom, ignored)


def coefficient_of_variation(values: Sequence[Any]) -> StatResult:


    vals, ignored, err = _present(values)
    if err:
        return _fail(err)
    if len(vals) < 2:
        return _fail("needs at least two values", ignored)
    if any(v < 0 for v in vals):
        return _fail("coefficient of variation needs non-negative values", ignored)
    arr = np.array(vals) / _scale(vals)
    mean = float(arr.mean())
    if mean == 0:
        return _fail("the mean is zero", ignored)
    return _finish(float(np.std(arr, ddof=1)) / mean * 100.0, ignored)


def percentiles(values: Sequence[Any], ps: Sequence[Any]) -> StatResult:


    vals, ignored, err = _present(values)
    if err:
        return _fail(err)
    if not ps:
        return _fail("no percentiles were requested", ignored)
    if any(not is_number(p) or not 0 <= p <= 100 for p in ps):
        return _fail("percentiles must be numbers from 0 to 100", ignored)
    if not vals:
        return _fail("no values", ignored)
    scale = _scale(vals)
    arr = np.array(vals) / scale
    return _finish({p: float(np.percentile(arr, p)) * scale for p in ps}, ignored)


def z_scores(values: Sequence[Any]) -> StatResult:


    norm = _normalise(values)
    if norm is None:
        return _fail(_NOT_NUMERIC)
    vals = [v for v in norm if v is not None]
    ignored = len(norm) - len(vals)
    if len(vals) < 2:
        return _fail("needs at least two values", ignored)
    scale = _scale(vals)
    arr = np.array(vals) / scale
    mean = float(arr.mean())
    sd = float(np.std(arr, ddof=1))
    if sd == 0:
        return _fail("all values are equal, so z-scores are undefined", ignored)
    return _finish([None if v is None else (v / scale - mean) / sd for v in norm], ignored)


def hhi(values: Sequence[Any]) -> StatResult:


    vals, ignored, err = _present(values)
    if err:
        return _fail(err)
    if not vals:
        return _fail("no values", ignored)
    if any(v < 0 for v in vals):
        return _fail("shares need non-negative values", ignored)
    scaled = [v / _scale(vals) for v in vals]
    total = sum(scaled)
    if total == 0:
        return _fail("the total is zero", ignored)
    return _finish(sum((v / total * 100.0) ** 2 for v in scaled), ignored)


def gini(values: Sequence[Any]) -> StatResult:


    vals, ignored, err = _present(values)
    if err:
        return _fail(err)
    if not vals:
        return _fail("no values", ignored)
    if any(v < 0 for v in vals):
        return _fail("Gini needs non-negative values", ignored)
    arr = np.array(vals) / _scale(vals)
    n = len(arr)
    mean = float(arr.mean())
    if mean == 0:
        return _fail("the total is zero", ignored)
    diffs = float(np.abs(arr[:, None] - arr[None, :]).sum())
    return _finish(diffs / (2 * n * n * mean), ignored)


def growth_period_over_period(values: Sequence[Any]) -> StatResult:


    norm = _normalise(values)
    if norm is None:
        return _fail(_NOT_NUMERIC)
    ignored = sum(1 for v in norm if v is None)
    if len(norm) < 2:
        return _fail("needs at least two values", ignored)
    if all(v is None for v in norm):
        return _fail("no values", ignored)
    out: List[Optional[float]] = [None]
    for prev, cur in zip(norm, norm[1:]):
        if prev is None or cur is None or prev <= 0:
            out.append(None)
        else:
            out.append((cur / prev - 1.0) * 100.0)
    return _finish(out, ignored)


def growth_compound(values: Sequence[Any], periods: Optional[int] = None) -> StatResult:


    norm = _normalise(values)
    if norm is None:
        return _fail(_NOT_NUMERIC)
    ignored = sum(1 for v in norm if v is None)
    present = [i for i, v in enumerate(norm) if v is not None]
    if len(present) < 2:
        return _fail("needs at least two values", ignored)
    first_i, last_i = present[0], present[-1]
    first, last = norm[first_i], norm[last_i]
    if periods is None:
        periods = last_i - first_i
    if not is_number(periods) or periods <= 0:
        return _fail("periods must be a positive number", ignored)
    if first <= 0:
        return _fail("the starting value must be above zero", ignored)
    if last < 0:
        return _fail("the ending value is negative", ignored)
    if last == 0:
        return _finish(-100.0, ignored)
    
    try:
        factor = math.exp((math.log(last) - math.log(first)) / periods)
    except OverflowError:
        return _fail(_TOO_LARGE, ignored)
    return _finish((factor - 1.0) * 100.0, ignored)


def moving_average(values: Sequence[Any], window: int) -> StatResult:


    norm = _normalise(values)
    if norm is None:
        return _fail(_NOT_NUMERIC)
    ignored = sum(1 for v in norm if v is None)
    if not is_number(window) or int(window) != window or window < 1:
        return _fail("window must be a whole number of at least 1", ignored)
    window = int(window)
    if not norm or all(v is None for v in norm):
        return _fail("no values", ignored)
    if window > len(norm):
        return _fail("the window is longer than the series", ignored)
    scale = _scale([v for v in norm if v is not None])
    out: List[Optional[float]] = []
    for i in range(len(norm)):
        span = norm[i - window + 1: i + 1] if i >= window - 1 else None
        if span is None or any(v is None for v in span):
            out.append(None)
        else:
            out.append(sum(v / scale for v in span) / window * scale)
    return _finish(out, ignored)
