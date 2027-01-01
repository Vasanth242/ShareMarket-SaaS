# Index ST V3.4 • Paper trading only

Follow Installation.md for Linux. Use a separate st-v34 installation and state directory. Review the approved IST dates before starting. Use the existing authorized token source. Run deploy/verify.sh on Linux before enabling services.

Run one edition and one relay only. Stop older ST paper workers first. This package has no order placement, login or logout flow. It needs an authorized daily session, market data permissions and capacity for a streaming connection and historical calls. Supervise the first full session. Check the clock, feed and quotes. A delayed or missing feed can miss an entry or exit.

## Primary book

All times use Asia/Kolkata. NIFTY, BANKNIFTY and SENSEX each allow one pending setup or open position. The primary strategy is M11. Use five-minute Supertrend (10,3) on completed spot candles. Require a close on the trend side. The tolerance is the smaller of 0.01% of Supertrend and 10% of Wilder ATR14. A physical touch and rejection takes priority and is eligible immediately after the candle closes.

For a qualifying cushion or exact touch, begin checking both breakouts after the five-minute mark closes and the corresponding option candle is available. There is no additional waiting candle. While flat, a closer completed same-direction cushion replaces the pending mark and refreshes the contract and both breakout levels. Keep the earlier mark on ties. The first exact rejection takes priority. Never re-mark an entered position. A five-minute close beyond the opposite extreme with a trend reversal cancels the setup. Missing candle history cancels pending signals. No entries from 15:00 IST.

Only a cushion position stopped by premium before 1R with spot still intact, recent spot data and no observed trend flip can qualify for one special exact-touch re-entry. Its stop candle may qualify on completion. Require a new dual breakout and three lots again. A new independent setup or reversal ends the previous retry opportunity. No averaging, no financial risk cap. Costs are tracked per trade and combined for the linked pair.

For calls, spot must exceed the marked high. For puts, spot must fall below the marked low. The option must simultaneously trade above its own marked high. Spot, option exchange time and option last trade must be fresh within three seconds. A missing last trade time blocks confirmation. Setup risk uses one tick above the high. Entry uses the first qualifying displayed ask with quantity for three lots. Estimates exclude charges and are not loss limits.

Exit on the first spot stop at the opposite extreme or premium bid stop at 99% of marked option low rounded down to tick. One R is entry less initial premium stop. Sell one lot at 1R and move remaining stops to entry. Sell one at 2R and trail the last one R behind each completed R. A gap across targets combines sales at the observed bid. Require displayed size for the simulated sale. A stop request stays pending until sufficient bid returns. No partial depth fills. Square off at 15:25. Missing exits remain unresolved and may block the next session.

## Results and research

The relay receives primary setups, trades, cancellations, health notices, daily results, Friday and last weekday summaries. A missed end of period is checked on next start. Weekly and monthly figures cover recorded sessions only. Summaries count profitable closed trades after estimated fees and a separate ₹1 per unit round-trip slippage allowance. The inherited fee assumptions include ₹20 per executed order plus estimated turnover charges and taxes. Verify these against contract notes. Actual fills and fees can differ.

Read reports/YYYY-MM-DD/overview.html and paper_trades.csv first. Premium fields in paper events and trade CSVs use paise. Spot, gross, fees, slip and net use rupees. comparisons.csv includes overlapping alternate entry and stop simulations. strike_comparison.csv records alternative strike choices, not hypothetical fills. Older portfolio outputs, including policies, trades and week_to_date CSVs, are background benchmarks with their original rules. Do not add them to primary results.

The local journal stores fresh ticks, quotes, signal indicators and subsequent candles. indicators.csv includes body, wicks, RSI, ATR, TWAP, pivots, CPR and six touch tolerances. After close, candles.csv stores native one-minute and five-minute bars requested for spot and primary locked strikes plus up to two listed strikes either side for calls and puts. Check coverage32.csv and health.csv for gaps, especially on expiry. Missing data is retried once and never invented. This requires the process to run through the post-close download. No archive notifications go to Telegram.

Offline tests use python -B -m unittest discover from the package directory. Never share a used working folder containing journals or reports.

## Upgrade and comparison reports

Start in a new directory between sessions. Keep the previous package and its journal for rollback. Never copy a previous database into this release. Monthly and weekly summaries start with this installation's own history. Only primary trades and operational messages reach the relay. The other books are independent simulations, never additional orders.

The new strategy_summary.csv groups closed positions by strategy and index. M1 uses exact touches, M2 uses 0.005%, M3 uses 0.01%, M9 waits one candle, M10A rolls observation but keeps the first cushion. M10D retains the prior closest-cushion rolling wait silently. M11 is the primary book. Read paper_events.csv for observation extensions, replacements and entries. post_exit.csv shows subsequent observed bids up to the next original spot stop breach or 15:25. This is diagnostic only. Quote gaps can hide stop breaches. The journal stores last trade timestamps separately in trade_times keyed by tick sequence.

## Feed alerts

Brief spot delays remain in health logs. The queue marks routine status messages with sent=2 (muted). For each index warn after 180 seconds without accepted ticks, once per incident, with a 30-minute cooldown for ordinary warnings. An open primary position overrides that cooldown on the first journal save after spot goes stale beyond three seconds. Announce recovery after 30 seconds with tick age at most five seconds. The trading freshness rule remains three seconds. Connection failures, authentication errors and delayed candle history have separate alerts. The monitor needs the paper process and relay running.
