"""Tests for the weighted ticket predictor."""

from __future__ import annotations

import random
from math import isclose

import pytest

from lotto_predictor.analyzer import NUMBERS_PER_DRAW, TOTAL_COMBINATIONS
from lotto_predictor.predictor import (
    ALLOWED_ODD_COUNTS,
    MAX_BAND_CONCENTRATION,
    LottoPredictor,
)


@pytest.mark.parametrize("strategy", ["balanced", "frequency", "recency", "uniform"])
def test_predict_returns_requested_number_of_unique_games(
    synthetic_history, strategy
) -> None:
    predictor = LottoPredictor(
        synthetic_history,
        strategy=strategy,
        rng=random.Random(1234),
    )
    result = predictor.predict(games=5)

    assert len(result.tickets) == 5
    unique = {t.numbers for t in result.tickets}
    assert len(unique) == 5  # games must be distinct


@pytest.mark.parametrize("strategy", ["balanced", "frequency", "recency", "uniform"])
def test_each_ticket_is_a_valid_lotto_shape(synthetic_history, strategy) -> None:
    predictor = LottoPredictor(
        synthetic_history,
        strategy=strategy,
        rng=random.Random(99),
    )
    result = predictor.predict(games=5)

    for ticket in result.tickets:
        # Six distinct numbers, sorted, in range.
        assert len(ticket.numbers) == NUMBERS_PER_DRAW
        assert len(set(ticket.numbers)) == NUMBERS_PER_DRAW
        assert list(ticket.numbers) == sorted(ticket.numbers)
        for n in ticket.numbers:
            assert 1 <= n <= 45
        # Odd/even must be one of the allowed splits.
        odd, even = ticket.odd_even
        assert odd + even == NUMBERS_PER_DRAW
        assert odd in ALLOWED_ODD_COUNTS
        # Band concentration constraint honoured.
        assert max(ticket.range_bands) <= MAX_BAND_CONCENTRATION
        # Sum consistent with the numbers.
        assert ticket.sum_value == sum(ticket.numbers)


def test_seed_makes_output_reproducible(synthetic_history) -> None:
    a = LottoPredictor(
        synthetic_history, strategy="balanced", rng=random.Random(42)
    ).predict(games=5)
    b = LottoPredictor(
        synthetic_history, strategy="balanced", rng=random.Random(42)
    ).predict(games=5)

    assert [t.numbers for t in a.tickets] == [t.numbers for t in b.tickets]


def test_different_seeds_produce_different_output(synthetic_history) -> None:
    a = LottoPredictor(
        synthetic_history, strategy="balanced", rng=random.Random(1)
    ).predict(games=5)
    b = LottoPredictor(
        synthetic_history, strategy="balanced", rng=random.Random(2)
    ).predict(games=5)

    # It is overwhelmingly unlikely that two independent seeds produce
    # identical 5-ticket outputs.
    assert [t.numbers for t in a.tickets] != [t.numbers for t in b.tickets]


def test_theoretical_probability_is_one_over_total_combinations(
    synthetic_history,
) -> None:
    predictor = LottoPredictor(synthetic_history, rng=random.Random(0))
    result = predictor.predict(games=5)
    assert isclose(
        result.theoretical_win_probability, 1 / TOTAL_COMBINATIONS
    )


def test_uniform_strategy_weights_are_flat(synthetic_history) -> None:
    predictor = LottoPredictor(
        synthetic_history, strategy="uniform", rng=random.Random(0)
    )
    weights = predictor.weights
    # All weights should be equal (up to floating point).
    values = list(weights.values())
    assert all(isclose(v, values[0]) for v in values)


def test_weights_are_positive_and_normalised_for_balanced(synthetic_history) -> None:
    predictor = LottoPredictor(
        synthetic_history, strategy="balanced", rng=random.Random(0)
    )
    weights = predictor.weights
    assert all(w > 0 for w in weights.values())
    assert isclose(sum(weights.values()), 1.0, abs_tol=1e-9)


def test_rejects_unknown_strategy(synthetic_history) -> None:
    with pytest.raises(ValueError):
        LottoPredictor(synthetic_history, strategy="psychic")  # type: ignore[arg-type]


def test_rejects_non_positive_games(synthetic_history) -> None:
    predictor = LottoPredictor(synthetic_history, rng=random.Random(0))
    with pytest.raises(ValueError):
        predictor.predict(games=0)


def test_rejects_non_positive_recent_window(synthetic_history) -> None:
    with pytest.raises(ValueError):
        LottoPredictor(synthetic_history, recent_window=0)


def test_result_metadata_reflects_input(synthetic_history) -> None:
    predictor = LottoPredictor(
        synthetic_history,
        strategy="frequency",
        recent_window=30,
        rng=random.Random(7),
    )
    result = predictor.predict(games=5)

    assert result.strategy == "frequency"
    assert result.history_size == len(synthetic_history)
    assert result.window_size == 30
    assert "1 / 8,145,060" in result.disclaimer
