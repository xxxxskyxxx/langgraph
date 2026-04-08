"""Tests for the dhlottery fetcher and its cache."""

from __future__ import annotations

import json
from datetime import date

import httpx
import pytest

from lotto_predictor.fetcher import (
    FIRST_DRAW_DATE,
    LottoDraw,
    LottoFetcher,
    _estimate_latest_round,
    _parse_api_payload,
)


def _mock_draw_payload(round_no: int) -> dict:
    return {
        "returnValue": "success",
        "drwNo": round_no,
        "drwNoDate": "2024-01-06",
        "drwtNo1": 3,
        "drwtNo2": 1,
        "drwtNo3": 14,
        "drwtNo4": 27,
        "drwtNo5": 40,
        "drwtNo6": 42,
        "bnusNo": 22,
    }


def test_parse_api_payload_sorts_numbers() -> None:
    draw = _parse_api_payload(_mock_draw_payload(1100))
    assert draw.round == 1100
    assert draw.numbers == (1, 3, 14, 27, 40, 42)
    assert draw.bonus == 22


def test_estimate_latest_round_is_monotonic() -> None:
    early = _estimate_latest_round(date(2003, 1, 1))
    later = _estimate_latest_round(date(2024, 1, 1))
    assert later > early
    assert early >= 1


def test_estimate_latest_round_before_first_draw_is_one() -> None:
    before = _estimate_latest_round(date(2000, 1, 1))
    assert before == 1


def test_cache_roundtrip(tmp_path, tiny_history) -> None:
    cache = tmp_path / "draws.json"
    fetcher = LottoFetcher(cache)
    try:
        fetcher.save_cache(tiny_history)
        loaded = fetcher.load_cache()
    finally:
        fetcher.close()

    assert [d.round for d in loaded] == [1, 2, 3]
    assert loaded[0].numbers == (1, 2, 3, 10, 20, 30)
    assert loaded[0].bonus == 45

    # JSON file should be valid and well-formed.
    raw = json.loads(cache.read_text(encoding="utf-8"))
    assert isinstance(raw, list)
    assert raw[0]["round"] == 1


def test_load_cache_handles_missing_file(tmp_path) -> None:
    fetcher = LottoFetcher(tmp_path / "nope.json")
    try:
        assert fetcher.load_cache() == []
    finally:
        fetcher.close()


def test_load_cache_handles_corrupt_file(tmp_path) -> None:
    cache = tmp_path / "bad.json"
    cache.write_text("{not json}", encoding="utf-8")
    fetcher = LottoFetcher(cache)
    try:
        assert fetcher.load_cache() == []
    finally:
        fetcher.close()


def test_fetch_round_rejects_non_positive(tmp_path) -> None:
    fetcher = LottoFetcher(tmp_path / "c.json")
    try:
        with pytest.raises(ValueError):
            fetcher.fetch_round(0)
    finally:
        fetcher.close()


def test_fetch_round_returns_none_on_unknown_round(tmp_path) -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, json={"returnValue": "fail"})

    transport = httpx.MockTransport(handler)
    client = httpx.Client(transport=transport)
    fetcher = LottoFetcher(tmp_path / "c.json", client=client)
    try:
        assert fetcher.fetch_round(999999) is None
    finally:
        fetcher.close()
        client.close()
    assert len(calls) == 1


def test_update_fetches_until_unknown_round(tmp_path) -> None:
    served: dict[int, dict] = {
        1: _mock_draw_payload(1),
        2: _mock_draw_payload(2),
        3: _mock_draw_payload(3),
    }

    def handler(request: httpx.Request) -> httpx.Response:
        drw_no = int(request.url.params["drwNo"])
        if drw_no in served:
            return httpx.Response(200, json=served[drw_no])
        return httpx.Response(200, json={"returnValue": "fail"})

    transport = httpx.MockTransport(handler)
    client = httpx.Client(transport=transport)
    fetcher = LottoFetcher(tmp_path / "c.json", client=client)
    try:
        draws = fetcher.update(max_rounds=10)
    finally:
        fetcher.close()
        client.close()

    assert [d.round for d in draws] == [1, 2, 3]
    # Cache is persisted so a second invocation can load without network.
    persisted = LottoFetcher(tmp_path / "c.json").load_cache()
    assert [d.round for d in persisted] == [1, 2, 3]


def test_update_resumes_from_existing_cache(tmp_path) -> None:
    cache = tmp_path / "c.json"
    seed = [
        LottoDraw(
            round=1,
            draw_date="2002-12-07",
            numbers=(10, 23, 29, 33, 37, 40),
            bonus=16,
        )
    ]
    LottoFetcher(cache).save_cache(seed)

    def handler(request: httpx.Request) -> httpx.Response:
        drw_no = int(request.url.params["drwNo"])
        if drw_no == 2:
            return httpx.Response(200, json=_mock_draw_payload(2))
        return httpx.Response(200, json={"returnValue": "fail"})

    transport = httpx.MockTransport(handler)
    client = httpx.Client(transport=transport)
    fetcher = LottoFetcher(cache, client=client)
    try:
        draws = fetcher.update(max_rounds=5)
    finally:
        fetcher.close()
        client.close()

    assert [d.round for d in draws] == [1, 2]


def test_first_draw_date_constant() -> None:
    # The first Korean Lotto 6/45 drawing was on 2002-12-07.
    assert FIRST_DRAW_DATE == date(2002, 12, 7)
