"""AURELIUS CAPITAL — configuration.

Settings are read from environment variables only. No API key is ever
logged or exposed. ``pydantic-settings`` is intentionally NOT a required
dependency: fields are read via ``os.environ`` so this module imports with
only the standard library.
"""

from __future__ import annotations

import os
from decimal import Decimal


class Settings:
    """Application settings loaded from the environment."""

    def __init__(self) -> None:
        self.mode: str = os.getenv("AURELIUS_MODE", "DEMO")
        self.database_url: str = os.getenv(
            "DATABASE_URL", "sqlite:///./data/aurelius.db"
        )
        self.fred_api_key: str | None = os.getenv("FRED_API_KEY") or None
        self.virtual_capital_usd: Decimal = Decimal(
            os.getenv("VIRTUAL_CAPITAL_USD", "10000000")
        )
        self.risk_per_trade_pct: Decimal = Decimal("0.0025")
        self.daily_loss_limit_pct: Decimal = Decimal("0.0075")

    def public_summary(self) -> dict:
        """Safe-to-log summary: never includes any key material."""
        return {
            "mode": self.mode,
            "database_url": self.database_url,
            "fred_api_key_configured": self.fred_api_key is not None,
            "virtual_capital_usd": str(self.virtual_capital_usd),
            "risk_per_trade_pct": str(self.risk_per_trade_pct),
            "daily_loss_limit_pct": str(self.daily_loss_limit_pct),
        }


_settings: Settings | None = None


def get_settings() -> Settings:
    """Return the process-wide singleton Settings instance."""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
