# Broker Contract Compatibility (Phase 6)

Verified against `backend/apps/brokers/contracts.py`, `adapters/`, and the capability guard.

## Phase 6 reality
- `BrokerClient`: `metadata`, `validate_credentials_structure`, `test_connection`, `health`,
  `disconnect`, `cleanup`; capability-guarded stubs `get_account_info`, `get_quote`, `place_order`,
  `modify_order`, `cancel_order`, `get_positions`, `get_holdings` (raise unsupported; no network).
- Enabled capabilities restricted to `connect` + `validate_credentials`; market data/orders disabled.
- Simple/Simulated adapters only; Zerodha skeleton (format validation, no network).
- No instrument master, historical data, websocket, order margins, order history, funds.

## STdailytouchzerodha requirements vs Phase 6
| Required operation | Category |
|---|---|
| Instrument master (NSE/NFO), token/tick/lot | **Requires new capability/adaptation** (not in contract) |
| Historical candles: daily, 5-minute, 1-minute | **Requires new market-data interface** |
| Order margins (`order_margins`) for MIS sizing | **Requires new capability** |
| Place MARKET / SL-LIMIT / modify / cancel | Defined but **intentionally unsupported** |
| Order status/history, positions (reconciliation) | Defined (positions) / **history missing** |
| Broker SL verification / SL-M→SL-LIMIT migration | **Requires order-status + modify specifics** |
| Duplicate/position queries | Partially (positions) |

## Index-avg requirements vs Phase 6
| Required operation | Category |
|---|---|
| NFO/NSE instrument master; option contracts | **New capability** |
| Daily historical candles | **New market-data interface** |
| Live quote + market depth ask / LTP | **New market-data/quote interface** |
| Streaming ticks (KiteTicker) | **New streaming interface** |
| Place LIMIT buy, SL-LIMIT sell, MARKET exit | Defined but **unsupported** |
| Modify/cancel stop order | Defined but **unsupported** |
| Order history/fills | **New capability** |
| Positions reconciliation | Defined (unsupported); needed for recovery |

## Categorisation
1. **Already supported:** connection/credential-structure validation, health, capabilities metadata,
   standardized error taxonomy, encrypted credential storage, connection management.
2. **Defined but intentionally unsupported:** account info, quotes, market data, orders
   (place/modify/cancel), positions, holdings — safe stubs today.
3. **Requires architectural changes (new interfaces):** historical candles, instrument master,
   market-data streaming, order history/fills, order-margin estimation, funds, websocket lifecycle.
4. **Remain unavailable until a later phase:** live order placement/cancellation, live market data,
   real Zerodha connectivity — must not be enabled in analysis/integration-foundation phases.

## Adapter extension sketch (future, not implemented)
Extend `BrokerClient` with: `get_instruments(exchange)`, `historical_data(token, from, to, interval)`,
`quote(symbols)`, `ltp(symbols)`, `order_margins(orders)`, `order_history(order_id)`,
`trades(order_id)`, `funds()`, and a `MarketDataStream`/websocket abstraction. Enable capabilities
per phase with guardrails; keep `place_order` mediated by the execution engine, never by plugins
directly.
