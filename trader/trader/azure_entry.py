"""Running one cycle inside Azure Functions.

Settings come from the Function App's App Settings:
    TRADER_MODE                 "test" (default) or "production"
    BINANCE_API_KEY, BINANCE_SECRET
    TRADER_STORAGE_CONNECTION   connection string of the storage account for state
    TRADER_CONTAINER            blob container name (default "trader-state")
"""

import logging
import os
from pathlib import Path

from trader.config import load_config_from_environ
from trader.cycle import run_cycle
from trader.exchange import make_exchange
from trader.guards import GuardError, HaltError
from trader.storage import BlobStore

ROOT = Path(__file__).resolve().parent.parent
CONFIG_FILES = {"test": "config.test.toml", "production": "config.toml"}


def run_once() -> None:
    mode = os.environ.get("TRADER_MODE", "test")
    if mode not in CONFIG_FILES:
        raise RuntimeError(f"TRADER_MODE must be test or production, got {mode!r}")

    cfg = load_config_from_environ(mode, ROOT / CONFIG_FILES[mode])
    ex = make_exchange(cfg.settings["market"]["venue"], cfg)
    store = BlobStore(os.environ["TRADER_STORAGE_CONNECTION"],
                      os.environ.get("TRADER_CONTAINER", "trader-state"))
    logging.info("mode=%s sandbox=%s", cfg.mode, cfg.sandbox)

    try:
        run_cycle(cfg.settings, ex, store=store)
    except HaltError as e:
        logging.error("HALTED: %s", e)
        raise                      # shows as a failed run in monitoring
    except GuardError as e:
        logging.warning("BLOCKED: %s", e)   # nothing sent; next hour tries again
