"""Smoke tests for the CLI entry point, exercising the offline mode."""

from __future__ import annotations

import json

from lotto_predictor.cli import main
from lotto_predictor.fetcher import LottoFetcher


def test_cli_offline_run(tmp_path, capsys, synthetic_history) -> None:
    cache = tmp_path / "draws.json"
    LottoFetcher(cache).save_cache(synthetic_history)

    rc = main(
        [
            "--offline",
            "--cache",
            str(cache),
            "--games",
            "5",
            "--seed",
            "2025",
            "--show-stats",
        ]
    )

    assert rc == 0
    out = capsys.readouterr().out
    assert "Korean Lotto 6/45" in out
    assert "Game 1" in out
    assert "Game 5" in out
    assert "1 / 8,145,060" in out
    # --show-stats should emit the recent-window breakdown.
    assert "Hot numbers" in out
    assert "Cold numbers" in out
    assert "Overdue numbers" in out


def test_cli_offline_with_empty_cache_exits_with_error(tmp_path, capsys) -> None:
    cache = tmp_path / "draws.json"
    cache.write_text(json.dumps([]), encoding="utf-8")
    rc = main(["--offline", "--cache", str(cache)])
    assert rc == 2
    err = capsys.readouterr().err
    assert "No draw history" in err


def test_cli_reproducible_with_seed(tmp_path, capsys, synthetic_history) -> None:
    cache = tmp_path / "draws.json"
    LottoFetcher(cache).save_cache(synthetic_history)

    main(["--offline", "--cache", str(cache), "--seed", "111"])
    first = capsys.readouterr().out

    main(["--offline", "--cache", str(cache), "--seed", "111"])
    second = capsys.readouterr().out

    # The ticket section should be byte-for-byte identical under a fixed seed.
    first_games = [line for line in first.splitlines() if line.startswith("  Game ")]
    second_games = [line for line in second.splitlines() if line.startswith("  Game ")]
    assert first_games == second_games
    assert len(first_games) == 5
