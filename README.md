# Agentic Trader

A multi-agent paper-trading system. Four LLM agents share a simulated $100,000 brokerage
account and trade eight US stocks using live prices, fundamentals and news from Yahoo Finance.

No real money is involved: the broker, its fills, margin and history are simulated locally and
stored in `trader.db`. This is a research and learning project, not investment advice.

## Quick start

```bash
git clone git@github.com:Yeash1213/Agentic-Trader.git
cd Agentic-Trader
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # then put your OpenAI API key in .env
python trading_floor.py         # run one trading session
python dashboard/app.py         # dashboard at http://localhost:7860
```

See [Setup](#setup) and [Running](#running) for details.

## How it works

Each trading session runs in two phases:

```
Phase 1 (in parallel)                      Phase 2
  Fundamental analyst ─┐
  Technical analyst  ──┼── 3 written reports ──► Head trader ──► buy / sell / short / cover
  Sentiment analyst  ──┘                        (the only agent that can trade)
```

1. Three analysts each scan the stock universe with their own tools and write a report with a
   BUY / HOLD / SELL / SHORT call and a conviction level for each stock.
2. The head trader reads the three reports and the current portfolio, decides what to trade, and
   places the trades. It is told to weight fundamentals 40%, technicals 35% and sentiment 25%.
3. A portfolio snapshot is saved, which the dashboard plots over time.

The agents are built on the [OpenAI Agents SDK](https://github.com/openai/openai-agents-python).
Their tools are served by five small [MCP](https://modelcontextprotocol.io) servers, each started
as a separate process for the session:

| Agent | MCP server | Tools |
|---|---|---|
| Fundamental analyst | `servers/fundamental_server.py` | `analyze_fundamentals`, `scan_all_fundamentals` |
| Technical analyst | `servers/technical_server.py` | `analyze_technicals`, `scan_all_technicals` |
| Sentiment analyst | `servers/sentiment_server.py` | `analyze_sentiment`, `scan_all_sentiment` |
| Head trader | `servers/accounts_server.py` | `get_portfolio`, `get_balance`, `get_holdings`, `get_short_positions`, `buy_shares`, `sell_shares`, `short_sell`, `cover_short` |
| Head trader | `servers/market_server.py` | `lookup_price`, `lookup_all_prices`, `get_stock_overview`, `check_market_status` |

The scores behind the tools are plain Python rules, not LLM output. The agents read the scores
and write the reports.

- **Fundamental** (`analysis/fundamental.py`): P/E, P/B, revenue and earnings growth, profit
  margin, ROE, debt/equity, current ratio, 50- vs 200-day average and analyst consensus, each
  scored from −1 to +2.
- **Technical** (`analysis/technical.py`): six months of daily prices; price vs SMA20/SMA50,
  SMA20/SMA50 cross, RSI(14), MACD and its momentum, and Bollinger Bands. Volume, ATR and 20-day
  support/resistance are reported but not scored.
- **Sentiment** (`analysis/sentiment.py`): up to 10 recent headlines per stock, scored by counting
  positive and negative keywords.

For fundamentals and technicals, the component scores are added up and divided by the best
possible total (2 per component), then mapped to STRONG_BUY (> 0.4), BUY (> 0.15),
HOLD (> −0.15), SELL (> −0.4) or STRONG_SELL.

### The simulated broker

`core/accounts.py` holds one account, `main`:

- Trades fill instantly at the current price with a 0.1% spread.
- Shorting holds 150% of the position's value as margin.
- The minimum trade is $100.
- **Risk limits, enforced in code.** A buy or short is rejected if, measured against portfolio
  value before the trade:
  - one stock would be more than **20%** of the portfolio (long value and short size count
    together), or
  - cash would fall below **20%** of the portfolio.

  The rejection tells the agent the largest share count it can trade. Sells and covers are never
  blocked, so the agent can always reduce risk.

## Project structure

```
agentic_trader/
├── trading_floor.py        Entry point: run one session or run on a timer
├── reset.py                Delete all trading data and start again at $100,000
├── config.py               Settings: balance, spread, risk limits, stock universe
├── requirements.txt
├── .env.example            Template for .env
├── core/
│   ├── accounts.py         Simulated brokerage account and risk limits
│   ├── database.py         SQLite storage (trader.db)
│   └── market_data.py      Yahoo Finance access via yfinance
├── analysis/               Rule-based fundamental, technical and sentiment scoring
├── servers/                MCP tool servers used by the agents
├── trading_agents/
│   ├── orchestrator.py     Runs the four agents for one session
│   └── templates.py        System prompts for each agent
└── dashboard/
    └── app.py              Gradio web dashboard
```

## Setup

Requires Python 3.10 or newer (developed on 3.12) and an OpenAI API key.

```bash
cd agentic_trader
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Then edit `.env` and set your key:

```ini
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4o-mini        # any OpenAI chat model that supports tool calls
RUN_EVERY_N_MINUTES=60          # interval for --mode loop
RUN_WHEN_MARKET_CLOSED=true     # false = skip sessions outside US market hours
```

Keep `.env` out of version control: it contains your API key.

## Running

Run these from the project folder with the virtual environment active.

**One trading session.** This takes a few minutes and prints the four reports:

```bash
python trading_floor.py
```

**Sessions on a timer** until you press Ctrl+C. The wait between sessions is
`RUN_EVERY_N_MINUTES` from `.env`, or the number of minutes you pass to `--interval`:

```bash
python trading_floor.py --mode loop
python trading_floor.py --mode loop --interval 30
```

**Dashboard** at <http://localhost:7860>. It shows portfolio value over time, open positions,
recent trades and the agent activity log, and has a button that starts a session:

```bash
python dashboard/app.py
```

The dashboard listens on `0.0.0.0`, so other devices on your network can open it too.

**Start over** with an empty account at $100,000. This deletes all trades, logs and snapshots, and
asks you to type `yes` first:

```bash
python reset.py
```

Each session makes OpenAI API calls for four agents, so each run costs a small amount.

## Configuration

Edit `config.py` to change:

| Setting | Default | Meaning |
|---|---|---|
| `INITIAL_BALANCE` | `100_000.00` | Starting cash after a reset |
| `SPREAD_PCT` | `0.001` | Spread applied to every fill |
| `SHORT_MARGIN_REQ` | `1.5` | Margin held for shorts, as a multiple of position value |
| `MAX_POSITION_PCT` | `0.20` | Largest share of the portfolio in one stock |
| `MIN_CASH_PCT` | `0.20` | Smallest share of the portfolio kept in cash |
| `MIN_TRADE_VALUE` | `100.0` | Smallest trade in dollars |
| `STOCK_UNIVERSE` | AAPL, MSFT, NVDA, AMZN, GOOGL, JPM, JNJ, XOM | Stocks the agents analyse |
| `MAX_AGENT_TURNS` | `30` | Most model calls per agent per session |

The prompts in `trading_agents/templates.py` describe the risk limits in words. If you change the
limits in `config.py`, update the head trader's prompt to match.

## Data

Everything is stored in `trader.db` (SQLite) in the project folder:

| Table | Contents |
|---|---|
| `accounts` | Cash, holdings, short positions and transaction history |
| `trades` | Every executed trade with the agent's reasoning |
| `portfolio_snapshots` | Portfolio value after each session (used for the dashboard chart) |
| `logs` | Agent and session activity, including errors |
| `market_cache` | Last price fetched per stock per day, used if Yahoo is unavailable |

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `unhandled errors in a TaskGroup (1 sub-exception)` when a session starts | An MCP tool server crashed on startup, usually because `mcp` 2.x is installed (it removed `FastMCP`). Run `pip install "mcp[cli]>=1.30,<2"`. To see the real error, start a server directly: `python servers/sentiment_server.py`. |
| `Timed out while waiting for response` from a tool | A Yahoo request was slow. Tool calls are allowed 60 seconds (`client_session_timeout_seconds` in `trading_agents/orchestrator.py`). |
| `AuthenticationError` / `401` | The OpenAI key in `.env` is missing, wrong or revoked. |
| `Connection error` | The machine can't reach the OpenAI API. Check your network or proxy. |
| Model not found | The model in `OPENAI_MODEL` is retired or not available to your key. Set a current model. |
| All buys are rejected with "Trade blocked by risk limits" | Expected when cash is under 20% or a stock is already at 20%. The agent has to sell first. |
| Sentiment shows 0 articles for every stock | Yahoo's news endpoints failed. `core/market_data.get_news` uses Yahoo search first and falls back to `Ticker.news`. |

## Known limitations

- **Short margin is left out of portfolio value.** Opening a short lowers the reported portfolio
  value by 1.5× the short's size until it is covered. This also makes the risk limits stricter
  than intended while shorts are open.
- **The market-hours check uses your computer's clock**, not New York time, and ignores US
  holidays. Outside US Eastern time, the dashboard's market status and
  `RUN_WHEN_MARKET_CLOSED=false` behave incorrectly.
- **Sentiment is crude.** It counts keywords anywhere in a headline, so "Is Nvidia Stock A Buy
  Now?" counts as positive. Yahoo search also returns some general market articles.
- **Running the three analysts at once can hit Yahoo rate limits** when there are many requests in
  a short time.
- **Fills are idealised**: instant, no slippage, no partial fills, no fees beyond the spread.
- **The default model is being retired.** OpenAI shuts down `gpt-4o-mini`
  (`gpt-4o-mini-2024-07-18`) on 2027-01-14; see its
  [deprecations page](https://developers.openai.com/api/docs/deprecations). After that, set
  `OPENAI_MODEL` to a current model.

## Changelog

### December 2026
- **News headlines work again.** Yahoo's per-stock news endpoint started returning 404, and newer
  yfinance versions nest the headline inside each item, so every stock was scored NEUTRAL with no
  real headlines. `get_news` now uses Yahoo search first and reads both item formats.
- **Risk limits are enforced in code.** The 20% per-stock and 20% cash rules were only in the head
  trader's prompt, and earlier runs ended with about 85% of the portfolio in one stock. Buys and
  shorts that break them are now rejected. Zero or negative share counts are rejected too.
- **Tool calls get 60 seconds** instead of the Agents SDK's default 5. Full 8-stock scans take
  about 5 seconds on a cold start and were timing out.
- **`mcp` is pinned below 2.** `mcp` 2.x removed `FastMCP`, so every tool server crashed on
  startup.
- **`--interval` works.** It used to be ignored in loop mode.

### April 2026
- First version: four agents, five MCP tool servers, simulated broker, dashboard.

## Using this for research

- **Results from different versions aren't comparable.** Sessions before December 2026 ran without
  enforced risk limits and with empty sentiment. Note in your write-up which version produced
  which results.
- **Record what produced each run:** the commit, `OPENAI_MODEL`, and exact package versions
  (`pip freeze > requirements-lock.txt`). LLM output also varies between runs of the same version.
- **Market data comes from Yahoo Finance** through yfinance and is subject to Yahoo's terms. Share
  your analysis and results, not raw data dumps. `trader.db` is kept out of the repository for
  this reason.
- **This is live paper trading, not a backtest.** Each session uses today's prices, fundamentals
  and news, so a session can't be re-run for a past date.

## Working together

- Each person uses their own OpenAI key in their own `.env`. Never commit `.env`.
- Each person's `trader.db` is their own account history. It isn't shared through git.
- Pull before you start (`git pull`), and make larger changes on a branch:

  ```bash
  git switch -c my-change
  # edit, test, commit
  git push -u origin my-change
  ```

  Then open a pull request on GitHub so the other person can review it.
- Prompt and rule changes affect results. Mention them in the commit message.

## Roadmap

Ideas under consideration, not yet built:

- **Quarterly earnings trend:** score the last four quarters of revenue and EPS growth and
  beat/miss history, instead of a single snapshot.
- **"Down but strong" signal:** flag stocks that have fallen sharply while their fundamentals stay
  strong or improve.
- **Event detection:** spot executive departures, guidance changes and acquisitions from SEC
  form 8-K filings (for example Item 5.02 for officer departures), with their public dates.
- **Fix the short-margin valuation** described under Known limitations.
- **Save blocked trade attempts** so they show up on the dashboard.

## License

No license has been chosen yet, so all rights are reserved by the authors. You may view the code
on GitHub, but please contact the authors before reusing it.
