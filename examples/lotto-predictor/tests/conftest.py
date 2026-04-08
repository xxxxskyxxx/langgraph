"""Shared fixtures for lotto-predictor tests.

These fixtures provide a deterministic, self-contained draw history so that
tests never touch the real dhlottery.co.kr API.
"""

from __future__ import annotations

import random
from datetime import date, timedelta

import pytest

from lotto_predictor.fetcher import FIRST_DRAW_DATE, LottoDraw


@pytest.fixture
def synthetic_history() -> list[LottoDraw]:
    """200 reproducible synthetic draws.

    The sampling is uniform over 1..45 so the test fixtures reflect the
    "fair draw" null hypothesis — useful for sanity-checking chi-square
    and frequency statistics.
    """
    rng = random.Random(20250408)
    draws: list[LottoDraw] = []
    for i in range(1, 201):
        numbers = tuple(sorted(rng.sample(range(1, 46), 6)))
        bonus = rng.choice([n for n in range(1, 46) if n not in numbers])
        draw_date = FIRST_DRAW_DATE + timedelta(weeks=i - 1)
        draws.append(
            LottoDraw(
                round=i,
                draw_date=draw_date.isoformat(),
                numbers=numbers,  # type: ignore[arg-type]
                bonus=bonus,
            )
        )
    return draws


@pytest.fixture
def tiny_history() -> list[LottoDraw]:
    """A handful of hand-crafted draws for precise assertions."""
    return [
        LottoDraw(
            round=1,
            draw_date="2024-01-06",
            numbers=(1, 2, 3, 10, 20, 30),
            bonus=45,
        ),
        LottoDraw(
            round=2,
            draw_date="2024-01-13",
            numbers=(1, 4, 5, 11, 21, 31),
            bonus=44,
        ),
        LottoDraw(
            round=3,
            draw_date="2024-01-20",
            numbers=(1, 6, 7, 12, 22, 32),
            bonus=43,
        ),
    ]
