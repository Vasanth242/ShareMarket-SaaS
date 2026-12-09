"""Trusted market-data provider registry."""
from __future__ import annotations

from threading import RLock

from .contracts import MarketDataProvider
from .errors import MarketDataProviderNotFoundError
from .providers.fixture import FixtureMarketDataProvider


class MarketDataRegistry:
    def __init__(self) -> None:
        self._providers: dict[str, MarketDataProvider] = {}
        self._lock = RLock()

    def register(self, provider: MarketDataProvider) -> MarketDataProvider:
        with self._lock:
            if provider.provider_id in self._providers:
                raise ValueError(f"Provider '{provider.provider_id}' already registered.")
            self._providers[provider.provider_id] = provider
            return provider

    def get(self, provider_id: str) -> MarketDataProvider:
        provider = self._providers.get(provider_id)
        if provider is None:
            raise MarketDataProviderNotFoundError(f"Provider '{provider_id}' not found.")
        return provider

    def all(self) -> list[MarketDataProvider]:
        return sorted(self._providers.values(), key=lambda p: p.provider_id)


_default = MarketDataRegistry()
_default.register(FixtureMarketDataProvider())


def get_marketdata_registry() -> MarketDataRegistry:
    return _default


def get_default_provider() -> MarketDataProvider:
    return _default.get("fixture")


def reset_marketdata_registry() -> MarketDataRegistry:
    global _default
    _default = MarketDataRegistry()
    _default.register(FixtureMarketDataProvider())
    return _default
