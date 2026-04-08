"""Fetch historical Korean Lotto 6/45 draws from the official dhlottery API.

The Dong-Haeng Lottery (동행복권) exposes a public JSON endpoint that returns
one draw at a time::

    https://www.dhlottery.co.kr/common.do?method=getLottoNumber&drwNo=<round>

This module wraps that endpoint with on-disk JSON caching so that the full
history is fetched exactly once and subsequent runs only pull the most recent
missing rounds.
"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Iterable

import httpx

logger = logging.getLogger(__name__)

DHLOTTERY_URL = "https://www.dhlottery.co.kr/common.do"
# First Korean Lotto 6/45 draw: 2002-12-07. Each subsequent draw is one week
# later (Saturday). We use this to bound the "latest round" guess.
FIRST_DRAW_DATE = date(2002, 12, 7)


@dataclass(frozen=True)
class LottoDraw:
    """A single Korean Lotto 6/45 draw result."""

    round: int
    draw_date: str  # ISO date string, e.g. "2024-01-06"
    numbers: tuple[int, int, int, int, int, int]
    bonus: int

    def as_set(self) -> frozenset[int]:
        return frozenset(self.numbers)

    def to_dict(self) -> dict:
        return {
            "round": self.round,
            "draw_date": self.draw_date,
            "numbers": list(self.numbers),
            "bonus": self.bonus,
        }

    @classmethod
    def from_dict(cls, payload: dict) -> "LottoDraw":
        return cls(
            round=int(payload["round"]),
            draw_date=str(payload["draw_date"]),
            numbers=tuple(sorted(int(n) for n in payload["numbers"])),  # type: ignore[arg-type]
            bonus=int(payload["bonus"]),
        )


class LottoFetcher:
    """Fetch and cache Korean Lotto 6/45 historical draws.

    Parameters
    ----------
    cache_path:
        JSON file used as the local cache. Created on first use.
    client:
        Optional ``httpx.Client``. Mainly for dependency injection in tests.
    timeout:
        Request timeout in seconds when a client is constructed internally.
    """

    def __init__(
        self,
        cache_path: str | Path,
        client: httpx.Client | None = None,
        timeout: float = 10.0,
    ) -> None:
        self.cache_path = Path(cache_path)
        self._external_client = client is not None
        self._client = client or httpx.Client(timeout=timeout)

    # -- public API -------------------------------------------------------

    def load_cache(self) -> list[LottoDraw]:
        """Return the cached draws sorted by round ascending."""
        if not self.cache_path.exists():
            return []
        try:
            raw = json.loads(self.cache_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Cache unreadable (%s); starting empty.", exc)
            return []
        draws = [LottoDraw.from_dict(item) for item in raw]
        draws.sort(key=lambda d: d.round)
        return draws

    def save_cache(self, draws: Iterable[LottoDraw]) -> None:
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        payload = [d.to_dict() for d in sorted(draws, key=lambda d: d.round)]
        self.cache_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def fetch_round(self, round_no: int) -> LottoDraw | None:
        """Fetch a single draw. Returns ``None`` if the round does not exist."""
        if round_no <= 0:
            raise ValueError("round_no must be positive")
        response = self._client.get(
            DHLOTTERY_URL,
            params={"method": "getLottoNumber", "drwNo": round_no},
        )
        response.raise_for_status()
        data = response.json()
        if data.get("returnValue") != "success":
            return None
        return _parse_api_payload(data)

    def update(self, max_rounds: int | None = None) -> list[LottoDraw]:
        """Bring the local cache up to date with the latest published draw.

        Parameters
        ----------
        max_rounds:
            Optional safety cap on how many new rounds to fetch in a single
            call. Useful to avoid very long fetches on a fresh cache.

        Returns the fully up-to-date list of draws sorted by round ascending.
        """
        cached = self.load_cache()
        cached_by_round = {d.round: d for d in cached}
        next_round = (max(cached_by_round) + 1) if cached_by_round else 1
        upper_bound = _estimate_latest_round()
        if max_rounds is not None:
            upper_bound = min(upper_bound, next_round + max_rounds - 1)

        current = next_round
        new_draws: list[LottoDraw] = []
        while current <= upper_bound:
            draw = self.fetch_round(current)
            if draw is None:
                # We overshot the latest published round.
                break
            new_draws.append(draw)
            current += 1

        if new_draws:
            merged = list(cached_by_round.values()) + new_draws
            merged.sort(key=lambda d: d.round)
            self.save_cache(merged)
            return merged
        return sorted(cached_by_round.values(), key=lambda d: d.round)

    def close(self) -> None:
        if not self._external_client:
            self._client.close()

    def __enter__(self) -> "LottoFetcher":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()


# -- helpers --------------------------------------------------------------


def _parse_api_payload(data: dict) -> LottoDraw:
    numbers = tuple(
        sorted(
            int(data[f"drwtNo{i}"]) for i in range(1, 7)
        )
    )
    return LottoDraw(
        round=int(data["drwNo"]),
        draw_date=str(data["drwNoDate"]),
        numbers=numbers,  # type: ignore[arg-type]
        bonus=int(data["bnusNo"]),
    )


def _estimate_latest_round(today: date | None = None) -> int:
    """Upper bound on the number of draws that could exist today.

    The Korean Lotto draws once per week on Saturday. We compute the number
    of Saturdays that have elapsed since the first draw and add a small
    buffer so that ``fetch_round`` can authoritatively detect the real end
    via ``returnValue != "success"``.
    """
    today = today or datetime.now().date()
    delta_days = (today - FIRST_DRAW_DATE).days
    if delta_days < 0:
        return 1
    weeks = delta_days // 7 + 1
    return weeks + 2  # small buffer
