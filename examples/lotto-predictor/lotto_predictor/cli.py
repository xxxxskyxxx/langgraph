"""Command-line entry point for the Lotto 6/45 recommender.

Usage
-----

.. code-block:: bash

    lotto-predict                       # 5 tickets using balanced strategy
    lotto-predict --strategy frequency  # weight by long-run frequency
    lotto-predict --games 10            # generate 10 tickets
    lotto-predict --seed 42             # reproducible output
    lotto-predict --offline             # skip network, use existing cache
    lotto-predict --cache ./my.json     # custom cache file

The tool fetches missing draws from the official dhlottery API on first
run, caches them to ``data/draws.json`` next to the package, and then
produces recommendations from the cached history.
"""

from __future__ import annotations

import argparse
import logging
import random
import sys
from pathlib import Path

from lotto_predictor.analyzer import LottoAnalyzer
from lotto_predictor.fetcher import LottoFetcher
from lotto_predictor.predictor import (
    LottoPredictor,
    PredictionResult,
    Recommendation,
    Strategy,
)

DEFAULT_CACHE = Path(__file__).resolve().parent.parent / "data" / "draws.json"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lotto-predict",
        description=(
            "Statistical recommender for Korean Lotto 6/45. "
            "Does NOT improve the 1/8,145,060 winning probability."
        ),
    )
    parser.add_argument(
        "--games",
        "-g",
        type=int,
        default=5,
        help="Number of tickets to generate (default: 5).",
    )
    parser.add_argument(
        "--strategy",
        "-s",
        choices=["balanced", "frequency", "recency", "uniform"],
        default="balanced",
        help="Weighting strategy (default: balanced).",
    )
    parser.add_argument(
        "--recent-window",
        "-w",
        type=int,
        default=50,
        help="How many most-recent draws define the 'recent' window.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Random seed for reproducible sampling.",
    )
    parser.add_argument(
        "--cache",
        type=Path,
        default=DEFAULT_CACHE,
        help=f"Path to the draw cache JSON file (default: {DEFAULT_CACHE}).",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Do not hit the network; use whatever is already in the cache.",
    )
    parser.add_argument(
        "--max-new-rounds",
        type=int,
        default=None,
        help="Safety cap on how many new draws to fetch per invocation.",
    )
    parser.add_argument(
        "--show-stats",
        action="store_true",
        help="Print hot/cold/overdue numbers alongside recommendations.",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Enable verbose logging.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
    )

    fetcher = LottoFetcher(args.cache)
    try:
        if args.offline:
            draws = fetcher.load_cache()
        else:
            try:
                draws = fetcher.update(max_rounds=args.max_new_rounds)
            except Exception as exc:  # noqa: BLE001
                logging.warning("Network update failed (%s); using cache.", exc)
                draws = fetcher.load_cache()
    finally:
        fetcher.close()

    if not draws:
        print(
            "ERROR: No draw history available. Run without --offline to "
            "populate the cache from dhlottery.co.kr.",
            file=sys.stderr,
        )
        return 2

    rng = random.Random(args.seed) if args.seed is not None else None
    predictor = LottoPredictor(
        draws,
        strategy=args.strategy,
        recent_window=args.recent_window,
        rng=rng,
    )
    result = predictor.predict(games=args.games)
    _print_result(result, show_stats=args.show_stats, draws=draws)
    return 0


def _print_result(
    result: PredictionResult,
    show_stats: bool,
    draws,
) -> None:
    latest = draws[-1]
    print("=" * 60)
    print("Korean Lotto 6/45 — Statistical Recommendation")
    print("=" * 60)
    print(f"History size       : {result.history_size} draws")
    print(
        f"Latest draw        : round {latest.round} "
        f"({latest.draw_date}) {list(latest.numbers)} + bonus {latest.bonus}"
    )
    print(f"Strategy           : {result.strategy}")
    print(f"Recent window      : last {result.window_size} draws")
    print(
        f"Chi-square vs fair : {result.chi_square:.2f} "
        f"(expected freq/number ≈ {result.expected_frequency:.2f})"
    )
    print(
        f"Theoretical P(win) : {result.theoretical_win_probability:.3e} "
        f"(= 1 / 8,145,060)"
    )
    print()
    print("Recommended tickets:")
    for i, ticket in enumerate(result.tickets, start=1):
        _print_ticket(i, ticket)

    if show_stats:
        analyzer = LottoAnalyzer(draws)
        report = analyzer.report(recent=result.window_size)
        print()
        print("-- Recent-window statistics --")
        print(f"Hot numbers     : {report.hot_numbers}")
        print(f"Cold numbers    : {report.cold_numbers}")
        print(f"Overdue numbers : {report.overdue_numbers}")

    print()
    print("NOTE:", result.disclaimer)


def _print_ticket(index: int, ticket: Recommendation) -> None:
    nums = " ".join(f"{n:>2}" for n in ticket.numbers)
    print(
        f"  Game {index}: [{nums}]"
        f"   sum={ticket.sum_value:3d}"
        f"   odd/even={ticket.odd_even[0]}:{ticket.odd_even[1]}"
        f"   bands={ticket.range_bands}"
    )


if __name__ == "__main__":
    raise SystemExit(main())
