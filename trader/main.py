"""Run one trading cycle.

    uv run python main.py                     # testnet: .env.test + config.test.toml
    uv run python main.py --mode production   # real money: .env + config.toml
"""

import argparse
import sys

from trader.config import load_config
from trader.cycle import run_cycle
from trader.exchange import make_exchange
from trader.guards import GuardError, HaltError

CONFIG_FILES = {"test": "config.test.toml", "production": "config.toml"}


def main() -> int:
    parser = argparse.ArgumentParser(description="Run one trading cycle.")
    parser.add_argument("--mode", choices=["test", "production"], default="test",
                        help="test (default): testnets and .env.test; production: real money and .env")
    parser.add_argument("--config", default=None,
                        help="settings file (default: config.test.toml in test mode, config.toml in production)")
    args = parser.parse_args()

    config_path = args.config or CONFIG_FILES[args.mode]
    cfg = load_config(args.mode, config_path)
    venue = cfg.settings["market"]["venue"]
    ex = make_exchange(venue, cfg)

    api = ex.urls["api"]
    print(f"mode={cfg.mode} sandbox={cfg.sandbox} api={api.get('public', api) if isinstance(api, dict) else api}")
    if not cfg.sandbox:
        print("PRODUCTION MODE: real money")

    try:
        run_cycle(cfg.settings, ex)
    except HaltError as e:
        print(f"HALTED: {e}", file=sys.stderr)
        return 2
    except GuardError as e:
        print(f"BLOCKED: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
