# Index Strategy — Analysis

> **SUPERSEDED (Phase 7):** The original source was analyzed read-only and the real analysis now
> lives in `Index-avg_analysis.md` (this file is retained as historical Phase 1 scaffolding).

## How to complete this document
Inspect all source files. Populate with exact references. Produce change reports for any adaptation.

## 1. Original architecture
- Files & modules:
- Entry point(s):
- Dependencies:
- Config:
- Persistent state:
- Logging / notifications:
- Failure handling:

## 2. Trading logic (fill from source only)
| Concern | Original behavior (file:line) | Notes |
|---|---|---|
| Market reference (index) | | |
| Instrument selection | | |
| Options selection (strike/expiry) | | |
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
| Indicators | | |

## 3. Broker interaction
- Broker SDK:
- Auth/session:
- Order/position/funds calls:
- Error handling:

## 4. Scheduling & timing
- Trigger:
- Expiry/roll logic:
- Market-hours assumptions:
- Timezone:

## 5. Configuration
- Parameters/defaults (verbatim):
- Live-enabling defaults (must not inherit):
- Original validation:

## 6. Integration boundaries
- Adapter seam:
- Injected services:
- State to preserve:
- Behavior to keep equivalent:

## 7. Risks
- (once known)

## 8. Regression test plan
- Fixtures/recorded responses:
- Expected signals/orders:
- Parity criteria:

## Sign-off
- [ ] Source inspected in full
- [ ] No logic changes without change report
- [ ] Defaults paper-safe
