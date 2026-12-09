import { useCallback, useState } from "react";
import {
  Badge,
  Banner,
  Button,
  ConfirmDialog,
  EmptyState,
  ErrorState,
  Field,
  LoadingRows,
  PageHeader,
  Panel,
  Select,
  StatusChip,
  Table,
  Td,
  TextInput,
  Th,
} from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { useToast } from "../../components/ui";
import { toUserMessage } from "../../api/errors";
import {
  connectionAction,
  createConnection,
  deleteConnection,
  listBrokers,
  listConnections,
  validateConnection,
} from "../../services/brokers";
import { formatDateTime } from "../../lib/format";

export function BrokersPage() {
  const brokers = useAsync(useCallback(() => listBrokers(), []));
  const connections = useAsync(useCallback(() => listConnections(), []));
  const toast = useToast();

  const [selectedBroker, setSelectedBroker] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [credValues, setCredValues] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [pendingDelete, setPendingDelete] = useState<{ id: string; name: string } | null>(null);

  const adapters = brokers.data ?? [];
  const activeBroker = selectedBroker || adapters[0]?.broker_id || "";
  const adapter = adapters.find((item) => item.broker_id === activeBroker);

  async function onCreate(event: React.FormEvent) {
    event.preventDefault();
    if (!adapter) return;
    setBusy(true);
    setFormError(null);
    try {
      const credentials: Record<string, string> = {};
      for (const field of adapter.credential_fields) {
        credentials[field.name] = credValues[field.name] ?? "";
      }
      await createConnection({
        broker_id: activeBroker,
        display_name: displayName,
        credentials,
      });
      setDisplayName("");
      setCredValues({});
      toast.success("Connection saved. Credentials are encrypted and never displayed.");
      await connections.reload();
    } catch (err) {
      setFormError(toUserMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function onValidate(id: string) {
    try {
      const result = await validateConnection(id);
      toast.success(result.validation.message);
      await connections.reload();
    } catch (err) {
      toast.error(toUserMessage(err));
    }
  }

  async function onAction(id: string, action: "disconnect" | "disable" | "enable") {
    try {
      await connectionAction(id, action);
      toast.success(`Connection ${action}d.`);
      await connections.reload();
    } catch (err) {
      toast.error(toUserMessage(err));
    }
  }

  async function onDelete() {
    if (!pendingDelete) return;
    try {
      await deleteConnection(pendingDelete.id);
      toast.success("Connection deleted.");
      setPendingDelete(null);
      await connections.reload();
    } catch (err) {
      toast.error(toUserMessage(err));
    }
  }

  return (
    <div>
      <PageHeader
        title="Broker Connections"
        subtitle="Broker-independent adapters. No live broker connection or order execution is enabled."
        meta={
          <Badge tone="warn" dot={false}>
            Adapters: connection validation only
          </Badge>
        }
      />

      <Banner tone="warn" title="No live trading">
        The simulated adapter validates connection state only. The Zerodha adapter is a skeleton with
        local credential-format checks. Credentials are encrypted at rest and never returned.
      </Banner>

      <div className="mt-4">
        <Panel title="Adapter capabilities" flush>
          {brokers.loading ? (
            <div className="p-4"><LoadingRows rows={2} /></div>
          ) : brokers.error ? (
            <div className="p-4"><ErrorState error={brokers.error} onRetry={brokers.reload} /></div>
          ) : (
            <Table caption="Broker adapters">
              <thead>
                <tr>
                  <Th>Adapter</Th>
                  <Th>Type</Th>
                  <Th>Real auth</Th>
                  <Th>Market data</Th>
                  <Th>Orders</Th>
                  <Th>Enabled capabilities</Th>
                </tr>
              </thead>
              <tbody>
                {adapters.map((item) => (
                  <tr key={item.broker_id}>
                    <Td>
                      <div className="text-text">{item.name}</div>
                      <div className="num text-[11px] text-subtle">
                        {item.broker_id} · v{item.adapter_version}
                      </div>
                    </Td>
                    <Td>
                      <StatusChip
                        status={item.is_simulated ? "INFO" : "DISABLED"}
                        label={item.is_simulated ? "Simulated" : "Skeleton"}
                      />
                    </Td>
                    <Td>
                      <StatusChip
                        status={item.real_validation_implemented ? "OK" : "DISABLED"}
                        label={item.real_validation_implemented ? "Implemented" : "Not implemented"}
                      />
                    </Td>
                    <Td>
                      <StatusChip status={item.market_data_enabled ? "OK" : "DISABLED"} />
                    </Td>
                    <Td>
                      <StatusChip status={item.orders_enabled ? "OK" : "DISABLED"} />
                    </Td>
                    <Td className="text-xs text-muted">
                      {item.capabilities.enabled.join(", ") || "none"}
                    </Td>
                  </tr>
                ))}
              </tbody>
            </Table>
          )}
        </Panel>
      </div>

      <div className="mt-4 grid items-start gap-4 lg:grid-cols-3">
        <Panel title="Add connection" className="lg:col-span-1">
          {brokers.loading ? (
            <LoadingRows rows={4} />
          ) : (
            <form onSubmit={onCreate} className="space-y-3">
              {formError && <Banner tone="error">{formError}</Banner>}
              <Field label="Adapter" htmlFor="b-adapter" required>
                <Select
                  id="b-adapter"
                  value={activeBroker}
                  onChange={(event) => {
                    setSelectedBroker(event.target.value);
                    setCredValues({});
                    setFormError(null);
                  }}
                >
                  {adapters.map((item) => (
                    <option key={item.broker_id} value={item.broker_id}>
                      {item.name}
                      {item.is_simulated ? " (simulated)" : ""}
                    </option>
                  ))}
                </Select>
              </Field>
              <Field label="Display name" htmlFor="b-name" hint="Optional">
                <TextInput
                  id="b-name"
                  value={displayName}
                  onChange={(event) => setDisplayName(event.target.value)}
                />
              </Field>

              {adapter && (
                <Banner tone={adapter.is_simulated ? "info" : "warn"}>
                  {adapter.is_simulated
                    ? "Simulated adapter: credentials are stored encrypted but no broker is contacted."
                    : "Real Zerodha authentication is not implemented; only credential structure is checked."}
                </Banner>
              )}

              {adapter?.credential_fields.map((field) => (
                <Field
                  key={field.name}
                  label={field.name}
                  hint={field.description}
                  htmlFor={`cred-${field.name}`}
                  required={field.required}
                >
                  <TextInput
                    id={`cred-${field.name}`}
                    type={field.secret ? "password" : "text"}
                    autoComplete="off"
                    value={credValues[field.name] ?? ""}
                    onChange={(event) =>
                      setCredValues((previous) => ({
                        ...previous,
                        [field.name]: event.target.value,
                      }))
                    }
                  />
                </Field>
              ))}

              <Button variant="primary" type="submit" disabled={busy || !adapter}>
                {busy ? "Saving…" : "Save connection"}
              </Button>
            </form>
          )}
        </Panel>

        <Panel title="My connections" className="lg:col-span-2" flush>
          {connections.loading ? (
            <div className="p-4"><LoadingRows rows={3} /></div>
          ) : connections.error ? (
            <div className="p-4"><ErrorState error={connections.error} onRetry={connections.reload} /></div>
          ) : (connections.data ?? []).length === 0 ? (
            <div className="p-4">
              <EmptyState
                title="No broker connections"
                hint="Add a simulated connection to exercise the workflow without any real broker access."
              />
            </div>
          ) : (
            <Table caption="Broker connections">
              <thead>
                <tr>
                  <Th>Connection</Th>
                  <Th>Status</Th>
                  <Th>Credentials</Th>
                  <Th>Last validated</Th>
                  <Th align="right">Actions</Th>
                </tr>
              </thead>
              <tbody>
                {(connections.data ?? []).map((connection) => (
                  <tr key={connection.id}>
                    <Td>
                      <div className="text-text">{connection.display_name}</div>
                      <div className="text-[11px] text-subtle">
                        {connection.broker_name} · {connection.is_simulated ? "simulated" : "skeleton"}
                      </div>
                    </Td>
                    <Td>
                      <div className="flex flex-col gap-1">
                        <StatusChip status={connection.status} />
                        <span className="text-[11px] text-subtle">
                          {connection.credential_status.replace(/_/g, " ").toLowerCase()}
                        </span>
                      </div>
                    </Td>
                    <Td className="num text-xs">{connection.credential_hint || "••••"}</Td>
                    <Td className="text-xs text-muted">
                      {formatDateTime(connection.last_validated_at)}
                    </Td>
                    <Td align="right">
                      <div className="flex flex-wrap justify-end gap-1">
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => void onValidate(connection.id)}
                        >
                          Validate
                        </Button>
                        {connection.status === "DISABLED" ? (
                          <Button
                            variant="secondary"
                            size="sm"
                            onClick={() => void onAction(connection.id, "enable")}
                          >
                            Enable
                          </Button>
                        ) : (
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => void onAction(connection.id, "disable")}
                          >
                            Disable
                          </Button>
                        )}
                        <Button
                          variant="danger"
                          size="sm"
                          onClick={() =>
                            setPendingDelete({
                              id: connection.id,
                              name: connection.display_name,
                            })
                          }
                        >
                          Delete
                        </Button>
                      </div>
                    </Td>
                  </tr>
                ))}
              </tbody>
            </Table>
          )}
        </Panel>
      </div>

      {pendingDelete && (
        <ConfirmDialog
          open
          title="Delete broker connection"
          message={`This permanently removes "${pendingDelete.name}" and its encrypted credentials. This cannot be undone.`}
          confirmLabel="Delete connection"
          destructive
          onConfirm={() => void onDelete()}
          onCancel={() => setPendingDelete(null)}
        />
      )}
    </div>
  );
}
