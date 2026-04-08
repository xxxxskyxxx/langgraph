"""Weighted number recommendation for Korean Lotto 6/45.

Design notes
------------
Every Lotto 6/45 draw is an independent, uniformly random event. The
theoretical probability of any specific 6-number ticket winning is::

    1 / C(45, 6) = 1 / 8,145,060 ≈ 1.2277e-7

No amount of historical analysis can change that number. What this module
does instead is produce *principled* ticket recommendations: instead of
uniform sampling, it samples from a distribution that reflects the observed
behaviour of past draws according to a configurable strategy, then filters
out candidate tickets whose shape (sum, odd/even ratio, range distribution)
falls far outside the historical envelope.

The user should read these recommendations as "statistically typical
tickets grounded in historical data", not as predictions with elevated
winning probability.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Literal, Sequence

from lotto_predictor.analyzer import (
    NUMBER_MAX,
    NUMBER_MIN,
    NUMBERS_PER_DRAW,
    SINGLE_NUMBER_PROBABILITY,
    TOTAL_COMBINATIONS,
    UNIVERSE,
    LottoAnalyzer,
)
from lotto_predictor.fetcher import LottoDraw

Strategy = Literal["frequency", "recency", "balanced", "uniform"]

# Historically the sum of 6 winning numbers clusters around ~138 with stdev
# near ~32. We accept candidates within a soft multiplier of observed stdev.
SUM_TOLERANCE_SIGMAS = 1.25

# Odd/even splits 2-4, 3-3, 4-2 account for the vast majority of historical
# draws. Allow 1-5 and 5-1 as fallbacks, reject 0-6 and 6-0.
ALLOWED_ODD_COUNTS: frozenset[int] = frozenset({1, 2, 3, 4, 5})

# Reject candidates that cram all six numbers into the same 9-number band.
MAX_BAND_CONCENTRATION = 4


@dataclass(frozen=True)
class Recommendation:
    """A single recommended 6-number ticket with its shape metadata."""

    numbers: tuple[int, int, int, int, int, int]
    sum_value: int
    odd_even: tuple[int, int]
    range_bands: tuple[int, int, int, int, int]
    strategy: Strategy


@dataclass
class PredictionResult:
    """The full output of a prediction run."""

    tickets: list[Recommendation]
    strategy: Strategy
    history_size: int
    window_size: int
    chi_square: float
    expected_frequency: float
    theoretical_win_probability: float = field(
        default_factory=lambda: 1.0 / TOTAL_COMBINATIONS
    )
    disclaimer: str = (
        "Each Lotto 6/45 draw is independent. These recommendations are "
        "based on statistical properties of historical draws and do NOT "
        "improve the theoretical winning probability of 1 / 8,145,060."
    )


class LottoPredictor:
    """Generate weighted ticket recommendations from historical draws.

    Parameters
    ----------
    draws:
        Historical draws used to fit the weighting model.
    strategy:
        Weighting strategy. ``"balanced"`` (default) mixes smoothed
        frequency with a mild recency bonus. ``"frequency"`` uses only
        long-run frequency; ``"recency"`` favours numbers overdue or
        recently active; ``"uniform"`` falls back to flat weights.
    recent_window:
        Number of most-recent draws that define the "recent" window used
        by the recency-aware strategies. Defaults to 50 draws (~1 year).
    rng:
        Optional seeded ``random.Random`` for reproducibility.
    """

    def __init__(
        self,
        draws: Sequence[LottoDraw],
        strategy: Strategy = "balanced",
        recent_window: int = 50,
        rng: random.Random | None = None,
    ) -> None:
        if strategy not in ("frequency", "recency", "balanced", "uniform"):
            raise ValueError(f"Unknown strategy: {strategy!r}")
        if recent_window <= 0:
            raise ValueError("recent_window must be positive")
        self._analyzer = LottoAnalyzer(draws)
        self._strategy: Strategy = strategy
        self._recent_window = recent_window
        self._rng = rng or random.Random()

        self._weights = self._compute_weights()
        self._sum_mean, self._sum_stdev = self._analyzer.historical_sum_distribution()

    # -- public API ------------------------------------------------------

    def predict(self, games: int = 5, max_attempts_per_game: int = 2000) -> PredictionResult:
        """Generate ``games`` unique recommended tickets."""
        if games <= 0:
            raise ValueError("games must be positive")

        selected: list[Recommendation] = []
        seen: set[tuple[int, ...]] = set()
        attempts_remaining = max_attempts_per_game * games

        while len(selected) < games and attempts_remaining > 0:
            attempts_remaining -= 1
            candidate = self._sample_ticket()
            key = candidate
            if key in seen:
                continue
            if not self._accepts(candidate):
                continue
            seen.add(key)
            selected.append(self._build_recommendation(candidate))

        # Fallback: if the shape filter is too restrictive (e.g. a tiny
        # history), fill the rest with unfiltered weighted samples.
        while len(selected) < games:
            candidate = self._sample_ticket()
            if candidate in seen:
                continue
            seen.add(candidate)
            selected.append(self._build_recommendation(candidate))

        chi, expected = self._analyzer.chi_square(self._recent_window)
        return PredictionResult(
            tickets=selected,
            strategy=self._strategy,
            history_size=len(self._analyzer.draws),
            window_size=min(self._recent_window, len(self._analyzer.draws)),
            chi_square=chi,
            expected_frequency=expected,
        )

    @property
    def weights(self) -> dict[int, float]:
        return dict(self._weights)

    # -- weighting -------------------------------------------------------

    def _compute_weights(self) -> dict[int, float]:
        strategy = self._strategy
        if strategy == "uniform":
            return {n: 1.0 for n in UNIVERSE}

        total_draws = len(self._analyzer.draws)
        recent_draws = min(self._recent_window, total_draws)

        full_freq = self._analyzer.frequency()
        recent_freq = self._analyzer.frequency(recent_draws)
        gap = self._analyzer.recency_gap()

        # Laplace-smoothed observed probabilities. The +1/+45 smoothing
        # keeps no number at zero weight even if it has never appeared
        # in the window.
        def smoothed(counts: dict[int, int], n_draws: int) -> dict[int, float]:
            denom = n_draws * NUMBERS_PER_DRAW + NUMBER_MAX
            return {k: (counts[k] + 1) / denom for k in UNIVERSE}

        p_full = smoothed(full_freq, total_draws)
        p_recent = smoothed(recent_freq, recent_draws)

        # Normalise the raw probabilities around the uniform baseline of
        # 6/45 so that weights express "how far from fair" a number is.
        baseline = SINGLE_NUMBER_PROBABILITY / NUMBER_MAX

        if strategy == "frequency":
            raw = {n: p_full[n] / baseline for n in UNIVERSE}
        elif strategy == "recency":
            # Blend smoothed recent frequency with an "overdue" bonus that
            # grows with the gap since last appearance.
            max_gap = max(gap.values()) or 1
            raw = {
                n: 0.6 * (p_recent[n] / baseline)
                + 0.4 * (1.0 + gap[n] / max_gap)
                for n in UNIVERSE
            }
        else:  # balanced
            max_gap = max(gap.values()) or 1
            raw = {
                n: 0.5 * (p_full[n] / baseline)
                + 0.3 * (p_recent[n] / baseline)
                + 0.2 * (1.0 + gap[n] / max_gap)
                for n in UNIVERSE
            }

        # Ensure strictly positive weights.
        total = sum(raw.values())
        if total <= 0:
            return {n: 1.0 for n in UNIVERSE}
        return {n: v / total for n, v in raw.items()}

    # -- sampling --------------------------------------------------------

    def _sample_ticket(self) -> tuple[int, int, int, int, int, int]:
        """Weighted sampling of 6 distinct numbers, returned sorted."""
        pool = list(UNIVERSE)
        weights = [self._weights[n] for n in pool]
        chosen: list[int] = []
        for _ in range(NUMBERS_PER_DRAW):
            idx = _weighted_choice(weights, self._rng)
            chosen.append(pool[idx])
            # Remove without affecting the remaining weights' relative
            # ratios (we simply drop this index).
            pool.pop(idx)
            weights.pop(idx)
        chosen.sort()
        return tuple(chosen)  # type: ignore[return-value]

    # -- acceptance filter ----------------------------------------------

    def _accepts(self, ticket: tuple[int, ...]) -> bool:
        # 1. Odd / even split must be in the allowed set.
        odd, _ = LottoAnalyzer.odd_even_split(ticket)
        if odd not in ALLOWED_ODD_COUNTS:
            return False
        # 2. Sum must fall within the historical soft envelope.
        s = sum(ticket)
        if self._sum_stdev > 0:
            lo = self._sum_mean - SUM_TOLERANCE_SIGMAS * self._sum_stdev
            hi = self._sum_mean + SUM_TOLERANCE_SIGMAS * self._sum_stdev
            if not (lo <= s <= hi):
                return False
        # 3. Range bands: reject tickets with 5+ numbers in a single band.
        bands = LottoAnalyzer.range_distribution(ticket)
        if max(bands) > MAX_BAND_CONCENTRATION:
            return False
        # 4. Reject all-consecutive numbers like 1,2,3,4,5,6.
        if all(b - a == 1 for a, b in zip(ticket, ticket[1:])):
            return False
        return True

    def _build_recommendation(self, ticket: tuple[int, ...]) -> Recommendation:
        odd, even = LottoAnalyzer.odd_even_split(ticket)
        bands = LottoAnalyzer.range_distribution(ticket)
        return Recommendation(
            numbers=ticket,  # type: ignore[arg-type]
            sum_value=sum(ticket),
            odd_even=(odd, even),
            range_bands=bands,  # type: ignore[arg-type]
            strategy=self._strategy,
        )


# -- helpers --------------------------------------------------------------


def _weighted_choice(weights: Sequence[float], rng: random.Random) -> int:
    """Return an index into ``weights`` drawn with probability ∝ weight."""
    total = sum(weights)
    if total <= 0:
        return rng.randrange(len(weights))
    r = rng.random() * total
    acc = 0.0
    for i, w in enumerate(weights):
        acc += w
        if r <= acc:
            return i
    return len(weights) - 1


# Re-export so callers can pin the invariant for assertions/tests.
__all__ = [
    "ALLOWED_ODD_COUNTS",
    "LottoPredictor",
    "MAX_BAND_CONCENTRATION",
    "PredictionResult",
    "Recommendation",
    "SUM_TOLERANCE_SIGMAS",
    "NUMBER_MAX",
    "NUMBER_MIN",
    "NUMBERS_PER_DRAW",
]
