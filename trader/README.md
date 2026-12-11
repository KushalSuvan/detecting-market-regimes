# trader

Runs one trading cycle per call: data → strategy → orders → guards → exchange.

## Run

```
uv run python main.py                     # testnet: .env.test + config.test.toml
uv run python main.py --mode production   # real money: .env + config.toml
uv run pytest                             # tests, against a fake exchange
```

Env files hold keys as `BINANCE_API_KEY=...` and `BINANCE_SECRET=...`.
Hourly with cron (a minute past the hour, so the last bar is final):

```
1 * * * * cd /path/to/trader && uv run python main.py >> state/test/cron.log 2>&1
```

Exit codes: 0 ok, 1 blocked by a guard (nothing sent), 2 halted.

## Layout

| File | Job |
|---|---|
| `main.py` | picks mode, loads config and keys, builds the exchange, runs one cycle |
| `strategies/` | strategies: `(data, **params) -> SpotPortfolioTarget`; registered by name in `__init__.py` |
| `trader/models.py` | `SpotPortfolioTarget` (validated weights), `OrderIntent` |
| `trader/data.py` | `LiveData.bars()`: closed bars only; strategies never see the exchange |
| `trader/orders.py` | `to_order_intents`: latest weights + balances + prices → orders (pure) |
| `trader/gateway.py` | the only code that sends orders; runs the guards first |
| `trader/guards.py` | pre-trade checks and the drawdown halt (pure) |
| `trader/cycle.py` | one cycle, start to finish |
| `trader/state.py` | `state.json` (last bar acted on, high-water mark, halted) and `trades.csv` |
| `trader/exchange.py` | creates ccxt exchanges; sets testnet mode from the run mode |
| `trader/config.py` | reads the env file and the TOML settings |

## When it halts

The cycle sets `"halted": true` in the state file and every later run exits
immediately. Find out why, then set it back to `false` by hand.

## Adding a strategy

Write a function in `strategies/` returning `SpotPortfolioTarget(weights_df)`,
add it to `STRATEGIES`, and set `[strategy] name` and `params` in the config.

## Azure Functions

`function_app.py` runs one cycle at minute 1 of every hour (timer trigger).
On Azure, keys and settings are App Settings (`TRADER_MODE`, `BINANCE_API_KEY`,
`BINANCE_SECRET`, `TRADER_STORAGE_CONNECTION`, `TRADER_CONTAINER`) and state
lives in Blob Storage instead of `state/`. See `trader/azure_entry.py`.

Before publishing, refresh `requirements.txt` from the lock file:

```
uv export --no-dev --no-hashes --format requirements-txt -o requirements.txt
func azure functionapp publish <app-name>
```

Run the bot in one place only: Azure and a local cron would each keep their
own state and both trade the same account.
