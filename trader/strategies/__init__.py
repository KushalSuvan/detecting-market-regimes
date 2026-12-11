"""Strategies by name. config.toml's [strategy].name picks one.

A strategy is a function: (data, **params) -> SpotPortfolioTarget.
"""

from strategies.mac import mac

STRATEGIES = {
    "mac": mac,
}
