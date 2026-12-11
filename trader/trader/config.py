"""Startup configuration: run mode, keys and settings, built once in main.py."""

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values

ENV_FILES = {"test": ".env.test", "production": ".env"}


@dataclass(frozen=True)
class AppConfig:
    """Everything the bot needs to know at startup.

    Attributes:
        mode: "test" (testnets) or "production" (real money).
        env: Keys read from the env file for this mode. Hidden from prints.
        settings: Contents of config.toml.
    """

    mode: str
    env: dict = field(repr=False)
    settings: dict

    @property
    def sandbox(self) -> bool:
        """True unless mode is exactly "production"."""
        return self.mode != "production"


def load_config(mode: str, config_path: str | Path = "config.toml") -> AppConfig:
    """Read the env file for `mode` and the TOML settings file.

    Raises:
        SystemExit: If the env file for this mode is missing or empty.
    """
    env_file = ENV_FILES[mode]
    env = dotenv_values(env_file)   # only this file; the shell environment is ignored
    if not env:
        raise SystemExit(f"{env_file} is missing or empty")
    with open(config_path, "rb") as f:
        settings = tomllib.load(f)
    return AppConfig(mode=mode, env=env, settings=settings)


def load_config_from_environ(mode: str, config_path: str | Path) -> AppConfig:
    """Like load_config, but keys come from environment variables.

    Used on Azure, where keys are App Settings rather than an env file.
    Only variables ending in _API_KEY or _SECRET are picked up.
    """
    env = {k: v for k, v in os.environ.items() if k.endswith(("_API_KEY", "_SECRET"))}
    if not env:
        raise RuntimeError("no *_API_KEY / *_SECRET environment variables set")
    with open(config_path, "rb") as f:
        settings = tomllib.load(f)
    return AppConfig(mode=mode, env=env, settings=settings)
