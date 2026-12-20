MULTI-INDEX PAPER TRADER — REVISED STRATEGY BUILD

IMPORTANT
- This package contains source code only. It intentionally excludes config.json,
  API credentials, Telegram credentials, access tokens, databases, logs, venv,
  and __pycache__.
- It is PAPER ONLY. The reviewed source contains no broker order-placement calls.
- This build has passed compile and synthetic/local tests only. It has NOT been
  tested end-to-end in a live Zerodha market session.

STRATEGY IMPLEMENTED
1. Signal: completed 5-minute underlying spot candle with the existing
   Supertrend touch-and-bounce rules.
2. CE entry trigger: a live spot tick crosses from at/below the marked signal
   candle high to above that high.
3. PE entry trigger: a live spot tick crosses from at/above the marked signal
   candle low to below that low.
4. No later 5-minute candle-close breakout confirmation is required.
5. The selected option contract remains the ATM contract selected when the
   signal is identified. Entry is simulated at a fresh option best ask received
   at/after the spot trigger.
6. Exactly 2 lots are required. If config.json still specifies 1 lot, the engine
   safely cancels the setup rather than opening the wrong quantity.
7. Initial stop is spot-only and remains active for the whole trade:
   - CE: spot <= marked signal candle low.
   - PE: spot >= marked signal candle high.
   There is no option-premium emergency stop and no option-candle-low initial SL.
8. Premium range R = selected option's signal-interval 5-minute high - low.
   Targets are calculated from the actual simulated option entry premium:
   T1 = entry + 2R; T2 = entry + 4R; T3 = entry + 6R.
9. Target triggers use the executable option best bid; partial/final exits are
   recorded at the fresh best bid, not LTP or an invented price.
10. At T1, exit 1 lot and move the remaining lot's premium lock stop to entry.
    At T2, move the remaining lot's premium lock stop to T1. At T3, exit the
    remaining lot. The spot stop remains active alongside premium lock stops
    after T1. Before T1, no premium stop is active.
11. Existing Supertrend reversal and configured forced-time exit remain active.
    They close all remaining quantity at the next fresh option bid.
12. Partial exits and cumulative P&L are stored. Database migrations are
    additive; existing tables are not dropped or recreated.

INSTALL
1. Stop the paper trader.
2. Back up the entire project folder, especially data/trading.db.
3. Before installing, make sure there is no OPEN trade from the old strategy.
   The old position format has no spot stop level; this build blocks automatic
   management of such a legacy open position and requires manual review.
4. Extract this ZIP into a temporary folder.
5. Replace the project-root main.py.
6. Replace these files in papertrader/: engine.py, store.py, indicators.py,
   notify.py.
7. Keep your existing auth.py, config.json, data/access_token.json,
   data/trading.db, logs, and .bat launchers. Do not delete the database.
8. Open your existing config.json and change:
       "lots_per_trade": 2
   Keep these safety values exactly:
       "trading_mode": "PAPER"
       "allow_live_orders": false
   The old trail_activation_points and trail_distance_points settings are no
   longer used by this strategy and may be left in the file harmlessly.
9. From the project root run:
       python -m py_compile main.py papertrader\engine.py papertrader\store.py papertrader\indicators.py papertrader\notify.py
10. Run your existing run_paper_trading.bat only after the checks above pass.

SAFETY / LIMITATIONS
- Do not upload or share config.json, access_token.json, API secrets, or Telegram
  bot tokens.
- If a spot stop, Supertrend reversal, or forced exit is triggered, the engine
  waits for a fresh option bid whose timestamp is at/after the exit request.
  If no fresh bid arrives, the position remains OPEN/pending; no fill is invented.
- A spot-based stop does not cap the rupee loss in the option. Premium may fall
  substantially before the spot invalidation level is reached.
- The first partial 5-minute candle after WebSocket connection is discarded.
- On reconnect, a restored pending entry is not allowed until a fresh spot tick
  has been received.
- If the option signal-interval candle high/low is unavailable from Zerodha
  historical data, the setup is skipped; no range is fabricated.
- If a quote gaps over multiple target levels, milestones are processed in order
  and fills are simulated at that quote's current best bid.
- Watch every Telegram alert and console/log output during paper testing. Stop
  the application if behaviour differs from this specification.
