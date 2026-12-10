import { useCallback } from "react";
import { Link } from "react-router-dom";
import {
  Badge,
  Banner,
  Button,
  EmptyState,
  ErrorState,
  LoadingRows,
  MetricCard,
  ModeBadge,
  PageHeader,
  Panel,
  StatusChip,
  Table,
  Td,
  Th,
} from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { listInstances } from "../../services/instances";
import { getLiveness, getReadiness } from "../../services/health";
import { getStOperationalDatabase } from "../../services/stOperational";
import { formatDateTime } from "../../lib/format";

/**
 * ST Daily Touch — LIVE.
 *
 * The trading engine is the external ST service; ShareMarket does not execute for
 * it. This page therefore shows only strategy/instance/service facts that the
 * backend actually exposes. Position and order visibility requires the read-only
 * integration API, which is not registered yet — so we state that plainly instead
 * of inventing numbers.
 */
export function StLivePage() {
  const instances = useAsync(useCallback(() => listInstances(), []));
  const readiness = useAsync(useCallback(() => getReadiness(), []));
  const liveness = useAsync(useCallback(() => getLiveness(), []));
  const operationalDb = useAsync(useCallback(() => getStOperationalDatabase(200), []));

  const stInstances = (instances.data ?? []).filter((item) => item.plugin_id === "st-daily-touch");
  const backendOk =
    readiness.data?.status?.toUpperCase() === "OK" && liveness.data?.status?.toUpperCase() === "OK";

  return (
    <div>
      <PageHeader
        title="ST Daily Touch"
        subtitle="Live execution runs in the external ST service. ShareMarket observes it and never places orders."
        meta={
          <>
            <ModeBadge mode="LIVE" />
            <Badge tone="neutral" dot={false}>
              External execution engine
            </Badge>
            <Badge tone="neutral" dot={false}>
              Read-only integration
            </Badge>
          </>
        }
      />

      <Banner tone="warn" title="Read-only">
        ShareMarket does not submit, modify, cancel or recover any live order for this strategy. All
        trading actions remain inside the existing ST service.
      </Banner>

      <div className="mt-4 grid gap-4 lg:grid-cols-3">
        <Panel title="Service status" className="lg:col-span-2">
          {instances.loading || readiness.loading || liveness.loading ? (
            <LoadingRows rows={3} />
          ) : instances.error ? (
            <ErrorState error={instances.error} onRetry={instances.reload} />
          ) : (
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="rounded-md border border-border p-3">
                <div className="text-xs text-muted">ShareMarket API</div>
                <div className="mt-1.5">
                  <StatusChip
                    status={liveness.error ? "FAILED" : liveness.data?.status ?? "UNKNOWN"}
                  />
                </div>
                <p className="mt-1.5 text-xs text-subtle">
                  {liveness.error
                    ? "Liveness check failed."
                    : `Checked ${liveness.data?.time ?? "—"}`}
                </p>
              </div>
              <div className="rounded-md border border-border p-3">
                <div className="text-xs text-muted">Database readiness</div>
                <div className="mt-1.5">
                  <StatusChip status={readiness.data?.checks?.database?.status ?? "UNKNOWN"} />
                </div>
                <p className="mt-1.5 text-xs text-subtle">
                  {readiness.error ? "Readiness check failed." : `Overall ${readiness.data?.status ?? "—"}`}
                </p>
              </div>
              <div className="rounded-md border border-border p-3">
                <div className="text-xs text-muted">Registered ST instances</div>
                <div className="num mt-1 text-lg font-semibold text-text">
                  {stInstances.length}
                </div>
                <p className="mt-1 text-xs text-subtle">
                  {stInstances.length === 0
                    ? "No ST instance is registered for your account."
                    : stInstances.map((item) => item.status).join(", ")}
                </p>
              </div>
              <div className="rounded-md border border-border p-3">
                <div className="text-xs text-muted">Snapshot ingestion</div>
                <div className="mt-1.5">
                  <StatusChip status="UNKNOWN" label="Not exposed" />
                </div>
                <p className="mt-1.5 text-xs text-subtle">
                  The read-only integration API is not registered.
                </p>
              </div>
            </div>
          )}
        </Panel>

        <div className="space-y-4">
          <MetricCard
            label="Open positions"
            value="—"
            hint="Requires the integration API"
          />
          <MetricCard
            label="Unprotected positions"
            value="—"
            hint="Requires broker-verified stop-loss evidence"
          />
        </div>
      </div>

      <div className="mt-4">
        <Panel
          title="Operational database"
          subtitle="ST Daily Touch — operational database (read-only snapshot)"
          flush
          actions={
            <>
              <Badge tone="neutral" dot={false}>
                Read-only
              </Badge>
              {operationalDb.data?.snapshot && (
                <StatusChip status={operationalDb.data.snapshot.freshness} />
              )}
            </>
          }
        >
          {operationalDb.loading ? (
            <div className="p-5">
              <LoadingRows rows={3} />
            </div>
          ) : operationalDb.error ? (
            <div className="p-5">
              <ErrorState error={operationalDb.error} onRetry={operationalDb.reload} />
            </div>
          ) : !operationalDb.data?.available ? (
            <div className="p-5">
              <EmptyState
                title="No operational snapshot available"
                hint={
                  operationalDb.data?.reason ??
                  "Capture a read-only snapshot on the ST host to populate this panel."
                }
              />
              <p className="mt-3 text-xs text-subtle">
                The original ST database is never opened by this application. Only a
                ShareMarket-owned snapshot is read.
              </p>
            </div>
          ) : (
            <div className="space-y-4 p-5">
              <Banner tone="warn" title="Not a trade ledger">
                This database contains daily entry-lock reservations only. It does not contain
                orders, positions, fills, prices or P&amp;L, and none of these rows are
                broker-confirmed.
              </Banner>

              <dl className="grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-4">
                <div className="rounded-xl bg-surface2 p-3">
                  <dt className="text-[11px] text-muted">Last snapshot</dt>
                  <dd className="mt-0.5 text-text">
                    {formatDateTime(operationalDb.data.snapshot?.captured_at)}
                  </dd>
                </div>
                <div className="rounded-xl bg-surface2 p-3">
                  <dt className="text-[11px] text-muted">Freshness</dt>
                  <dd className="mt-0.5">
                    <StatusChip status={operationalDb.data.snapshot?.freshness ?? "UNKNOWN"} />
                  </dd>
                </div>
                <div className="rounded-xl bg-surface2 p-3">
                  <dt className="text-[11px] text-muted">Rows in snapshot</dt>
                  <dd className="num mt-0.5 text-text">
                    {operationalDb.data.schema?.row_count ?? "—"}
                  </dd>
                </div>
                <div className="rounded-xl bg-surface2 p-3">
                  <dt className="text-[11px] text-muted">Latest trading date</dt>
                  <dd className="mt-0.5 text-text">
                    {operationalDb.data.schema?.latest_trading_date ?? "—"}
                  </dd>
                </div>
              </dl>

              {operationalDb.data.rows.length === 0 ? (
                <EmptyState
                  title="No entry-lock records in this snapshot"
                  hint="The table exists but currently has no rows."
                />
              ) : (
                <Table caption="ST daily entry-lock records">
                  <thead>
                    <tr>
                      <Th>Trading date</Th>
                      <Th>Symbol</Th>
                      <Th>Side</Th>
                      <Th align="right">Qty</Th>
                      <Th>Status</Th>
                      <Th>Recorded at</Th>
                    </tr>
                  </thead>
                  <tbody>
                    {operationalDb.data.rows.map((row) => (
                      <tr key={`${row.trading_date}-${row.symbol}`}>
                        <Td className="num text-xs">{row.trading_date}</Td>
                        <Td className="num text-xs">{row.symbol}</Td>
                        <Td className={row.side === "LONG" ? "text-profit" : "text-loss"}>
                          {row.side}
                        </Td>
                        <Td align="right" className="num">{row.quantity}</Td>
                        <Td>
                          <StatusChip
                            status={row.status === "FILLED" ? "OK" : row.status}
                            label={row.status}
                          />
                        </Td>
                        <Td className="text-xs text-muted">{formatDateTime(row.created_at)}</Td>
                      </tr>
                    ))}
                  </tbody>
                </Table>
              )}

              <p className="text-xs text-subtle">
                Source file present on this host:{" "}
                <span className="text-text">
                  {operationalDb.data.source.exists ? "yes" : "no"}
                </span>
                . Orders and positions require the adapter snapshot or broker verification; they
                are not derived from this database.
              </p>
            </div>
          )}
        </Panel>
      </div>

      <div className="mt-4">
        <Panel title="Live positions &amp; orders">
          <EmptyState
            title="Position visibility is not available yet"
            hint="ST positions and orders are collected read-only by the ST integration adapter, but the backend does not expose them through an API in this release. No values are shown rather than fabricated data."
            action={
              <Link to="/instances">
                <Button variant="secondary">View strategy instances</Button>
              </Link>
            }
          />
        </Panel>
      </div>

      <div className="mt-4">
        <Panel
          title="What will appear here"
          subtitle="Once read-only observability is exposed, this page will show:"
        >
          <ul className="grid gap-2 text-sm text-muted sm:grid-cols-2">
            <li className="rounded border border-border px-3 py-2">
              Position quantity, entry price and remaining quantity — labelled
              <span className="text-text"> strategy-reported</span>.
            </li>
            <li className="rounded border border-border px-3 py-2">
              Strategy stop-loss versus broker-verified stop-loss, kept visually distinct.
            </li>
            <li className="rounded border border-border px-3 py-2">
              Target 1 / Target 2 state, including whether T1 actually filled.
            </li>
            <li className="rounded border border-border px-3 py-2">
              Snapshot freshness and last successful capture time, with stale data marked stale.
            </li>
          </ul>
          <p className="mt-3 text-xs text-subtle">
            Values with no supporting evidence will render as UNKNOWN — never as zero and never as a
            confirmed fill.
          </p>
        </Panel>
      </div>

      {backendOk ? null : (
        <p className="mt-3 text-xs text-subtle">
          Some status checks are failing; figures above may be incomplete.
        </p>
      )}
    </div>
  );
}
