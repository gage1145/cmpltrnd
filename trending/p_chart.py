"""p-chart (proportion control chart) with per-period control limits."""

from __future__ import annotations

import math
from typing import ClassVar

from .base import Method, Result, TrendInput, register


@register
class PChart(Method):
    """Signals when a recent period's complaint rate exceeds the upper control limit.

    The centre line (p-bar) comes from the baseline: the first ``baseline_periods``
    periods, or by default every period before the evaluated ones. Limits vary
    by period because the denominators vary. Only the upper limit signals,
    because a drop in the complaint rate is not a quality concern.
    """

    name = 'p_chart'
    default_params: ClassVar[dict] = {
        'sigma': 3.0,
        'baseline_periods': None,
        'evaluate_last': 1,
        'min_baseline_periods': 6,
    }

    def _evaluate(self, data: TrendInput, params: dict) -> Result:
        if data.denominators is None:
            raise ValueError('p_chart requires denominators')
        if any(c > d for c, d in zip(data.counts, data.denominators)):
            raise ValueError('p_chart counts cannot exceed denominators')

        n = len(data)
        k = params['evaluate_last']
        if not 1 <= k <= n:
            raise ValueError('evaluate_last must be between 1 and the series length')
        baseline_n = params['baseline_periods'] or n - k
        if baseline_n < params['min_baseline_periods']:
            return Result(
                signal=False,
                stats={'baseline_periods': baseline_n},
                message=f'insufficient baseline: {baseline_n} < '
                        f'{params["min_baseline_periods"]} periods',
            )

        counts, denoms = list(data.counts), list(data.denominators)
        p_bar = sum(counts[:baseline_n]) / sum(denoms[:baseline_n])
        rates = [c / d for c, d in zip(counts, denoms)]
        ucl, lcl = [], []
        for d in denoms:
            half_width = params['sigma'] * math.sqrt(p_bar * (1 - p_bar) / d)
            ucl.append(p_bar + half_width)
            lcl.append(max(0.0, p_bar - half_width))

        evaluated = range(n - k, n)
        out_of_control = [i for i in evaluated if rates[i] > ucl[i]]
        signal = bool(out_of_control)

        stats = {
            'p_bar': p_bar,
            'baseline_periods': baseline_n,
            'out_of_control_periods': [data.periods[i] for i in out_of_control],
        }
        plot_data = {
            'periods': list(data.periods),
            'rates': rates,
            'center': [p_bar] * n,
            'ucl': ucl,
            'lcl': lcl,
        }
        message = (
            f'Signal: {len(out_of_control)} period(s) above UCL' if signal
            else 'No signal: evaluated periods within control limits'
        )
        return Result(signal=signal, stats=stats, plot_data=plot_data, message=message)
