"""Statistical analysis over historical Korean Lotto 6/45 draws.

All calculations here are honest, reproducible statistics. They do **not**
improve the probability of winning the lottery — each draw is independent and
every combination has the same theoretical probability of 1 / C(45, 6)
(≈ 1.23e-7). The analyzer exists so the recommender can ground its number
choices in real historical data rather than uniform randomness.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from itertools import combinations
from math import comb
from typing import Iterable, Sequence

from lotto_predictor.fetcher import LottoDraw

NUMBER_MIN = 1
NUMBER_MAX = 45
NUMBERS_PER_DRAW = 6
UNIVERSE = tuple(range(NUMBER_MIN, NUMBER_MAX + 1))
TOTAL_COMBINATIONS = comb(NUMBER_MAX, NUMBERS_PER_DRAW)  # 8,145,060
# P(any fixed number appears in a draw) = C(44,5)/C(45,6) = 6/45
SINGLE_NUMBER_PROBABILITY = NUMBERS_PER_DRAW / NUMBER_MAX


@dataclass(frozen=True)
class AnalysisReport:
    """Aggregate statistics over a slice of history."""

    total_draws: int
    frequency: dict[int, int]
    recency_gap: dict[int, int]  # draws since last appearance (0 = last draw)
    pair_frequency: dict[tuple[int, int], int]
    expected_frequency: float
    chi_square: float
    hot_numbers: list[int] = field(default_factory=list)
    cold_numbers: list[int] = field(default_factory=list)
    overdue_numbers: list[int] = field(default_factory=list)


class LottoAnalyzer:
    """Compute statistical properties of a draw history."""

    def __init__(self, draws: Sequence[LottoDraw]):
        if not draws:
            raise ValueError("At least one draw is required for analysis.")
        # Defensive copy, sorted oldest -> newest.
        self._draws: list[LottoDraw] = sorted(draws, key=lambda d: d.round)

    # -- accessors -------------------------------------------------------

    @property
    def draws(self) -> Sequence[LottoDraw]:
        return tuple(self._draws)

    def window(self, recent: int | None) -> list[LottoDraw]:
        """Return the most recent ``recent`` draws (or all if ``None``)."""
        if recent is None or recent >= len(self._draws):
            return list(self._draws)
        if recent <= 0:
            raise ValueError("recent must be positive")
        return self._draws[-recent:]

    # -- core statistics -------------------------------------------------

    def frequency(self, recent: int | None = None) -> dict[int, int]:
        """Count how often each number appeared in the (optional) window."""
        counts = Counter({n: 0 for n in UNIVERSE})
        for draw in self.window(recent):
            for n in draw.numbers:
                counts[n] += 1
        return dict(counts)

    def recency_gap(self) -> dict[int, int]:
        """Return the number of draws since each number last appeared.

        ``0`` means the number appeared in the most recent draw. A number that
        has never appeared (impossible once the history is long enough) is
        reported as ``len(draws)``.
        """
        gap: dict[int, int] = {n: len(self._draws) for n in UNIVERSE}
        for offset, draw in enumerate(reversed(self._draws)):
            for n in draw.numbers:
                if gap[n] == len(self._draws):
                    gap[n] = offset
        return gap

    def pair_frequency(
        self, recent: int | None = None
    ) -> dict[tuple[int, int], int]:
        """Count how often every unordered pair co-occurred."""
        pairs: Counter[tuple[int, int]] = Counter()
        for draw in self.window(recent):
            for a, b in combinations(sorted(draw.numbers), 2):
                pairs[(a, b)] += 1
        return dict(pairs)

    def chi_square(self, recent: int | None = None) -> tuple[float, float]:
        """Pearson chi-square statistic against the uniform null.

        Returns ``(chi_square, expected_frequency_per_number)``.
        Under the null hypothesis of fair draws, every number has an
        expected count of ``draws_in_window * 6 / 45``.
        """
        window = self.window(recent)
        n = len(window)
        expected = n * SINGLE_NUMBER_PROBABILITY
        freq = self.frequency(recent)
        if expected == 0:
            return 0.0, 0.0
        chi = sum((freq[k] - expected) ** 2 / expected for k in UNIVERSE)
        return chi, expected

    # -- derived views ---------------------------------------------------

    def report(
        self,
        recent: int | None = None,
        hot_cold_top: int = 10,
        overdue_top: int = 10,
    ) -> AnalysisReport:
        window = self.window(recent)
        freq = self.frequency(recent)
        gap = self.recency_gap()
        pair_freq = self.pair_frequency(recent)
        chi, expected = self.chi_square(recent)

        by_freq_desc = sorted(UNIVERSE, key=lambda n: (-freq[n], n))
        by_freq_asc = sorted(UNIVERSE, key=lambda n: (freq[n], n))
        by_gap_desc = sorted(UNIVERSE, key=lambda n: (-gap[n], n))

        return AnalysisReport(
            total_draws=len(window),
            frequency=freq,
            recency_gap=gap,
            pair_frequency=pair_freq,
            expected_frequency=expected,
            chi_square=chi,
            hot_numbers=by_freq_desc[:hot_cold_top],
            cold_numbers=by_freq_asc[:hot_cold_top],
            overdue_numbers=by_gap_desc[:overdue_top],
        )

    # -- draw-level features --------------------------------------------

    @staticmethod
    def odd_even_split(numbers: Iterable[int]) -> tuple[int, int]:
        odd = sum(1 for n in numbers if n % 2 == 1)
        return odd, NUMBERS_PER_DRAW - odd

    @staticmethod
    def range_distribution(numbers: Iterable[int]) -> tuple[int, ...]:
        """Distribution across the five canonical bands of 9 numbers each.

        Bands: 1-9, 10-18, 19-27, 28-36, 37-45.
        """
        bands = [0, 0, 0, 0, 0]
        for n in numbers:
            if not (NUMBER_MIN <= n <= NUMBER_MAX):
                raise ValueError(f"Number {n} outside valid range.")
            bands[min((n - 1) // 9, 4)] += 1
        return tuple(bands)

    def historical_sum_distribution(self) -> tuple[float, float]:
        """Return ``(mean, stdev)`` of the sum of the 6 drawn numbers."""
        sums = [sum(d.numbers) for d in self._draws]
        mean = sum(sums) / len(sums)
        variance = sum((s - mean) ** 2 for s in sums) / len(sums)
        return mean, variance**0.5
