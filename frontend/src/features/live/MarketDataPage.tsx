import { useCallback, useState } from "react";
import {
  Badge,
  Banner,
  Button,
  EmptyState,
  ErrorState,
  LoadingRows,
  PageHeader,
  Panel,
  Select,
  StatusChip,
  Table,
  Td,
  Th,
  useToast,
} from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { toUserMessage } from "../../api/errors";
import {
  addWatchlist,
  getLiveMarketData,
  listMarketInstruments,
  listWatchlist,
  removeWatchlist,
} from "../../services/marketData";

export function MarketDataPage() {
  const live = useAsync(useCallback(() => getLiveMarketData(), []));
  const instruments = useAsync(useCallback(() => listMarketInstruments(), []));
  const watchlist = useAsync(useCallback(() => listWatchlist(), []));
  const toast = useToast();
  const [selected, setSelected] = useState("");

  const health = live.data?.health;
  const quotes = Object.values(live.data?.quotes ?? {});
  const options = instruments.data ?? [];

  async function add() {
    const instrumentId = selected || options[0]?.instrument_id || "";
    if (!instrumentId) return;
    try {
      await addWatchlist(instrumentId);
      setSelected("");
      toast.success("Instrument added to watchlist.");
      await watchlist.reload();
      await live.reload();
    } catch (caught) {
      toast.error(toUserMessage(caught));
    }
  }

  async function remove(id: string) {
    try {
      await removeWatchlist(id);
      await watchlist.reload();
      await live.reload();
    } catch (caught) {
      toast.error(toUserMessage(caught));
    }
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title="Market Data"
        subtitle="Read-only KiteTicker bridge. No broker credentials are exposed to the browser and no order capability exists."
        meta={
          <>
            <Badge tone="neutral" dot={false}>LIVE feed</Badge>
            <StatusChip status={health?.status ?? "UNKNOWN"} />
          </>
        }
        actions={<Button variant="secondary" onClick={() => void live.reload()}>Refresh</Button>}
      />

      {live.error ? <ErrorState error={live.error} onRetry={live.reload} /> : null}
      {live.data?.stale ? (
        <Banner tone="warn" title="Market data is stale">
          Last update: {live.data.updated_at ?? "never"}. Verify the feed service and token session.
        </Banner>
      ) : null}
      {health?.error ? <Banner tone="warn" title="Feed health">{health.error}</Banner> : null}

      <div className="grid gap-4 md:grid-cols-3">
        <Panel title="Connection">
          <div className="text-2xl font-semibold text-text">{health?.connected ? "Connected" : "Disconnected"}</div>
          <p className="mt-1 text-xs text-subtle">
            {health?.fresh ? "Fresh feed" : "No fresh tick"} · {health?.subscriptions ?? 0} subscriptions
          </p>
        </Panel>
        <Panel title="Last update">
          <div className="text-sm text-text">{live.data?.updated_at ?? "No state published"}</div>
          <p className="mt-1 text-xs text-subtle">{health?.last_event_age_seconds ?? "—"} seconds ago</p>
        </Panel>
        <Panel title="Source">
          <div className="text-sm text-text">Kite / LIVE</div>
          <p className="mt-1 text-xs text-subtle">Synthetic data is labelled DEMO where applicable.</p>
        </Panel>
      </div>

      <Panel title="Live quotes" subtitle="Only instruments published by the protected feed are shown.">
        {live.loading ? (
          <LoadingRows rows={4} />
        ) : quotes.length === 0 ? (
          <EmptyState title="No live quotes" hint="The market-data bridge has not published quotes yet." />
        ) : (
          <Table caption="Live market quotes">
            <thead><tr><Th>Instrument</Th><Th>LTP</Th><Th>Bid / Ask</Th><Th>Timestamp</Th><Th>Source</Th></tr></thead>
            <tbody>
              {quotes.map((quote) => (
                <tr key={quote.instrument_id}>
                  <Td>{quote.instrument_id}</Td>
                  <Td>{quote.last_price}</Td>
                  <Td>{quote.best_bid ?? "—"} / {quote.best_ask ?? "—"}</Td>
                  <Td>{quote.timestamp}</Td>
                  <Td><Badge tone={quote.is_synthetic ? "warn" : "profit"}>{quote.is_synthetic ? "DEMO" : "LIVE"}</Badge></Td>
                </tr>
              ))}
            </tbody>
          </Table>
        )}
      </Panel>

      <Panel title="Watchlist" subtitle="Persisted per authenticated user; adding here does not expose credentials.">
        <div className="mb-4 flex flex-col gap-2 sm:flex-row">
          <Select value={selected} onChange={(event) => setSelected(event.target.value)} aria-label="Instrument">
            <option value="">Select an instrument</option>
            {options.map((instrument) => (
              <option key={instrument.instrument_id} value={instrument.instrument_id}>
                {instrument.trading_symbol} · {instrument.exchange}
              </option>
            ))}
          </Select>
          <Button variant="primary" onClick={() => void add()} disabled={!options.length}>Add</Button>
        </div>
        {watchlist.loading ? <LoadingRows rows={3} /> : !watchlist.data?.length ? (
          <EmptyState title="Empty watchlist" hint="Add an instrument above." />
        ) : (
          <Table caption="Market watchlist">
            <thead><tr><Th>Instrument</Th><Th>Added</Th><Th>Actions</Th></tr></thead>
            <tbody>
              {watchlist.data.map((item) => (
                <tr key={item.id}>
                  <Td>{item.instrument_id}</Td>
                  <Td>{item.created_at}</Td>
                  <Td align="right"><Button size="sm" variant="danger" onClick={() => void remove(item.id)}>Remove</Button></Td>
                </tr>
              ))}
            </tbody>
          </Table>
        )}
      </Panel>
    </div>
  );
}
