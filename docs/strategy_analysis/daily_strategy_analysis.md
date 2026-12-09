# Daily Strategy — Analysis

> **SUPERSEDED (Phase 7):** The original source was analyzed read-only and the real analysis now
> lives in `STdailytouchzerodha_analysis.md` (this file is retained as historical Phase 1 scaffolding).

## How to complete this document (on source availability)
Inspect every source file, entry point, dependency and config. Populate each section with exact file
references and quoted logic. Then produce a **change report** for any required adaptation (see
`architecture/strategy_integration.md`).

## 1. Original architecture
- Files & modules:
- Entry point(s):
- Dependency list (libraries, versions):
- Config source(s) / env:
- Persistent state:
- Logging:
- Notifications:
- Failure handling:

## 2. Trading logic (fill from source only)
| Concern | Original behavior (file:line) | Notes |
|---|---|---|
| Instrument selection | | |
| Market scanning | | |
| Signal generation | | |
| Entry conditions | | |
| Exit conditions | | |
| Stop-loss | | |
| Targets | | |
| Trailing stop | | |
| Position sizing | | |
| Order types / placement | | |
| Market filters | | |
| Time filters | | |
| Trading indicators | | |

## 3. Broker interaction
- Broker SDK used:
- Auth/session:
- Order APIs called:
- Position/funds calls:
- Error handling:

## 4. Scheduling & timing
- Trigger mechanism:
- Market-hours assumptions:
- Timezone handling:
- Rate/interval:

## 5. Configuration
- Parameters and defaults (verbatim):
- Which defaults are live-enabling? (must NOT be inherited as platform defaults):
- Validation present in original:

## 6. Integration boundaries
- Adapter seam identified:
- Dependencies to inject (broker, market data, risk, execution, notify, logger):
- State to preserve:
- Behavior that must remain byte-for-byte equivalent:

## 7. Risks
- (list once source is known)

## 8. Regression test plan
- Deterministic inputs / fixtures:
- Recorded broker responses:
- Expected signals/orders/exits:
- Parity criteria vs original:

## Sign-off
- [ ] Source inspected in full
- [ ] No logic changes made without change report
- [ ] Defaults are paper-safe
