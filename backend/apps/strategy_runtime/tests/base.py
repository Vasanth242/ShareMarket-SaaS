from __future__ import annotations

from datetime import date

from apps.core.tests.phase12_base import Phase12TestCase
from apps.instances import services as instance_services
from apps.marketdata.contracts import Timeframe
from apps.strategy_index.provider import PE_ID, IndexFixtureMarketDataProvider
from apps.strategy_st.engine import _new_state as st_new_state
from apps.strategy_st.tests.factories import make_candle
from apps.strategy_runtime.paper_session import PaperTask
from apps.strategy_index.tests.factories import at as index_at, ce as index_ce

ST_DAY = date(2026, 1, 5)
ST_AT = index_at(9, 45, 10, day=ST_DAY)


def st_candles():
    candles = [
        make_candle(
            index_at(9, h, 0, day=ST_DAY),
            open_="100.5", high="100.7", low="100.2", close="100.6",
        )
        for h in range(15, 35, 5)
    ]
    candles.append(
        make_candle(
            index_at(9, 35, 0, day=ST_DAY),
            open_="100.4", high="100.6", low="99.9", close="100.5",
        )
    )
    candles.append(
        make_candle(
            index_at(9, 40, 0, day=ST_DAY),
            open_="100.4", high="101.2", low="100.3", close="101.1", volume="2000",
        )
    )
    return candles


class CoexistenceBase(Phase12TestCase):
    def ready_st(self, *, config=None):
        merged = {"enable_fast_recovery": False}
        merged.update(config or {})
        if "marketdata_provider" not in merged:
            _provider, provider_config = self.register_st_provider(st_candles())
            merged["marketdata_provider"] = provider_config["marketdata_provider"]
        instance = self.make_st_instance(merged)
        instance_services.start_instance(instance)
        state = st_new_state(ST_DAY)
        state["daily_st"] = {
            "NSE:DEMO-EQ": {
                "st_val": "100",
                "st_dir": -1,
                "source_date": "2026-01-02",
            }
        }
        instance_services.set_state(instance, "st", "engine", state, expected_version=0)
        return instance

    def ready_index(self, *, provider=None, config=None):
        if provider is not None:
            self.register_index_provider(provider)
            merged = {"marketdata_provider": provider.provider_id}
            merged.update(config or {})
        else:
            merged = dict(config or {})
        instance = self.make_index_instance(merged)
        instance_services.start_instance(instance)
        return instance

    def st_task(self, instance):
        return PaperTask(kind="st", instance=instance, at=ST_AT)

    def index_task(self, instance, *, events=None, clock=None):
        return PaperTask(
            kind="index",
            instance=instance,
            events=events
            or [index_ce(index_at(9, 45, 5), "171", ask="175", sequence=1)],
            clock=clock or index_at(9, 45, 10),
        )

    def missing_pe_provider(self):
        provider = IndexFixtureMarketDataProvider(
            provider_id=f"index-missing-{self._testMethodName}"
        )
        provider.set_daily_candles(
            [c for c in provider._daily if c.instrument_id != PE_ID]
        )
        return provider
