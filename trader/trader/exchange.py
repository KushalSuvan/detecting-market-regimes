"""The only place ccxt exchange objects are created."""

import ccxt

from trader.config import AppConfig


def make_exchange(name: str, cfg: AppConfig) -> ccxt.Exchange:
    """Create a ccxt exchange with keys from the env file.

    Testnet mode is set here from cfg.sandbox, for every exchange.
    Expects {NAME}_API_KEY and {NAME}_SECRET in the env file.

    Raises:
        RuntimeError: If a key is missing from the env file.
        ccxt.NotSupported: In test mode, if the exchange has no testnet.
    """
    prefix = name.upper()
    try:
        keys = {"apiKey": cfg.env[f"{prefix}_API_KEY"], "secret": cfg.env[f"{prefix}_SECRET"]}
    except KeyError as e:
        raise RuntimeError(f"missing {e.args[0]} in env file") from None

    ex = getattr(ccxt, name)(keys)
    ex.set_sandbox_mode(cfg.sandbox)
    ex.load_markets()
    return ex
