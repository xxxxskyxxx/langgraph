# lotto-predictor

Statistical recommender for the Korean Lotto 6/45 (동행복권) draw.

> **Important.** Each Korean Lotto 6/45 draw is an independent, uniformly
> random event. The theoretical probability of any single 6-number ticket
> winning the jackpot is exactly
>
> ```
> 1 / C(45, 6) = 1 / 8,145,060 ≈ 1.2277e-7
> ```
>
> No amount of historical analysis can change that number. This tool does
> **not** "predict the winning numbers" in the literal sense — it produces
> statistically grounded ticket recommendations from historical draw data.

## What it does

1. **Fetches history** from the official `dhlottery.co.kr` JSON endpoint and
   caches every round to `data/draws.json` for offline use.
2. **Analyses the history** to compute:
   - per-number frequency (full history and recent window)
   - recency gap (draws since last appearance)
   - pair co-occurrence matrix
   - sum / odd-even / range-band distributions
   - Pearson chi-square statistic against the fair-draw null hypothesis
3. **Recommends 5 tickets** (configurable) by weighted sampling under a
   chosen strategy, and filters candidate tickets whose shape falls outside
   the historical envelope.

## Weighting strategies

| Strategy    | Weight formula (unnormalised)                                                            |
| ----------- | ---------------------------------------------------------------------------------------- |
| `uniform`   | `1` (flat — equivalent to pure random sampling)                                          |
| `frequency` | Laplace-smoothed long-run frequency divided by the fair baseline                         |
| `recency`   | `0.6 * recent_smoothed + 0.4 * (1 + gap / max_gap)`                                      |
| `balanced`  | `0.5 * full_smoothed + 0.3 * recent_smoothed + 0.2 * (1 + gap / max_gap)` *(default)*    |

All strategies use a Laplace prior (`+1` in the numerator, `+45` in the
denominator) so that no number is ever assigned zero weight.

## Acceptance filter

After sampling, each candidate ticket must satisfy:

- Odd/even count `∈ {1, 2, 3, 4, 5}` (rejects 0-6 and 6-0 splits)
- Sum within `1.25 * stdev` of the historical mean
- No single 9-number band (1-9, 10-18, 19-27, 28-36, 37-45) contains more
  than 4 of the six numbers
- Not a fully consecutive sequence (e.g. 1-2-3-4-5-6)

If the filter rejects too aggressively on a tiny history, the predictor
gracefully falls back to unfiltered weighted samples to still deliver the
requested number of games.

## Installation

```bash
cd examples/lotto-predictor
make install
```

## Usage

### CLI

```bash
# 5 tickets using the default balanced strategy
lotto-predict

# 10 tickets weighted by long-run frequency, showing statistics
lotto-predict --games 10 --strategy frequency --show-stats

# Reproducible output for a fixed seed
lotto-predict --seed 42

# Work entirely from the local cache (no network)
lotto-predict --offline
```

### Web UI

The same recommender ships with a zero-dependency web front-end that runs on
Python's built-in ``http.server``:

```bash
lotto-predict-web                         # serves http://127.0.0.1:8000
lotto-predict-web --port 9000 --offline   # custom port, no network
```

Open the printed URL in a browser. The page auto-runs one prediction on
load and lets you:

- Pick a weighting strategy (balanced / frequency / recency / uniform)
- Choose the number of games (1-20)
- Set the recent-window size
- Optionally pin a random seed for reproducible output

Under the hood the page calls the JSON API directly, so you can also use
it from any HTTP client:

```bash
curl 'http://127.0.0.1:8000/api/predict?strategy=balanced&games=5&seed=42'
```

Sample response:

```json
{
  "strategy": "balanced",
  "history_size": 1156,
  "window_size": 50,
  "chi_square": 38.72,
  "expected_frequency": 6.67,
  "theoretical_win_probability": 1.2277380399898834e-07,
  "latest_draw": { "round": 1156, "draw_date": "2025-03-29",
                   "numbers": [3, 14, 22, 28, 30, 35], "bonus": 9 },
  "tickets": [
    { "numbers": [3, 7, 14, 22, 31, 40], "sum": 117,
      "odd_even": [3, 3], "range_bands": [1, 1, 2, 1, 1] }
  ],
  "stats": { "hot": [...], "cold": [...], "overdue": [...] },
  "disclaimer": "Each Lotto 6/45 draw is independent. ..."
}
```

Example output:

```
============================================================
Korean Lotto 6/45 — Statistical Recommendation
============================================================
History size       : 1156 draws
Latest draw        : round 1156 (2025-03-29) [3, 14, 22, 28, 30, 35] + bonus 9
Strategy           : balanced
Recent window      : last 50 draws
Chi-square vs fair : 38.72 (expected freq/number ≈ 6.67)
Theoretical P(win) : 1.228e-07 (= 1 / 8,145,060)

Recommended tickets:
  Game 1: [ 3  7 14 22 31 40]   sum=117   odd/even=3:3   bands=(1, 1, 2, 1, 1)
  Game 2: [ 8 12 19 27 33 44]   sum=143   odd/even=2:4   bands=(0, 2, 2, 1, 1)
  ...

NOTE: Each Lotto 6/45 draw is independent. These recommendations are based
      on statistical properties of historical draws and do NOT improve the
      theoretical winning probability of 1 / 8,145,060.
```

## Running the tests

```bash
make test              # run the full test suite
TEST=tests/test_predictor.py make test   # run one file
```

The test suite uses synthetic fixture data and mocked HTTP transports, so
it never contacts the real dhlottery API.

## Project layout

```
examples/lotto-predictor/
├── Makefile
├── README.md
├── pyproject.toml
├── data/                     # local JSON cache populated on first run
├── lotto_predictor/
│   ├── __init__.py
│   ├── analyzer.py           # statistics over draw history
│   ├── cli.py                # argparse-based CLI entry point
│   ├── fetcher.py            # dhlottery.co.kr client + on-disk cache
│   ├── predictor.py          # weighted ticket generator
│   └── web.py                # built-in HTTP server + HTML front-end
└── tests/
    ├── conftest.py           # synthetic history fixtures
    ├── test_analyzer.py
    ├── test_cli.py
    ├── test_fetcher.py
    ├── test_predictor.py
    └── test_web.py
```
