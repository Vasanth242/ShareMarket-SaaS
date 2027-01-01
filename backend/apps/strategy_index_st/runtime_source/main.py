"""WebSocket-driven multi-index PAPER trader. No order-placement calls."""
import json
import logging
import os
import queue
from pathlib import Path
from datetime import timedelta
from zoneinfo import ZoneInfo

import pandas as pd
from kiteconnect import KiteConnect, KiteTicker

from .papertrader.engine import IndexEngine, now_ist, candle_key, iso
from .papertrader.store import Store
from .papertrader.notify import Telegram
from .safety import validate_paper_safety

IST = ZoneInfo("Asia/Kolkata")


def load_config():
    path = Path(os.environ.get("INDEX_ST_CONFIG_FILE", "config.json"))
    if not path.exists():
        raise SystemExit(f"Index-ST config not found: {path}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"config.json is invalid JSON: {exc}") from exc


def to_ist(value):
    stamp = pd.Timestamp(value)
    if stamp.tzinfo is None:
        return stamp.tz_localize(IST).to_pydatetime()
    return stamp.tz_convert(IST).to_pydatetime()


def completed_history(kite, token, days=5, limit=300):
    end = now_ist()
    raw = kite.historical_data(int(token), end - timedelta(days=days), end, "5minute")
    if not raw:
        return pd.DataFrame(columns=["date", "open", "high", "low", "close", "volume"])
    frame = pd.DataFrame(raw)
    frame["date"] = frame["date"].map(to_ist)
    frame = frame[frame["date"].map(lambda x: x + timedelta(minutes=5) <= end)]
    return frame.sort_values("date").tail(limit).reset_index(drop=True)


def main():
    cfg = load_config()
    validate_paper_safety(cfg)
    print("PAPER SAFETY CHECK PASSED — live orders are disabled.")
    for section in ("zerodha", "telegram", "indices", "strategy", "runtime"):
        if section not in cfg:
            raise SystemExit(f"Missing config section: {section}")

    runtime = cfg["runtime"]
    Path(runtime["log_file"]).parent.mkdir(parents=True, exist_ok=True)
    Path(runtime["database_file"]).parent.mkdir(parents=True, exist_ok=True)
    Path(runtime["instrument_cache_file"]).parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=runtime["log_file"], level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")

    zcfg = cfg["zerodha"]
    token_path = Path(zcfg.get("access_token_file", "data/access_token.json"))
    if not token_path.exists():
        raise SystemExit("Access token missing. Run: python auth.py")
    try:
        access_token = json.loads(token_path.read_text(encoding="utf-8"))["access_token"]
    except (json.JSONDecodeError, KeyError) as exc:
        raise SystemExit("Access-token JSON is invalid or missing access_token.") from exc

    kite = KiteConnect(api_key=zcfg["api_key"])
    kite.set_access_token(access_token)
    print("Downloading current Zerodha instrument master...")
    instruments = pd.DataFrame(kite.instruments())
    if instruments.empty:
        raise SystemExit("Zerodha returned an empty instrument master.")
    instruments.to_csv(runtime["instrument_cache_file"], index=False)
    instruments["expiry"] = pd.to_datetime(instruments["expiry"], errors="coerce")

    telemetry_file = runtime.get("telemetry_file") or str(
        Path(runtime["database_file"]).with_name("index-st-telemetry.jsonl")
    )
    store = Store(runtime["database_file"], telemetry_path=telemetry_file)
    telegram = Telegram(cfg["telegram"])
    store.event(iso(now_ist()), "SYSTEM", None, "SERVICE_STARTED",
                "Index-ST PAPER runtime started; live orders disabled.")
    strategy = cfg["strategy"]
    engines, spot_tokens = {}, {}

    for name, index_cfg in cfg["indices"].items():
        is_enabled = bool(index_cfg.get("enabled", True))
        existing_open = store.load_open_trades(name)
        existing_pending = store.load_pending_signals(name)
        if not is_enabled and not existing_open and not existing_pending:
            print(f"{name}: disabled (no open position or pending setup to manage)")
            continue
        symbol = index_cfg["spot_symbol"].split(":", 1)[-1]
        matches = instruments[instruments["tradingsymbol"].eq(symbol)]
        index_rows = matches[matches["exchange"].eq("INDICES")]
        if index_rows.empty:
            index_rows = matches
        if index_rows.empty:
            store.close()
            raise SystemExit(f"Spot index {symbol} not found in instrument master.")
        token = int(index_rows.iloc[0]["instrument_token"])
        engine = IndexEngine(name, index_cfg, kite, instruments, store, telegram, strategy)
        engine.bind_spot_token(token)
        engine.history = completed_history(kite, token)
        if not engine.history.empty:
            engine.last_bar_key = candle_key(engine.history.iloc[-1]["date"])
        engine.restore_state()
        if not is_enabled and engine.setup and not engine.position:
            engine._cancel_setup(now_ist(), "Index disabled in configuration; pending setup cancelled on startup")
        engines[name] = engine
        spot_tokens[token] = name

    if not engines:
        store.close()
        raise SystemExit("No indices enabled in config.json.")

    events = queue.Queue()
    connected = False
    subscribed = set()
    current_candles = {}
    first_bucket_to_discard = {}
    last_spot_tick = {}
    last_spot_price = {}
    ticker = KiteTicker(zcfg["api_key"], access_token, reconnect=True,
                        reconnect_max_tries=50, reconnect_max_delay=60)

    # Keep callback work minimal; the main thread owns engine/database state.
    ticker.on_connect = lambda ws, response: events.put({"control": "connected"})
    ticker.on_close = lambda ws, code, reason: events.put(
        {"control": "disconnected", "code": code, "reason": reason})
    ticker.on_error = lambda ws, code, reason: events.put(
        {"control": "error", "code": code, "reason": reason})
    ticker.on_ticks = lambda ws, ticks: [events.put(tick) for tick in ticks]

    def subscribe(token, mode):
        token = int(token)
        if token not in subscribed:
            ticker.subscribe([token])
            subscribed.add(token)
        ticker.set_mode(mode, [token])

    def reconcile_options():
        desired = set()
        for engine in engines.values():
            if engine.position:
                desired.add(int(engine.position["token"]))
            elif engine.setup:
                desired.add(int(engine.setup["option"]["instrument_token"]))
        for token in desired - subscribed:
            subscribe(token, ticker.MODE_FULL)
        for token in list(subscribed):
            if token not in spot_tokens and token not in desired:
                ticker.unsubscribe([token])
                subscribed.discard(token)

    ticker.connect(threaded=True)
    print("\nWEBSOCKET PAPER TRADER STARTED — NO REAL ORDERS WILL BE PLACED.")
    print("Managed indices:", ", ".join(engines))
    print("Enabled for new setups:", ", ".join(n for n,e in engines.items() if e.enabled) or "none")
    print("All strategy timestamps are IST. Press Ctrl+C to stop.\n")

    try:
        while True:
            try:
                item = events.get(timeout=0.5)
            except queue.Empty:
                item = None

            if item and item.get("control") == "connected":
                connected = True
                subscribed.clear()
                current_candles.clear()
                first_bucket_to_discard.clear()
                last_spot_price.clear()
                for token in spot_tokens:
                    subscribe(token, ticker.MODE_QUOTE)
                for token, name in spot_tokens.items():
                    engine = engines[name]
                    try:
                        engine.history = completed_history(kite, token)
                        engine.last_bar_key = (candle_key(engine.history.iloc[-1]["date"])
                                               if not engine.history.empty else None)
                        # Do not permit a restored pending entry until a fresh spot
                        # tick has arrived after reconnect.
                        engine.feed_healthy = False
                        last_spot_tick.pop(token, None)
                        last_spot_price.pop(token, None)
                    except Exception:
                        engine.feed_healthy = False
                        logging.exception("Reconnect history refresh failed for %s", name)
                        store.event(iso(now_ist()), name, None, "MARKET_DATA_ERROR",
                                    f"History refresh failed after reconnect; entries paused.")
                        telegram.send(f"⚠️ {name}: history refresh failed; entries paused.")
                    engine.latest_option_quote = None
                reconcile_options()
                telegram.send("🟢 WebSocket connected. History refreshed; first partial live candle will be ignored.")
                continue

            if item and item.get("control") == "disconnected":
                connected = False
                current_candles.clear()
                first_bucket_to_discard.clear()
                subscribed.clear()
                for engine in engines.values():
                    engine.feed_healthy = False
                    engine.latest_option_quote = None
                store.event(iso(now_ist()), "SYSTEM", None, "MARKET_DATA_ERROR",
                            f"WebSocket disconnected ({item.get('code')}): {item.get('reason')}. Entries paused.")
                telegram.send(f"🔴 WebSocket disconnected ({item.get('code')}): {item.get('reason')}. Entries paused.")
                continue

            if item and item.get("control") == "error":
                logging.error("WebSocket error %s %s", item.get("code"), item.get("reason"))
                store.event(iso(now_ist()), "SYSTEM", None, "MARKET_DATA_ERROR",
                            f"WebSocket error ({item.get('code')}): {item.get('reason')}")
                telegram.send(f"⚠️ WebSocket error ({item.get('code')}): {item.get('reason')}")
                continue

            if item is not None and connected:
                tick = item
                try:
                    token = int(tick["instrument_token"])
                    tick_time = to_ist(tick.get("exchange_timestamp") or tick.get("last_trade_time") or now_ist())
                except (KeyError, TypeError, ValueError):
                    logging.exception("Ignoring malformed tick")
                    continue

                for engine in engines.values():
                    pos_token = int(engine.position["token"]) if engine.position else None
                    setup_token = int(engine.setup["option"]["instrument_token"]) if engine.setup else None
                    if token not in (pos_token, setup_token):
                        continue
                    depth = tick.get("depth") or {}
                    buys, sells = depth.get("buy") or [], depth.get("sell") or []
                    bid = float(buys[0]["price"]) if buys and buys[0].get("price") else None
                    ask = float(sells[0]["price"]) if sells and sells[0].get("price") else None
                    ltp = float(tick.get("last_price") or 0)
                    engine.latest_option_quote = {"token": token, "bid": bid, "ask": ask,
                                                  "ltp": ltp, "time": tick_time}
                    if engine.setup and engine.setup.get("trigger_time"):
                        engine._try_enter_triggered()
                    if engine.position and bid is not None and bid > 0:
                        engine.manage_option_quote(bid, quote_time=tick_time, ltp=ltp)

                if token in spot_tokens:
                    tick_age = (now_ist() - tick_time).total_seconds()
                    if tick_age < -2 or tick_age > int(strategy.get("max_quote_age_seconds", 15)):
                        continue
                    engine = engines[spot_tokens[token]]
                    last_spot_tick[token] = tick_time
                    price = float(tick.get("last_price") or 0)
                    if price <= 0:
                        continue
                    previous_price = last_spot_price.get(token)
                    last_spot_price[token] = price
                    bucket = tick_time.replace(minute=(tick_time.minute // 5) * 5,
                                               second=0, microsecond=0)
                    # Build candles as before, but never discard the live tick for
                    # spot breakout/stop processing. The first partial candle is
                    # still excluded from indicator history after connect.
                    if token not in first_bucket_to_discard:
                        first_bucket_to_discard[token] = bucket
                    elif bucket > first_bucket_to_discard[token]:
                        if token not in current_candles:
                            current_candles[token] = {"date": bucket, "open": price,
                                "high": price, "low": price, "close": price, "volume": 0}
                        else:
                            active = current_candles[token]
                            if bucket > active["date"]:
                                engine.history = pd.concat([engine.history, pd.DataFrame([active])],
                                                           ignore_index=True).tail(300).reset_index(drop=True)
                                engine.feed_healthy = True
                                engine.process_bar(engine.history.copy())
                                current_candles[token] = {"date": bucket, "open": price,
                                    "high": price, "low": price, "close": price, "volume": 0}
                            elif bucket == active["date"]:
                                active["high"] = max(active["high"], price)
                                active["low"] = min(active["low"], price)
                                active["close"] = price
                    engine.feed_healthy = True
                    engine.process_spot_tick(price, tick_time, previous_price)

            now = now_ist()
            for token, name in spot_tokens.items():
                engine = engines[name]
                last = last_spot_tick.get(token)
                fresh = last is not None and (now - last).total_seconds() <= int(
                    strategy.get("max_quote_age_seconds", 15))
                engine.feed_healthy = bool(connected and fresh)
                engine.forced_exit_check()
            if connected:
                reconcile_options()

    except KeyboardInterrupt:
        print("\nStopping. Open paper positions remain OPEN in SQLite.")
    finally:
        store.event(iso(now_ist()), "SYSTEM", None, "SERVICE_STOPPED",
                    "Index-ST PAPER runtime stopped; open paper positions remain in SQLite.")
        try:
            ticker.close()
        except Exception:
            pass
        store.close()


if __name__ == "__main__":
    main()
