"""Tests for the statistical analyzer."""

from __future__ import annotations

from math import isclose

import pytest

from lotto_predictor.analyzer import (
    NUMBER_MAX,
    NUMBERS_PER_DRAW,
    SINGLE_NUMBER_PROBABILITY,
    TOTAL_COMBINATIONS,
    UNIVERSE,
    LottoAnalyzer,
)


def test_total_combinations_is_correct() -> None:
    assert TOTAL_COMBINATIONS == 8_145_060


def test_single_number_probability_is_six_over_forty_five() -> None:
    assert isclose(SINGLE_NUMBER_PROBABILITY, 6 / 45)


def test_frequency_counts_every_number_across_tiny_history(tiny_history) -> None:
    analyzer = LottoAnalyzer(tiny_history)
    freq = analyzer.frequency()
    # Number 1 appears in all 3 draws.
    assert freq[1] == 3
    # Numbers 2, 3 appear only in the first draw.
    assert freq[2] == 1
    assert freq[3] == 1
    # Total counts must sum to draws * 6.
    assert sum(freq.values()) == len(tiny_history) * NUMBERS_PER_DRAW


def test_frequency_window_limits_to_recent_draws(tiny_history) -> None:
    analyzer = LottoAnalyzer(tiny_history)
    freq = analyzer.frequency(recent=1)
    # Only the last draw (round 3) counts.
    assert freq[1] == 1
    assert freq[6] == 1
    assert freq[7] == 1
    assert freq[2] == 0  # was only in round 1


def test_recency_gap_zero_for_latest_numbers(tiny_history) -> None:
    analyzer = LottoAnalyzer(tiny_history)
    gap = analyzer.recency_gap()
    # Numbers from the most recent draw have gap 0.
    for n in (1, 6, 7, 12, 22, 32):
        assert gap[n] == 0
    # Number 2 last appeared in round 1, two draws ago.
    assert gap[2] == 2
    # Number 45 never appeared in the 3-draw history.
    assert gap[45] == 3


def test_pair_frequency_symmetry_and_count(tiny_history) -> None:
    analyzer = LottoAnalyzer(tiny_history)
    pairs = analyzer.pair_frequency()
    # Every pair is stored as (min, max).
    for a, b in pairs:
        assert a < b
    # Each draw contributes C(6, 2) = 15 pairs.
    assert sum(pairs.values()) == len(tiny_history) * 15


def test_chi_square_on_uniform_fixture_is_reasonable(synthetic_history) -> None:
    analyzer = LottoAnalyzer(synthetic_history)
    chi, expected = analyzer.chi_square()
    # 200 draws * 6 numbers / 45 = 26.67 expected per number.
    assert isclose(expected, 200 * 6 / 45, rel_tol=1e-9)
    # Under the null hypothesis the chi-square is distributed with 44 dof
    # and mean == 44. We use a loose band to avoid flakiness.
    assert 0 < chi < 200


def test_odd_even_split_matches_definition() -> None:
    assert LottoAnalyzer.odd_even_split([1, 2, 3, 4, 5, 6]) == (3, 3)
    assert LottoAnalyzer.odd_even_split([2, 4, 6, 8, 10, 12]) == (0, 6)
    assert LottoAnalyzer.odd_even_split([1, 3, 5, 7, 9, 11]) == (6, 0)


def test_range_distribution_sums_to_numbers_per_draw() -> None:
    bands = LottoAnalyzer.range_distribution([1, 10, 19, 28, 37, 45])
    assert sum(bands) == NUMBERS_PER_DRAW
    assert bands == (1, 1, 1, 1, 2)


def test_range_distribution_rejects_out_of_range_values() -> None:
    with pytest.raises(ValueError):
        LottoAnalyzer.range_distribution([0, 1, 2, 3, 4, 5])
    with pytest.raises(ValueError):
        LottoAnalyzer.range_distribution([1, 2, 3, 4, 5, 46])


def test_report_sizes_match_requested_tops(synthetic_history) -> None:
    analyzer = LottoAnalyzer(synthetic_history)
    report = analyzer.report(recent=100, hot_cold_top=7, overdue_top=5)
    assert report.total_draws == 100
    assert len(report.hot_numbers) == 7
    assert len(report.cold_numbers) == 7
    assert len(report.overdue_numbers) == 5
    assert set(report.frequency.keys()) == set(UNIVERSE)
    assert all(NUMBER_MAX >= n >= 1 for n in report.hot_numbers)


def test_analyzer_rejects_empty_history() -> None:
    with pytest.raises(ValueError):
        LottoAnalyzer([])


def test_historical_sum_distribution_sensible(synthetic_history) -> None:
    analyzer = LottoAnalyzer(synthetic_history)
    mean, stdev = analyzer.historical_sum_distribution()
    # For uniform draws the expected sum is 6 * 23 = 138.
    assert 120 <= mean <= 156
    assert stdev > 0
