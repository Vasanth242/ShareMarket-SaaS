import { useCallback, useState } from "react";
import {
  Badge,
  Banner,
  Button,
  ConfirmDialog,
  Dialog,
  Drawer,
  EmptyState,
  ErrorState,
  Field,
  LoadingRows,
  ModeBadge,
  PageHeader,
  Panel,
  Select,
  StatusChip,
  Table,
  TableToolbar,
  Td,
  TextArea,
  TextInput,
  Th,
} from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { useToast } from "../../components/ui";
import { toUserMessage } from "../../api/errors";
import {
  createInstance,
  instanceAction,
  listInstances,
  runIndexReplay,
  runStStep,
  type StrategyInstance,
} from "../../services/instances";
import { listCatalogue } from "../../services/plugins";
import { formatDateTime } from "../../lib/format";

type PendingAction = {
  instance: StrategyInstance;
  action: "start" | "stop" | "disable" | "enable";
};

const ACTION_COPY: Record<PendingAction["action"], { title: string; message: string; label: string; destructive: boolean }> = {
  start: {
    title: "Start instance",
    message: "The instance becomes RUNNING. Paper steps can then be executed for it.",
    label: "Start",
    destructive: false,
  },
  stop: {
    title: "Stop instance",
    message: "The instance stops processing. Existing paper positions are unaffected.",
    label: "Stop",
    destructive: false,
  },
  disable: {
    title: "Disable instance",
    message: "The instance is disabled and cannot be started until re-enabled.",
    label: "Disable",
    destructive: true,
  },
  enable: {
    title: "Enable instance",
    message: "The instance returns to a configured state. It is not started automatically.",
    label: "Enable",
    destructive: false,
  },
};

export function StrategyInstancesPage() {
  const instances = useAsync(useCallback(() => listInstances(), []));
  const catalogue = useAsync(useCallback(() => listCatalogue(), []));
  const toast = useToast();

  const [createOpen, setCreateOpen] = useState(false);
  const [strategySlug, setStrategySlug] = useState("");
  const [name, setName] = useState("");
  const [configText, setConfigText] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [pending, setPending] = useState<PendingAction | null>(null);
  const [confirmBusy, setConfirmBusy] = useState(false);
  const [detail, setDetail] = useState<StrategyInstance | null>(null);

  const [replayOpen, setReplayOpen] = useState(false);
  const [replayInstanceId, setReplayInstanceId] = useState("");
  const [replayEvents, setReplayEvents] = useState("");
  const [replayError, setReplayError] = useState<string | null>(null);
  const [replayBusy, setReplayBusy] = useState(false);

  const pluginStrategies = (catalogue.data ?? []).filter((entry) => entry.plugin);
  const allInstances = instances.data ?? [];
  const runningIndex = allInstances.filter(
    (item) => item.plugin_id === "index-st-paper" && item.status === "RUNNING"
  );
  const selectedReplayId = replayInstanceId || (runningIndex[0]?.id ?? "");

  function openCreate() {
    setStrategySlug((previous) => previous || pluginStrategies[0]?.slug || "");
    setFormError(null);
    setCreateOpen(true);
  }

  async function onCreate(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setFormError(null);
    try {
      let config: Record<string, unknown> | undefined;
      if (configText.trim()) {
        try {
          config = JSON.parse(configText);
        } catch {
          throw new Error("Configuration must be valid JSON.");
        }
      }
      await createInstance({ strategy_slug: strategySlug, name: name.trim(), config });
      setName("");
      setConfigText("");
      setCreateOpen(false);
      toast.success("Instance created. Live execution is not available.");
      await instances.reload();
    } catch (err) {
      setFormError(toUserMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function confirmAction() {
    if (!pending) return;
    setConfirmBusy(true);
    try {
      await instanceAction(pending.instance.id, pending.action);
      toast.success(`${pending.instance.name}: ${pending.action} applied.`);
      setPending(null);
      await instances.reload();
    } catch (err) {
      toast.error(toUserMessage(err));
    } finally {
      setConfirmBusy(false);
    }
  }

  async function runStep(instance: StrategyInstance) {
    try {
      const result = await runStStep(instance.id);
      toast.success(
        `Paper step complete · health ${result.health} · ${result.actions.length} action(s).`
      );
      await instances.reload();
    } catch (err) {
      toast.error(toUserMessage(err));
    }
  }

  async function replay() {
    setReplayError(null);
    if (!selectedReplayId) {
      setReplayError("Select a running Index Average instance.");
      return;
    }
    let events: Array<Record<string, unknown>>;
    try {
      const parsed = JSON.parse(replayEvents);
      if (!Array.isArray(parsed)) throw new Error("Tick replay payload must be a JSON array.");
      events = parsed;
    } catch (err) {
      setReplayError(toUserMessage(err));
      return;
    }
    setReplayBusy(true);
    try {
      const result = await runIndexReplay(selectedReplayId, { events });
      toast.success(
        `Replay complete · health ${result.health} · ${result.actions.length} action(s).`
      );
      setReplayOpen(false);
      await instances.reload();
    } catch (err) {
      setReplayError(toUserMessage(err));
    } finally {
      setReplayBusy(false);
    }
  }

  return (
    <div>
      <PageHeader
        title="Strategy Instances"
        subtitle="Per-user instances of registered strategy plugins. Paper execution only."
        meta={
          <>
            <ModeBadge mode="PAPER" />
            <Badge tone="neutral" dot={false}>
              Live execution unavailable
            </Badge>
          </>
        }
        actions={
          <>
            <Button variant="secondary" onClick={() => setReplayOpen(true)} disabled={runningIndex.length === 0}>
              Tick replay
            </Button>
            <Button variant="primary" onClick={openCreate} disabled={pluginStrategies.length === 0}>
              New instance
            </Button>
          </>
        }
      />

      {pluginStrategies.length === 0 && !catalogue.loading ? (
        <Banner tone="warn">
          No registered plugin is available for your entitlements, so instances cannot be created.
        </Banner>
      ) : null}

      <div className="mt-4">
        <Panel title="My instances" flush>
          <TableToolbar>
            <span className="text-xs text-muted">
              {allInstances.length} instance{allInstances.length === 1 ? "" : "s"}
            </span>
            <span className="text-xs text-subtle">Configuration is validated server-side</span>
          </TableToolbar>

          {instances.loading ? (
            <div className="p-4"><LoadingRows rows={4} /></div>
          ) : instances.error ? (
            <div className="p-4"><ErrorState error={instances.error} onRetry={instances.reload} /></div>
          ) : allInstances.length === 0 ? (
            <div className="p-4">
              <EmptyState
                title="No strategy instances"
                hint="Create an instance to run a registered strategy in paper mode."
                action={
                  <Button variant="primary" onClick={openCreate}>
                    Create instance
                  </Button>
                }
              />
            </div>
          ) : (
            <Table caption="Strategy instances">
              <thead>
                <tr>
                  <Th>Instance</Th>
                  <Th>Strategy</Th>
                  <Th>Mode</Th>
                  <Th>Status</Th>
                  <Th>Health</Th>
                  <Th align="right">Actions</Th>
                </tr>
              </thead>
              <tbody>
                {allInstances.map((instance) => (
                  <tr key={instance.id}>
                    <Td>
                      <button
                        type="button"
                        onClick={() => setDetail(instance)}
                        className="text-left text-text hover:text-accent"
                        title="View instance details"
                      >
                        {instance.name}
                      </button>
                      <div className="text-[11px] text-subtle">
                        {instance.plugin_id} v{instance.plugin_version}
                      </div>
                    </Td>
                    <Td className="text-muted">{instance.strategy_name}</Td>
                    <Td>
                      <ModeBadge mode={instance.execution_mode === "LIVE" ? "LIVE" : "PAPER"} />
                    </Td>
                    <Td><StatusChip status={instance.status} /></Td>
                    <Td><StatusChip status={instance.health} label={instance.health} /></Td>
                    <Td align="right">
                      <div className="flex flex-wrap justify-end gap-1">
                        <Button variant="ghost" size="sm" onClick={() => setDetail(instance)}>
                          Details
                        </Button>
                        {["CONFIGURED", "READY", "STOPPED"].includes(instance.status) && (
                          <Button
                            variant="secondary"
                            size="sm"
                            onClick={() => setPending({ instance, action: "start" })}
                          >
                            Start
                          </Button>
                        )}
                        {instance.status === "RUNNING" && (
                          <Button
                            variant="secondary"
                            size="sm"
                            onClick={() => setPending({ instance, action: "stop" })}
                          >
                            Stop
                          </Button>
                        )}
                        {instance.status === "RUNNING" && instance.plugin_id === "st-daily-touch" && (
                          <Button variant="primary" size="sm" onClick={() => void runStep(instance)}>
                            Paper step
                          </Button>
                        )}
                        {instance.status !== "DISABLED" ? (
                          <Button
                            variant="danger"
                            size="sm"
                            onClick={() => setPending({ instance, action: "disable" })}
                          >
                            Disable
                          </Button>
                        ) : (
                          <Button
                            variant="secondary"
                            size="sm"
                            onClick={() => setPending({ instance, action: "enable" })}
                          >
                            Enable
                          </Button>
                        )}
                      </div>
                    </Td>
                  </tr>
                ))}
              </tbody>
            </Table>
          )}
        </Panel>
      </div>

      {/* Create instance */}
      <Dialog
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Create instance"
        description="Only registered, trusted plugins can be instantiated. Configuration is validated against the plugin schema."
        footer={
          <>
            <Button variant="ghost" onClick={() => setCreateOpen(false)} disabled={busy}>
              Cancel
            </Button>
            <Button variant="primary" type="submit" disabled={busy || !strategySlug} onClick={() => {
              const form = document.getElementById("create-instance-form") as HTMLFormElement | null;
              form?.requestSubmit();
            }}>
              {busy ? "Creating…" : "Create instance"}
            </Button>
          </>
        }
      >
        <form id="create-instance-form" onSubmit={onCreate} className="space-y-4">
          {formError && <Banner tone="error">{formError}</Banner>}
          <Field label="Strategy" htmlFor="i-strategy" required>
            <Select
              id="i-strategy"
              value={strategySlug}
              onChange={(event) => setStrategySlug(event.target.value)}
            >
              {pluginStrategies.map((entry) => (
                <option key={entry.slug} value={entry.slug}>
                  {entry.name}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Instance name" htmlFor="i-name" required>
            <TextInput
              id="i-name"
              required
              value={name}
              onChange={(event) => setName(event.target.value)}
            />
          </Field>
          <Field
            label="Configuration (JSON, optional)"
            htmlFor="i-config"
            hint="Defaults to the plugin default configuration."
          >
            <TextArea
              id="i-config"
              className="min-h-[120px]"
              placeholder='{"instruments": ["NSE:DEMO-EQ"]}'
              value={configText}
              onChange={(event) => setConfigText(event.target.value)}
            />
          </Field>
        </form>
      </Dialog>

      {/* Confirm lifecycle action */}
      {pending && (
        <ConfirmDialog
          open
          title={ACTION_COPY[pending.action].title}
          message={`${ACTION_COPY[pending.action].message} Instance: ${pending.instance.name}.`}
          confirmLabel={ACTION_COPY[pending.action].label}
          destructive={ACTION_COPY[pending.action].destructive}
          busy={confirmBusy}
          onConfirm={() => void confirmAction()}
          onCancel={() => setPending(null)}
        />
      )}

      {/* Replay */}
      <Dialog
        open={replayOpen}
        onClose={() => setReplayOpen(false)}
        title="Index Average tick replay"
        description="Synthetic tick fixtures only. No broker, websocket or live market data is involved."
        size="lg"
        footer={
          <>
            <Button variant="ghost" onClick={() => setReplayOpen(false)} disabled={replayBusy}>
              Cancel
            </Button>
            <Button
              variant="primary"
              onClick={() => void replay()}
              disabled={replayBusy || !replayEvents.trim()}
            >
              {replayBusy ? "Replaying…" : "Replay ticks"}
            </Button>
          </>
        }
      >
        <div className="space-y-4">
          {replayError && <Banner tone="error">{replayError}</Banner>}
          <Field label="Running instance" htmlFor="replay-instance" required>
            <Select
              id="replay-instance"
              value={selectedReplayId}
              onChange={(event) => setReplayInstanceId(event.target.value)}
            >
              {runningIndex.map((instance) => (
                <option key={instance.id} value={instance.id}>
                  {instance.name}
                </option>
              ))}
            </Select>
          </Field>
          <Field
            label="Tick events (JSON array)"
            htmlFor="replay-events"
            hint="Required per event: instrument_id, timestamp, last_price. Optional: best_ask, best_bid, sequence."
            required
          >
            <TextArea
              id="replay-events"
              className="min-h-[140px]"
              placeholder='[{"instrument_id":"NFO:NIFTY24DEC24050CE","timestamp":"2026-11-30T09:16:05+05:30","last_price":"171","best_ask":"175"}]'
              value={replayEvents}
              onChange={(event) => setReplayEvents(event.target.value)}
            />
          </Field>
        </div>
      </Dialog>

      {/* Instance detail */}
      <Drawer
        open={detail !== null}
        onClose={() => setDetail(null)}
        title={detail?.name ?? ""}
        description={detail ? `${detail.plugin_id} v${detail.plugin_version}` : undefined}
        width="md"
      >
        {detail && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center gap-2">
              <ModeBadge mode={detail.execution_mode === "LIVE" ? "LIVE" : "PAPER"} />
              <StatusChip status={detail.status} />
              <StatusChip status={detail.health} label={`health: ${detail.health}`} />
            </div>

            <dl className="space-y-2 text-sm">
              <div className="flex justify-between gap-4">
                <dt className="text-muted">Strategy</dt>
                <dd className="text-right text-text">{detail.strategy_name}</dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-muted">Created</dt>
                <dd className="text-right text-muted">{formatDateTime(detail.created_at)}</dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-muted">Updated</dt>
                <dd className="text-right text-muted">{formatDateTime(detail.updated_at)}</dd>
              </div>
            </dl>

            {detail.health_message && (
              <Banner tone={detail.health === "FAIL" ? "error" : "neutral"}>
                {detail.health_message}
              </Banner>
            )}

            <div>
              <h3 className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-muted">
                Configuration
              </h3>
              <pre className="scroll-thin max-h-72 overflow-auto rounded-md border border-border bg-surface2 p-3 text-xs text-text">
                {JSON.stringify(detail.config, null, 2)}
              </pre>
            </div>

            <p className="text-xs text-subtle">
              Configuration can only be changed while the instance is stopped.
            </p>
          </div>
        )}
      </Drawer>
    </div>
  );
}
