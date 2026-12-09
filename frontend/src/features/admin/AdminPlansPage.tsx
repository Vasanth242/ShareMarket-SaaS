import { useCallback, useState } from "react";
import {
  Badge,
  Banner,
  Button,
  ConfirmDialog,
  Dialog,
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
  TextArea,
  TextInput,
  Th,
} from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { useToast } from "../../components/ui";
import { toUserMessage } from "../../api/errors";
import { createPlan, listAdminPlans, updatePlan } from "../../services/subscriptions";
import { formatMoney } from "../../lib/format";

const EMPTY = {
  slug: "",
  name: "",
  description: "",
  duration_days: "30",
  price: "0.00",
  currency: "INR",
  strategies: "",
};

export function AdminPlansPage() {
  const plans = useAsync(useCallback(() => listAdminPlans(), []));
  const toast = useToast();

  const [createOpen, setCreateOpen] = useState(false);
  const [form, setForm] = useState({ ...EMPTY });
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const [editingId, setEditingId] = useState<string | null>(null);
  const [editPrice, setEditPrice] = useState("");
  const [pendingToggle, setPendingToggle] = useState<{ id: string; name: string; enable: boolean } | null>(null);

  const rows = plans.data ?? [];

  async function onCreate(event: React.FormEvent) {
    event.preventDefault();
    setSubmitting(true);
    setFormError(null);
    try {
      await createPlan({
        slug: form.slug.trim(),
        name: form.name.trim(),
        description: form.description.trim(),
        duration_days: Number(form.duration_days) || 30,
        price: form.price,
        currency: form.currency.trim().toUpperCase() || "INR",
        is_enabled: true,
        strategies: form.strategies
          .split(",")
          .map((value) => value.trim())
          .filter(Boolean),
      });
      setForm({ ...EMPTY });
      setCreateOpen(false);
      toast.success("Plan created.");
      await plans.reload();
    } catch (err) {
      setFormError(toUserMessage(err));
    } finally {
      setSubmitting(false);
    }
  }

  async function savePrice(id: string) {
    try {
      await updatePlan(id, { price: editPrice });
      setEditingId(null);
      toast.success("Price updated.");
      await plans.reload();
    } catch (err) {
      toast.error(toUserMessage(err));
    }
  }

  async function applyToggle() {
    if (!pendingToggle) return;
    try {
      await updatePlan(pendingToggle.id, { is_enabled: pendingToggle.enable });
      toast.success(`Plan ${pendingToggle.enable ? "enabled" : "disabled"}.`);
      setPendingToggle(null);
      await plans.reload();
    } catch (err) {
      toast.error(toUserMessage(err));
    }
  }

  return (
    <div>
      <PageHeader
        title="Subscription Plans"
        subtitle="Create and manage plans. Prices are decimals; no payment processing is integrated."
        meta={
          <Badge tone="neutral" dot={false}>
            {rows.length} plan{rows.length === 1 ? "" : "s"}
          </Badge>
        }
        actions={
          <Button variant="primary" onClick={() => setCreateOpen(true)}>
            New plan
          </Button>
        }
      />

      <Banner tone="info">
        Disabling a plan prevents new assignments but does not revoke existing entitlements.
      </Banner>

      <div className="mt-4">
        <Panel title="Plans" flush>
          {plans.loading ? (
            <div className="p-4"><LoadingRows rows={4} /></div>
          ) : plans.error ? (
            <div className="p-4"><ErrorState error={plans.error} onRetry={plans.reload} /></div>
          ) : rows.length === 0 ? (
            <div className="p-4">
              <EmptyState
                title="No plans yet"
                hint="Create a plan to make strategies subscribable."
                action={
                  <Button variant="primary" onClick={() => setCreateOpen(true)}>
                    Create plan
                  </Button>
                }
              />
            </div>
          ) : (
            <Table caption="Plans">
              <thead>
                <tr>
                  <Th>Plan</Th>
                  <Th>Duration</Th>
                  <Th align="right">Price</Th>
                  <Th>Strategies</Th>
                  <Th>Status</Th>
                  <Th align="right">Actions</Th>
                </tr>
              </thead>
              <tbody>
                {rows.map((plan) => (
                  <tr key={plan.id}>
                    <Td>
                      <div className="text-text">{plan.name}</div>
                      <div className="text-[11px] text-subtle">{plan.slug}</div>
                    </Td>
                    <Td className="num text-muted">{plan.duration_days}d</Td>
                    <Td align="right" className="num">
                      {editingId === plan.id ? (
                        <div className="flex items-center justify-end gap-1">
                          <TextInput
                            className="num w-24 text-right"
                            value={editPrice}
                            onChange={(event) => setEditPrice(event.target.value)}
                          />
                          <Button variant="primary" size="sm" onClick={() => void savePrice(plan.id)}>
                            Save
                          </Button>
                          <Button variant="ghost" size="sm" onClick={() => setEditingId(null)}>
                            Cancel
                          </Button>
                        </div>
                      ) : (
                        formatMoney(plan.price, plan.currency)
                      )}
                    </Td>
                    <Td className="text-xs text-muted">
                      {plan.strategies.map((strategy) => strategy.slug).join(", ") || "—"}
                    </Td>
                    <Td>
                      <StatusChip
                        status={plan.is_enabled ? "ACTIVE" : "DISABLED"}
                        label={plan.is_enabled ? "Enabled" : "Disabled"}
                      />
                    </Td>
                    <Td align="right">
                      <div className="flex flex-wrap justify-end gap-1">
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => {
                            setEditingId(plan.id);
                            setEditPrice(plan.price);
                          }}
                        >
                          Edit price
                        </Button>
                        <Button
                          variant={plan.is_enabled ? "ghost" : "secondary"}
                          size="sm"
                          onClick={() =>
                            setPendingToggle({
                              id: plan.id,
                              name: plan.name,
                              enable: !plan.is_enabled,
                            })
                          }
                        >
                          {plan.is_enabled ? "Disable" : "Enable"}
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

      <Dialog
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Create plan"
        description="Slug is permanent and identifies the plan in subscriptions."
        footer={
          <>
            <Button variant="ghost" onClick={() => setCreateOpen(false)} disabled={submitting}>
              Cancel
            </Button>
            <Button
              variant="primary"
              disabled={submitting}
              onClick={() => {
                const formElement = document.getElementById("create-plan-form") as HTMLFormElement | null;
                formElement?.requestSubmit();
              }}
            >
              {submitting ? "Creating…" : "Create plan"}
            </Button>
          </>
        }
      >
        <form id="create-plan-form" onSubmit={onCreate} className="space-y-3">
          {formError && <Banner tone="error">{formError}</Banner>}
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Slug" htmlFor="p-slug" required>
              <TextInput
                id="p-slug"
                required
                value={form.slug}
                onChange={(event) => setForm({ ...form, slug: event.target.value })}
              />
            </Field>
            <Field label="Name" htmlFor="p-name" required>
              <TextInput
                id="p-name"
                required
                value={form.name}
                onChange={(event) => setForm({ ...form, name: event.target.value })}
              />
            </Field>
            <Field label="Duration (days)" htmlFor="p-dur" required>
              <TextInput
                id="p-dur"
                type="number"
                min={1}
                className="num"
                value={form.duration_days}
                onChange={(event) => setForm({ ...form, duration_days: event.target.value })}
              />
            </Field>
            <Field label="Price" htmlFor="p-price" hint="Decimal, e.g. 499.00" required>
              <TextInput
                id="p-price"
                className="num"
                value={form.price}
                onChange={(event) => setForm({ ...form, price: event.target.value })}
              />
            </Field>
            <Field label="Currency" htmlFor="p-cur" required>
              <Select
                id="p-cur"
                value={form.currency}
                onChange={(event) => setForm({ ...form, currency: event.target.value })}
              >
                <option value="INR">INR</option>
                <option value="USD">USD</option>
                <option value="EUR">EUR</option>
              </Select>
            </Field>
            <Field label="Strategy slugs" htmlFor="p-str" hint="Comma-separated">
              <TextInput
                id="p-str"
                value={form.strategies}
                onChange={(event) => setForm({ ...form, strategies: event.target.value })}
              />
            </Field>
          </div>
          <Field label="Description" htmlFor="p-desc">
            <TextArea
              id="p-desc"
              className="min-h-[72px] font-sans"
              value={form.description}
              onChange={(event) => setForm({ ...form, description: event.target.value })}
            />
          </Field>
        </form>
      </Dialog>

      {pendingToggle && (
        <ConfirmDialog
          open
          title={`${pendingToggle.enable ? "Enable" : "Disable"} plan`}
          message={
            pendingToggle.enable
              ? `"${pendingToggle.name}" will be assignable to new subscriptions.`
              : `"${pendingToggle.name}" will no longer be assignable. Existing entitlements are unaffected.`
          }
          confirmLabel={pendingToggle.enable ? "Enable plan" : "Disable plan"}
          destructive={!pendingToggle.enable}
          onConfirm={() => void applyToggle()}
          onCancel={() => setPendingToggle(null)}
        />
      )}
    </div>
  );
}
