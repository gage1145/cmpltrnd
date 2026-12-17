"""Mann-Kendall monotonic trend test with Sen's slope estimator."""

from __future__ import annotations

import math
from collections import Counter
from statistics import median
from typing import ClassVar

from .base import Method, Result, TrendInput, register


def _sign(x: float) -> int:
    return (x > 0) - (x < 0)


def mann_kendall(values: list[float]) -> dict:
    """Return S, var(S) (tie-corrected), Z and p-values for the series."""
    n = len(values)
    s = sum(
        _sign(values[j] - values[i]) for i in range(n - 1) for j in range(i + 1, n)
    )
    ties = sum(t * (t - 1) * (2 * t + 5) for t in Counter(values).values() if t > 1)
    var_s = (n * (n - 1) * (2 * n + 5) - ties) / 18

    if var_s == 0:
        z = 0.0
    elif s > 0:
        z = (s - 1) / math.sqrt(var_s)
    elif s < 0:
        z = (s + 1) / math.sqrt(var_s)
    else:
        z = 0.0

    return {
        'n': n,
        's': s,
        'var_s': var_s,
        'z': z,
        'p_two_sided': math.erfc(abs(z) / math.sqrt(2)),
        'p_increasing': 0.5 * math.erfc(z / math.sqrt(2)),
        'p_decreasing': 0.5 * math.erfc(-z / math.sqrt(2)),
    }


def sens_slope(values: list[float]) -> float:
    n = len(values)
    return median(
        (values[j] - values[i]) / (j - i) for i in range(n - 1) for j in range(i + 1, n)
    )


@register
class MannKendall(Method):
    """Signals when the series shows a significant monotonic trend.

    Uses rates when denominators are present, otherwise raw counts. ``window``
    limits the test to the most recent N periods. The default alternative is
    'increasing' because a rising complaint rate is what matters.
    """

    name = 'mann_kendall'
    default_params: ClassVar[dict] = {
        'alpha': 0.05,
        'alternative': 'increasing',  # 'increasing' | 'decreasing' | 'two-sided'
        'window': None,
        'min_periods': 6,
    }

    def _evaluate(self, data: TrendInput, params: dict) -> Result:
        alternative = params['alternative']
        if alternative not in ('increasing', 'decreasing', 'two-sided'):
            raise ValueError(f'invalid alternative {alternative!r}')

        values = list(data.rates if data.rates is not None else data.counts)
        periods = list(data.periods)
        if params['window']:
            values = values[-params['window']:]
            periods = periods[-params['window']:]

        if len(values) < params['min_periods']:
            return Result(
                signal=False,
                stats={'n': len(values)},
                message=f'insufficient data: {len(values)} < {params["min_periods"]} periods',
            )

        stats = mann_kendall(values)
        stats['sens_slope'] = slope = sens_slope(values)
        p_key = {'increasing': 'p_increasing', 'decreasing': 'p_decreasing',
                 'two-sided': 'p_two_sided'}[alternative]
        stats['p_value'] = stats[p_key]
        signal = stats['p_value'] < params['alpha']

        # Sen's line through the median intercept, for plotting.
        intercept = median(v - slope * i for i, v in enumerate(values))
        plot_data = {
            'periods': periods,
            'values': values,
            'trend_line': [intercept + slope * i for i in range(len(values))],
        }
        message = (
            f"{'Signal' if signal else 'No signal'}: Mann-Kendall {alternative} "
            f"p={stats['p_value']:.4g} (alpha={params['alpha']}), Sen's slope={slope:.4g}"
        )
        return Result(signal=signal, stats=stats, plot_data=plot_data, message=message)
