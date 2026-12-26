"""v1 percentile interval. Each value is one whole scenario or a paired scenario difference."""

import random

BOOTSTRAP_SAMPLES = 10_000


def percentile(sorted_xs: list[float], q: float) -> float:
    """Linear interpolation between closest ranks; q in [0, 1]."""
    if not sorted_xs:
        raise ValueError("no samples")
    pos = (len(sorted_xs) - 1) * q
    lo, hi = int(pos), min(int(pos) + 1, len(sorted_xs) - 1)
    return sorted_xs[lo] + (sorted_xs[hi] - sorted_xs[lo]) * (pos - lo)


def bootstrap_ci(values: list[float], seed, n: int = BOOTSTRAP_SAMPLES) -> tuple[float, float]:
    """95% percentile interval of the mean, resampling scenarios with replacement."""
    if not values:
        raise ValueError("no scenarios")
    rng = random.Random(str(seed))
    k = len(values)
    means = sorted(sum(values[rng.randrange(k)] for _ in range(k)) / k for _ in range(n))
    return percentile(means, 0.025), percentile(means, 0.975)
