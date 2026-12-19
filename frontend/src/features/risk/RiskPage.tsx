import { useCallback, useEffect, useState } from "react";
import {
  Banner,
  Button,
  Checkbox,
  Field,
  LoadingRows,
  PageHeader,
  Panel,
  TextInput,
  useToast,
} from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { toUserMessage } from "../../api/errors";
import {
  getDailyLossStatus,
  getRiskConfiguration,
  updateRiskConfiguration,
  type RiskConfiguration,
} from "../../services/risk";

function formFrom(config: RiskConfiguration) {
  return {
    is_enabled: config.is_enabled,
    max_order_value: config.max_order_value,
    max_quantity: config.max_quantity,
    max_open_positions: String(config.max_open_positions),
    max_daily_loss: config.max_daily_loss,
    max_gross_exposure: config.max_gross_exposure,
    max_orders_per_minute: String(config.max_orders_per_minute),
    allowed_instrument_types: config.allowed_instrument_types.join(", "),
  };
}

export function RiskPage() {
  const config = useAsync(useCallback(() => getRiskConfiguration(), []));
  const daily = useAsync(useCallback(() => getDailyLossStatus(), []));
  const toast = useToast();
  const [form, setForm] = useState<ReturnType<typeof formFrom> | null>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (config.data) setForm(formFrom(config.data));
  }, [config.data]);

  function set<K extends keyof NonNullable<typeof form>>(key: K, value: NonNullable<typeof form>[K]) {
    setForm((current) => (current ? { ...current, [key]: value } : current));
  }

  async function save() {
    if (!form) return;
    setSaving(true);
    setError(null);
    try {
      await updateRiskConfiguration({
        is_enabled: form.is_enabled,
        max_order_value: form.max_order_value.trim(),
        max_quantity: form.max_quantity.trim(),
        max_open_positions: Number(form.max_open_positions),
        max_daily_loss: form.max_daily_loss.trim(),
        max_gross_exposure: form.max_gross_exposure.trim(),
        max_orders_per_minute: Number(form.max_orders_per_minute),
        allowed_instrument_types: form.allowed_instrument_types
          .split(",")
          .map((value) => value.trim().toUpperCase())
          .filter(Boolean),
      });
      toast.success("Risk configuration saved.");
      await config.reload();
    } catch (caught) {
      setError(toUserMessage(caught));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title="Risk Management"
        subtitle="Backend-enforced PAPER risk limits. LIVE execution remains disabled until separately approved."
      />

      {daily.data ? (
        <Banner tone={daily.data.breached || !daily.data.available ? "warn" : "neutral"}>
          Daily loss guardrail: {daily.data.status}
          {daily.data.limit ? ` · limit ${daily.data.limit}` : ""}
          {daily.data.reason ? ` · ${daily.data.reason}` : ""}
        </Banner>
      ) : null}

      {error ? <Banner tone="warn">{error}</Banner> : null}

      <Panel title="Risk configuration" subtitle="Applies to this account's new PAPER entries.">
        {config.loading || !form ? (
          <LoadingRows rows={5} />
        ) : (
          <div className="grid gap-4 md:grid-cols-2">
            <div className="md:col-span-2">
              <Checkbox
                label="Risk enforcement enabled"
                checked={form.is_enabled}
                onChange={(value) => set("is_enabled", value)}
                description="When disabled, the backend records bypass decisions but does not block entries."
              />
            </div>
            <Field label="Max order value" htmlFor="max-order-value">
              <TextInput
                id="max-order-value"
                value={form.max_order_value}
                onChange={(event) => set("max_order_value", event.target.value)}
              />
            </Field>
            <Field label="Max quantity" htmlFor="max-quantity">
              <TextInput
                id="max-quantity"
                value={form.max_quantity}
                onChange={(event) => set("max_quantity", event.target.value)}
              />
            </Field>
            <Field label="Max open positions" htmlFor="max-open-positions">
              <TextInput
                id="max-open-positions"
                type="number"
                min={0}
                value={form.max_open_positions}
                onChange={(event) => set("max_open_positions", event.target.value)}
              />
            </Field>
            <Field label="Max daily loss" htmlFor="max-daily-loss">
              <TextInput
                id="max-daily-loss"
                value={form.max_daily_loss}
                onChange={(event) => set("max_daily_loss", event.target.value)}
              />
            </Field>
            <Field label="Max gross exposure" htmlFor="max-gross-exposure">
              <TextInput
                id="max-gross-exposure"
                value={form.max_gross_exposure}
                onChange={(event) => set("max_gross_exposure", event.target.value)}
              />
            </Field>
            <Field label="Max orders per minute" htmlFor="max-orders-per-minute">
              <TextInput
                id="max-orders-per-minute"
                type="number"
                min={1}
                value={form.max_orders_per_minute}
                onChange={(event) => set("max_orders_per_minute", event.target.value)}
              />
            </Field>
            <Field
              label="Allowed instrument types"
              htmlFor="allowed-instrument-types"
              hint="Comma-separated, for example: EQUITY, FUTURE, OPTION"
            >
              <TextInput
                id="allowed-instrument-types"
                value={form.allowed_instrument_types}
                onChange={(event) => set("allowed_instrument_types", event.target.value)}
              />
            </Field>
            <div className="md:col-span-2 flex items-center gap-3">
              <Button variant="primary" onClick={() => void save()} disabled={saving}>
                {saving ? "Saving…" : "Save risk configuration"}
              </Button>
              <Button variant="secondary" onClick={() => void config.reload()} disabled={saving}>
                Reload
              </Button>
            </div>
          </div>
        )}
      </Panel>
    </div>
  );
}
