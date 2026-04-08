"""Tests for the built-in web server and JSON API."""

from __future__ import annotations

import json
import threading
from http.client import HTTPConnection
from http.server import HTTPServer
from urllib.parse import urlencode

import pytest

from lotto_predictor.analyzer import NUMBERS_PER_DRAW
from lotto_predictor.web import (
    INDEX_HTML,
    VALID_STRATEGIES,
    build_payload,
    make_handler,
)


@pytest.fixture
def server(synthetic_history):
    """Spin up a real HTTPServer on an ephemeral port for the test."""
    handler = make_handler(synthetic_history)
    httpd = HTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    host, port = httpd.server_address[:2]
    try:
        yield host, port
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=5)


def _get(server, path: str) -> tuple[int, dict, bytes]:
    host, port = server
    conn = HTTPConnection(host, port, timeout=5)
    try:
        conn.request("GET", path)
        resp = conn.getresponse()
        body = resp.read()
        return resp.status, dict(resp.getheaders()), body
    finally:
        conn.close()


# -- build_payload unit tests -------------------------------------------


def test_build_payload_shape(synthetic_history) -> None:
    payload = build_payload(
        synthetic_history,
        strategy="balanced",
        games=5,
        recent_window=50,
        seed=42,
    )
    assert payload["strategy"] == "balanced"
    assert payload["history_size"] == len(synthetic_history)
    assert payload["window_size"] == 50
    assert len(payload["tickets"]) == 5
    for ticket in payload["tickets"]:
        assert len(ticket["numbers"]) == NUMBERS_PER_DRAW
        assert ticket["sum"] == sum(ticket["numbers"])
        assert sum(ticket["odd_even"]) == NUMBERS_PER_DRAW
        assert sum(ticket["range_bands"]) == NUMBERS_PER_DRAW
    assert payload["latest_draw"]["round"] == synthetic_history[-1].round
    assert "hot" in payload["stats"]
    assert "1 / 8,145,060" in payload["disclaimer"]


def test_build_payload_respects_seed(synthetic_history) -> None:
    a = build_payload(synthetic_history, "balanced", 5, 50, seed=7)
    b = build_payload(synthetic_history, "balanced", 5, 50, seed=7)
    assert [t["numbers"] for t in a["tickets"]] == [
        t["numbers"] for t in b["tickets"]
    ]


def test_valid_strategies_constant_matches_public_choices() -> None:
    assert VALID_STRATEGIES == frozenset(
        {"balanced", "frequency", "recency", "uniform"}
    )


def test_make_handler_rejects_empty_draws() -> None:
    with pytest.raises(ValueError):
        make_handler([])


# -- end-to-end HTTP tests ----------------------------------------------


def test_get_index_returns_html(server) -> None:
    status, headers, body = _get(server, "/")
    assert status == 200
    assert "text/html" in headers["Content-Type"]
    assert b"\xed\x95\x9c\xea\xb5\xad \xeb\xa1\x9c\xeb\x98\x90" in body  # "한국 로또"
    # Sanity check that the client-side script is present.
    assert b"/api/predict" in body


def test_index_html_constant_is_well_formed() -> None:
    # Avoid an accidental stray brace breaking the template.
    assert INDEX_HTML.count("<html") == 1
    assert INDEX_HTML.count("</html>") == 1


def test_get_api_predict_returns_json(server) -> None:
    params = urlencode({"strategy": "balanced", "games": "5", "seed": "42"})
    status, headers, body = _get(server, f"/api/predict?{params}")
    assert status == 200
    assert "application/json" in headers["Content-Type"]
    data = json.loads(body)
    assert data["strategy"] == "balanced"
    assert len(data["tickets"]) == 5
    assert data["tickets"][0]["numbers"] == sorted(data["tickets"][0]["numbers"])


def test_api_predict_respects_strategy(server) -> None:
    for strategy in sorted(VALID_STRATEGIES):
        params = urlencode({"strategy": strategy, "games": "3", "seed": "1"})
        status, _, body = _get(server, f"/api/predict?{params}")
        assert status == 200
        data = json.loads(body)
        assert data["strategy"] == strategy
        assert len(data["tickets"]) == 3


def test_api_predict_rejects_unknown_strategy(server) -> None:
    status, _, body = _get(server, "/api/predict?strategy=psychic")
    assert status == 400
    assert b"unknown strategy" in body


def test_api_predict_rejects_out_of_range_games(server) -> None:
    status, _, body = _get(server, "/api/predict?games=0")
    assert status == 400
    assert b"games" in body

    status, _, body = _get(server, "/api/predict?games=999")
    assert status == 400


def test_api_predict_rejects_bad_seed(server) -> None:
    status, _, _ = _get(server, "/api/predict?seed=not-a-number")
    assert status == 400


def test_unknown_path_returns_404(server) -> None:
    status, _, body = _get(server, "/nope")
    assert status == 404
    assert b"not found" in body
