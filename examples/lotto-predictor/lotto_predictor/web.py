"""Lightweight built-in web server for the Lotto 6/45 recommender.

Uses only the Python standard library (``http.server``) so the web UI can
be launched with no extra dependencies beyond what the CLI already needs.

Endpoints
---------

``GET /``
    Serves a single-page HTML client with a form that calls ``/api/predict``.

``GET /api/predict?strategy=balanced&games=5&recent=50&seed=<int>``
    Runs the weighted predictor against the cached history and returns a
    JSON payload with the tickets, metadata, latest draw, and recent-window
    statistics.

The server is intentionally single-process and synchronous — this is a
personal-use tool, not a production service — but the handler factory is
exposed so the module can be unit-tested in isolation.
"""

from __future__ import annotations

import argparse
import json
import logging
import random
from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Sequence
from urllib.parse import parse_qs, urlparse

from lotto_predictor.analyzer import LottoAnalyzer
from lotto_predictor.fetcher import LottoDraw, LottoFetcher
from lotto_predictor.predictor import (
    LottoPredictor,
    PredictionResult,
    Recommendation,
    Strategy,
)

logger = logging.getLogger(__name__)

DEFAULT_CACHE = Path(__file__).resolve().parent.parent / "data" / "draws.json"

VALID_STRATEGIES: frozenset[str] = frozenset(
    {"balanced", "frequency", "recency", "uniform"}
)


INDEX_HTML = """<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>한국 로또 6/45 통계 추천기</title>
<style>
  :root {
    --bg: #0f172a;
    --panel: #1e293b;
    --panel-soft: #273449;
    --text: #e2e8f0;
    --muted: #94a3b8;
    --accent: #38bdf8;
    --accent-hover: #0ea5e9;
    --warn: #fbbf24;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI",
                 "Noto Sans KR", sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.5;
  }
  .container { max-width: 820px; margin: 0 auto; padding: 24px 16px 80px; }
  header h1 { margin: 0 0 4px; font-size: 26px; letter-spacing: -0.02em; }
  header p.subtitle { margin: 0; color: var(--muted); font-size: 14px; }
  .panel {
    background: var(--panel);
    border-radius: 12px;
    padding: 20px;
    margin-top: 20px;
    box-shadow: 0 10px 30px rgba(0,0,0,0.25);
  }
  .row { display: flex; flex-wrap: wrap; gap: 12px; }
  .row > label { flex: 1 1 180px; display: flex; flex-direction: column;
                 font-size: 13px; color: var(--muted); }
  select, input[type=number] {
    margin-top: 4px;
    padding: 8px 10px;
    border-radius: 8px;
    border: 1px solid #334155;
    background: var(--panel-soft);
    color: var(--text);
    font-size: 14px;
  }
  button#run {
    width: 100%;
    margin-top: 16px;
    padding: 12px 16px;
    border-radius: 10px;
    border: none;
    background: var(--accent);
    color: #06283d;
    font-size: 16px;
    font-weight: 700;
    cursor: pointer;
    transition: background 0.15s ease;
  }
  button#run:hover { background: var(--accent-hover); color: #fff; }
  button#run:disabled { opacity: 0.6; cursor: not-allowed; }
  .meta { display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px 16px;
          font-size: 13px; color: var(--muted); }
  .meta b { color: var(--text); }
  .ticket {
    display: flex; align-items: center; justify-content: space-between;
    padding: 12px 14px; margin-top: 10px; border-radius: 10px;
    background: var(--panel-soft);
    flex-wrap: wrap; gap: 8px;
  }
  .ticket .label { font-weight: 700; color: var(--accent); width: 66px; }
  .balls { display: flex; gap: 6px; flex-wrap: wrap; }
  .ball {
    width: 34px; height: 34px; border-radius: 50%;
    display: inline-flex; align-items: center; justify-content: center;
    color: #0f172a; font-weight: 700; font-size: 14px;
    box-shadow: inset 0 -3px 0 rgba(0,0,0,0.15);
  }
  .ball.c1 { background: #fbc400; }  /* 1-10  */
  .ball.c2 { background: #69c8f2; }  /* 11-20 */
  .ball.c3 { background: #ff7272; color: #fff; }  /* 21-30 */
  .ball.c4 { background: #aaaaaa; }  /* 31-40 */
  .ball.c5 { background: #b0d840; }  /* 41-45 */
  .shape { font-size: 12px; color: var(--muted); }
  .stats { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-top: 8px; }
  .stats div { background: var(--panel-soft); padding: 10px 12px;
               border-radius: 8px; font-size: 13px; }
  .stats b { color: var(--accent); }
  .disclaimer {
    margin-top: 20px; padding: 14px 16px; border-radius: 10px;
    background: rgba(251, 191, 36, 0.1); border: 1px solid rgba(251, 191, 36, 0.3);
    color: var(--warn); font-size: 13px;
  }
  .error { color: #fca5a5; margin-top: 10px; font-size: 13px; }
  @media (max-width: 520px) {
    .stats { grid-template-columns: 1fr; }
    .meta { grid-template-columns: 1fr; }
  }
</style>
</head>
<body>
<div class="container">
  <header>
    <h1>한국 로또 6/45 통계 추천기</h1>
    <p class="subtitle">
      과거 당첨번호의 통계 분포를 기반으로 가중 샘플링한 추천 번호입니다.
      <b>당첨 확률은 1 / 8,145,060으로 모든 조합이 동일합니다.</b>
    </p>
  </header>

  <section class="panel">
    <div class="row">
      <label>
        전략 (Strategy)
        <select id="strategy">
          <option value="balanced" selected>balanced (전체+최근+연체 혼합)</option>
          <option value="frequency">frequency (장기 빈도)</option>
          <option value="recency">recency (최근+연체 가중)</option>
          <option value="uniform">uniform (균등)</option>
        </select>
      </label>
      <label>
        게임 수 (Games)
        <input id="games" type="number" min="1" max="20" value="5">
      </label>
      <label>
        최근 N회차 (Window)
        <input id="recent" type="number" min="1" max="1200" value="50">
      </label>
      <label>
        시드 (Seed, optional)
        <input id="seed" type="number" placeholder="예: 42">
      </label>
    </div>
    <button id="run">5게임 번호 생성</button>
    <div id="error" class="error"></div>
  </section>

  <section class="panel" id="resultPanel" hidden>
    <h3 style="margin-top:0">결과</h3>
    <div class="meta" id="meta"></div>
    <div id="tickets" style="margin-top:12px"></div>
    <h4 style="margin:18px 0 6px">최근 N회차 통계</h4>
    <div class="stats" id="stats"></div>
    <div class="disclaimer" id="disclaimer"></div>
  </section>
</div>

<script>
  const runBtn = document.getElementById("run");
  const errorBox = document.getElementById("error");
  const resultPanel = document.getElementById("resultPanel");

  function ballClass(n) {
    if (n <= 10) return "c1";
    if (n <= 20) return "c2";
    if (n <= 30) return "c3";
    if (n <= 40) return "c4";
    return "c5";
  }

  function renderTickets(tickets) {
    const host = document.getElementById("tickets");
    host.innerHTML = "";
    tickets.forEach((t, i) => {
      const row = document.createElement("div");
      row.className = "ticket";
      const label = document.createElement("div");
      label.className = "label";
      label.textContent = `Game ${i + 1}`;
      const balls = document.createElement("div");
      balls.className = "balls";
      t.numbers.forEach((n) => {
        const span = document.createElement("span");
        span.className = `ball ${ballClass(n)}`;
        span.textContent = n;
        balls.appendChild(span);
      });
      const shape = document.createElement("div");
      shape.className = "shape";
      shape.textContent = `합 ${t.sum}  ·  홀짝 ${t.odd_even[0]}:${t.odd_even[1]}`;
      row.appendChild(label);
      row.appendChild(balls);
      row.appendChild(shape);
      host.appendChild(row);
    });
  }

  function renderMeta(data) {
    const meta = document.getElementById("meta");
    const latest = data.latest_draw;
    meta.innerHTML = `
      <div>전략: <b>${data.strategy}</b></div>
      <div>히스토리: <b>${data.history_size}회차</b></div>
      <div>최근 윈도우: <b>${data.window_size}회차</b></div>
      <div>카이제곱: <b>${data.chi_square.toFixed(2)}</b> (기대 ${data.expected_frequency.toFixed(2)})</div>
      <div>최신 회차: <b>${latest.round}회</b> (${latest.draw_date})</div>
      <div>당첨 번호: <b>${latest.numbers.join(", ")}</b> + ${latest.bonus}</div>
    `;
  }

  function renderStats(stats) {
    const host = document.getElementById("stats");
    host.innerHTML = `
      <div><b>Hot</b>: ${stats.hot.join(", ")}</div>
      <div><b>Cold</b>: ${stats.cold.join(", ")}</div>
      <div><b>Overdue</b>: ${stats.overdue.join(", ")}</div>
      <div><b>P(win)</b>: 1 / 8,145,060</div>
    `;
  }

  async function run() {
    errorBox.textContent = "";
    runBtn.disabled = true;
    runBtn.textContent = "계산 중...";
    try {
      const params = new URLSearchParams({
        strategy: document.getElementById("strategy").value,
        games: document.getElementById("games").value,
        recent: document.getElementById("recent").value,
      });
      const seed = document.getElementById("seed").value;
      if (seed !== "") params.set("seed", seed);

      const res = await fetch(`/api/predict?${params.toString()}`);
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.error || `HTTP ${res.status}`);
      }
      renderMeta(data);
      renderTickets(data.tickets);
      renderStats(data.stats);
      document.getElementById("disclaimer").textContent = data.disclaimer;
      resultPanel.hidden = false;
    } catch (e) {
      errorBox.textContent = `오류: ${e.message}`;
    } finally {
      runBtn.disabled = false;
      runBtn.textContent = "5게임 번호 생성";
    }
  }

  runBtn.addEventListener("click", run);
  // Auto-run once on load for convenience.
  run();
</script>
</body>
</html>
"""


def build_payload(
    draws: Sequence[LottoDraw],
    strategy: Strategy,
    games: int,
    recent_window: int,
    seed: int | None,
) -> dict:
    """Run the predictor and shape a JSON-serialisable response."""
    rng = random.Random(seed) if seed is not None else None
    predictor = LottoPredictor(
        draws,
        strategy=strategy,
        recent_window=recent_window,
        rng=rng,
    )
    result: PredictionResult = predictor.predict(games=games)

    analyzer = LottoAnalyzer(draws)
    report = analyzer.report(recent=result.window_size)

    latest = draws[-1]
    return {
        "strategy": result.strategy,
        "history_size": result.history_size,
        "window_size": result.window_size,
        "chi_square": result.chi_square,
        "expected_frequency": result.expected_frequency,
        "theoretical_win_probability": result.theoretical_win_probability,
        "latest_draw": {
            "round": latest.round,
            "draw_date": latest.draw_date,
            "numbers": list(latest.numbers),
            "bonus": latest.bonus,
        },
        "tickets": [_ticket_to_dict(t) for t in result.tickets],
        "stats": {
            "hot": report.hot_numbers,
            "cold": report.cold_numbers,
            "overdue": report.overdue_numbers,
        },
        "disclaimer": result.disclaimer,
    }


def _ticket_to_dict(ticket: Recommendation) -> dict:
    return {
        "numbers": list(ticket.numbers),
        "sum": ticket.sum_value,
        "odd_even": list(ticket.odd_even),
        "range_bands": list(ticket.range_bands),
    }


def make_handler(draws: Sequence[LottoDraw]) -> type[BaseHTTPRequestHandler]:
    """Return an ``HTTPServer`` handler class bound to the given draws."""
    if not draws:
        raise ValueError("draws must be non-empty")

    bound_draws = list(draws)

    class LottoHandler(BaseHTTPRequestHandler):
        server_version = "LottoPredictor/0.1"

        def do_GET(self) -> None:  # noqa: N802 (http.server API)
            parsed = urlparse(self.path)
            if parsed.path == "/" or parsed.path == "/index.html":
                self._write(200, "text/html; charset=utf-8", INDEX_HTML.encode("utf-8"))
                return
            if parsed.path == "/api/predict":
                self._handle_predict(parse_qs(parsed.query))
                return
            self._write_json(404, {"error": "not found"})

        def _handle_predict(self, query: dict[str, list[str]]) -> None:
            try:
                strategy = _pick(query, "strategy", "balanced")
                if strategy not in VALID_STRATEGIES:
                    raise ValueError(f"unknown strategy: {strategy}")
                games = int(_pick(query, "games", "5"))
                if not 1 <= games <= 20:
                    raise ValueError("games must be between 1 and 20")
                recent = int(_pick(query, "recent", "50"))
                if recent <= 0:
                    raise ValueError("recent must be positive")
                raw_seed = _pick(query, "seed", "")
                seed = int(raw_seed) if raw_seed != "" else None
            except ValueError as exc:
                self._write_json(400, {"error": str(exc)})
                return

            try:
                payload = build_payload(
                    bound_draws,
                    strategy=strategy,  # type: ignore[arg-type]
                    games=games,
                    recent_window=recent,
                    seed=seed,
                )
            except ValueError as exc:
                self._write_json(400, {"error": str(exc)})
                return

            self._write_json(200, payload)

        def _write_json(self, status: int, body: dict) -> None:
            raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
            self._write(status, "application/json; charset=utf-8", raw)

        def _write(self, status: int, content_type: str, body: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args) -> None:  # noqa: A002
            logger.info("%s - %s", self.address_string(), format % args)

    return LottoHandler


def serve(
    draws: Sequence[LottoDraw],
    host: str = "127.0.0.1",
    port: int = 8000,
) -> None:
    """Start the HTTP server and block forever."""
    handler = make_handler(draws)
    httpd = HTTPServer((host, port), handler)
    print(
        f"Serving Lotto 6/45 recommender at http://{host}:{port}  "
        f"(history={len(draws)} draws). Press Ctrl+C to stop."
    )
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down.")
    finally:
        httpd.server_close()


def _pick(query: dict[str, list[str]], key: str, default: str) -> str:
    values = query.get(key)
    if not values:
        return default
    return values[0]


# -- CLI ------------------------------------------------------------------


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lotto-predict-web",
        description=(
            "Start a local web UI for the Korean Lotto 6/45 recommender. "
            "Does NOT improve the 1/8,145,060 winning probability."
        ),
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Do not hit the network; use whatever is already in the cache.",
    )
    parser.add_argument(
        "--max-new-rounds",
        type=int,
        default=None,
        help="Safety cap on how many new draws to fetch before serving.",
    )
    parser.add_argument("--verbose", "-v", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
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
                logger.warning("Network update failed (%s); using cache.", exc)
                draws = fetcher.load_cache()
    finally:
        fetcher.close()

    if not draws:
        print(
            "ERROR: No draw history available. Run without --offline to "
            "populate the cache from dhlottery.co.kr.",
        )
        return 2

    serve(draws, host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
