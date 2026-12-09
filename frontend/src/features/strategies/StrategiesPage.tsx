import { useCallback, useState } from "react";
import {
  Badge,
  Banner,
  Button,
  Drawer,
  EmptyState,
  ErrorState,
  LoadingRows,
  PageHeader,
  Panel,
  StatusChip,
  Table,
  Td,
  Th,
} from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { toUserMessage } from "../../api/errors";
import {
  getPlugin,
  getPluginSchema,
  listCatalogue,
  type ConfigSchema,
  type PluginDetail,
} from "../../services/plugins";
import { listInstances } from "../../services/instances";

export function StrategiesPage() {
  const catalogue = useAsync(useCallback(() => listCatalogue(), []));
  const instances = useAsync(useCallback(() => listInstances(), []));

  const [detail, setDetail] = useState<PluginDetail | null>(null);
  const [schema, setSchema] = useState<ConfigSchema | null>(null);
  const [detailTitle, setDetailTitle] = useState("");
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);

  const entries = catalogue.data ?? [];

  async function openPlugin(pluginId: string, title: string) {
    setDetailTitle(title);
    setDetail(null);
    setSchema(null);
    setDetailError(null);
    setDetailLoading(true);
    try {
      const [pluginDetail, pluginSchema] = await Promise.all([
        getPlugin(pluginId),
        getPluginSchema(pluginId),
      ]);
      setDetail(pluginDetail);
      setSchema(pluginSchema);
    } catch (err) {
      setDetailError(toUserMessage(err));
    } finally {
      setDetailLoading(false);
    }
  }

  function instanceCount(slug: string): number {
    return (instances.data ?? []).filter((instance) => instance.strategy_slug === slug).length;
  }

  return (
    <div>
      <PageHeader
        title="Strategy Catalogue"
        subtitle="Registered, trusted strategy plugins available to your account."
        meta={
          <Badge tone="neutral" dot={false}>
            {entries.filter((entry) => entry.plugin).length} plugin(s) registered
          </Badge>
        }
      />

      <Banner tone="info">
        Plugins are trusted, explicitly registered modules. There is no dynamic upload or marketplace.
      </Banner>

      <div className="mt-4">
        <Panel title="Catalogue" flush>
          {catalogue.loading ? (
            <div className="p-4"><LoadingRows rows={4} /></div>
          ) : catalogue.error ? (
            <div className="p-4"><ErrorState error={catalogue.error} onRetry={catalogue.reload} /></div>
          ) : entries.length === 0 ? (
            <div className="p-4">
              <EmptyState
                title="No strategies in the catalogue"
                hint="Catalogue entries are seeded by migrations. If this is unexpected, check the backend."
              />
            </div>
          ) : (
            <Table caption="Strategy catalogue">
              <thead>
                <tr>
                  <Th>Strategy</Th>
                  <Th>Plugin</Th>
                  <Th>Contract</Th>
                  <Th>State</Th>
                  <Th align="right">Instances</Th>
                  <Th align="right">Details</Th>
                </tr>
              </thead>
              <tbody>
                {entries.map((entry) => (
                  <tr key={entry.slug}>
                    <Td>
                      <div className="text-text">{entry.name}</div>
                      <div className="text-[11px] text-subtle">{entry.slug}</div>
                    </Td>
                    <Td>
                      {entry.plugin ? (
                        <>
                          <div className="text-muted">{entry.plugin.plugin_id}</div>
                          <div className="num text-[11px] text-subtle">
                            v{entry.plugin.plugin_version}
                          </div>
                        </>
                      ) : (
                        <StatusChip status="UNKNOWN" label="No plugin" />
                      )}
                    </Td>
                    <Td>
                      {entry.plugin ? (
                        <StatusChip
                          status={entry.plugin.contract_compatible ? "OK" : "FAILED"}
                          label={
                            entry.plugin.contract_compatible ? "Compatible" : "Incompatible"
                          }
                        />
                      ) : (
                        "—"
                      )}
                    </Td>
                    <Td>{entry.plugin ? <StatusChip status={entry.plugin.state} /> : "—"}</Td>
                    <Td align="right" className="num">{instanceCount(entry.slug)}</Td>
                    <Td align="right">
                      {entry.plugin ? (
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => void openPlugin(entry.plugin!.plugin_id, entry.name)}
                        >
                          View
                        </Button>
                      ) : (
                        "—"
                      )}
                    </Td>
                  </tr>
                ))}
              </tbody>
            </Table>
          )}
        </Panel>
      </div>

      <Drawer
        open={detailTitle !== ""}
        onClose={() => setDetailTitle("")}
        title={detailTitle}
        description="Plugin metadata and configuration contract"
        width="lg"
      >
        {detailLoading ? (
          <LoadingRows rows={5} />
        ) : detailError ? (
          <ErrorState error={new Error(detailError)} />
        ) : detail ? (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center gap-2">
              <StatusChip status={detail.state} />
              <StatusChip
                status={detail.health.status === "OK" ? "OK" : "FAILED"}
                label={`health: ${detail.health.status}`}
              />
              <Badge tone="neutral" dot={false}>
                {detail.plugin_id}
              </Badge>
            </div>

            <p className="text-sm text-muted">{detail.description}</p>

            <dl className="grid gap-2 text-sm sm:grid-cols-2">
              <div className="flex justify-between gap-3 rounded border border-border px-3 py-2">
                <dt className="text-muted">Provider</dt>
                <dd className="truncate text-right text-text">{detail.provider}</dd>
              </div>
              <div className="flex justify-between gap-3 rounded border border-border px-3 py-2">
                <dt className="text-muted">Plugin version</dt>
                <dd className="num text-text">{detail.plugin_version}</dd>
              </div>
              <div className="flex justify-between gap-3 rounded border border-border px-3 py-2">
                <dt className="text-muted">Strategy version</dt>
                <dd className="num text-text">{detail.strategy_version}</dd>
              </div>
              <div className="flex justify-between gap-3 rounded border border-border px-3 py-2">
                <dt className="text-muted">Contract</dt>
                <dd className="num text-text">
                  {detail.contract_version} / {detail.platform_contract_version}
                </dd>
              </div>
            </dl>

            <div>
              <h3 className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-muted">
                Capabilities
              </h3>
              <div className="flex flex-wrap gap-1">
                {detail.capabilities.map((capability) => (
                  <Badge key={capability} tone="neutral" dot={false}>
                    {capability}
                  </Badge>
                ))}
              </div>
            </div>

            {schema && (
              <div>
                <h3 className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-muted">
                  Configuration schema
                </h3>
                <p className="mb-2 text-xs text-subtle">
                  Required: {schema.required.length ? schema.required.join(", ") : "none"}
                </p>
                <pre className="scroll-thin max-h-80 overflow-auto rounded-md border border-border bg-surface2 p-3 text-xs text-text">
                  {JSON.stringify(schema.config_schema, null, 2)}
                </pre>
              </div>
            )}
          </div>
        ) : null}
      </Drawer>
    </div>
  );
}
