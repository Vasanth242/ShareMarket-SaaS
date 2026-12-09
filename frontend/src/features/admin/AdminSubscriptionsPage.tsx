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
  assignSubscription,
  listAdminPlans,
  listAdminSubscriptions,
  subscriptionAction,
} from "../../services/subscriptions";
import { formatDate, formatDateTime } from "../../lib/format";

type PendingCancel = { id: string; label: string } | null;

export function AdminSubscriptionsPage() {
  const plans = useAsync(useCallback(() => listAdminPlans(), []));
  const [userIdFilter, setUserIdFilter] = useState("");
  const [appliedFilter, setAppliedFilter] = useState("");

  const subs = useAsync(
    useCallback(() => listAdminSubscriptions(appliedFilter || undefined), [appliedFilter])
  );
  const toast = useToast();

  const [assignUserId, setAssignUserId] = useState("");
  const [assignPlanId, setAssignPlanId] = useState("");
  const [assignExpires, setAssignExpires] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [pendingCancel, setPendingCancel] = useState<PendingCancel>(null);

  const planOptions = plans.data ?? [];
  const activePlanId = assignPlanId || planOptions[0]?.id || "";

  async function onAssign(event: React.FormEvent) {
    event.preventDefault();
    setFormError(null);
    setBusy(true);
    try {
      await assignSubscription({
        user_id: Number(assignUserId),
        plan_id: activePlanId,
        expires_at: assignExpires ? new Date(assignExpires).toISOString() : undefined,
      });
      setAssignUserId("");
      setAssignExpires("");
      toast.success("Subscription assigned.");
      await subs.reload();
    } catch (err) {
      setFormError(toUserMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function runAction(id: string, action: "activate" | "suspend" | "cancel" | "renew") {
    try {
      await subscriptionAction(id, action, action === "renew" ? { extend_days: 30 } : {});
      toast.success(`Subscription ${action}d.`);
      setPendingCancel(null);
      await subs.reload();
    } catch (err) {
      toast.error(toUserMessage(err));
    }
  }

  const rows = subs.data ?? [];

  return (
    <div>
      <PageHeader
        title="Subscription Management"
        subtitle="Assign plans and manage subscription lifecycle. No payment processing."
      />

      <div className="grid items-start gap-4 lg:grid-cols-3">
        <Panel title="Assign subscription" className="lg:col-span-1">
          <form onSubmit={onAssign} className="space-y-3">
            {formError && <Banner tone="error">{formError}</Banner>}
            <Field label="User ID" htmlFor="a-user" hint="Numeric user identifier" required>
              <TextInput
                id="a-user"
                type="number"
                required
                className="num"
                value={assignUserId}
                onChange={(event) => setAssignUserId(event.target.value)}
              />
            </Field>
            <Field label="Plan" htmlFor="a-plan" required>
              <Select
                id="a-plan"
                value={activePlanId}
                onChange={(event) => setAssignPlanId(event.target.value)}
              >
                {planOptions.map((plan) => (
                  <option key={plan.id} value={plan.id}>
                    {plan.name}
                    {plan.is_enabled ? "" : " (disabled)"}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Expiry override" htmlFor="a-exp" hint="Optional">
              <TextInput
                id="a-exp"
                type="datetime-local"
                value={assignExpires}
                onChange={(event) => setAssignExpires(event.target.value)}
              />
            </Field>
            <Button variant="primary" type="submit" disabled={busy || !activePlanId}>
              {busy ? "Assigning…" : "Assign subscription"}
            </Button>
            {planOptions.length === 0 && !plans.loading && (
              <p className="text-xs text-warn">Create a plan before assigning subscriptions.</p>
            )}
          </form>
        </Panel>

        <Panel
          title="Subscriptions"
          className="lg:col-span-2"
          flush
          actions={
            <Badge tone="neutral" dot={false}>
              {rows.length} record{rows.length === 1 ? "" : "s"}
            </Badge>
          }
        >
          <div className="flex flex-wrap items-end gap-2 border-b border-border px-3 py-2">
            <Field label="Filter by user id" htmlFor="f-user">
              <TextInput
                id="f-user"
                type="number"
                className="num w-36"
                value={userIdFilter}
                onChange={(event) => setUserIdFilter(event.target.value)}
              />
            </Field>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => setAppliedFilter(userIdFilter.trim())}
            >
              Apply
            </Button>
            {appliedFilter && (
              <Button
                variant="ghost"
                size="sm"
                onClick={() => {
                  setUserIdFilter("");
                  setAppliedFilter("");
                }}
              >
                Clear
              </Button>
            )}
          </div>

          {subs.loading ? (
            <div className="p-4"><LoadingRows rows={4} /></div>
          ) : subs.error ? (
            <div className="p-4"><ErrorState error={subs.error} onRetry={subs.reload} /></div>
          ) : rows.length === 0 ? (
            <div className="p-4">
              <EmptyState
                title="No subscriptions"
                hint="Assign a plan using the form on the left."
              />
            </div>
          ) : (
            <Table caption="Subscriptions">
              <thead>
                <tr>
                  <Th>User</Th>
                  <Th>Plan</Th>
                  <Th>Status</Th>
                  <Th>Expires</Th>
                  <Th>Access</Th>
                  <Th align="right">Actions</Th>
                </tr>
              </thead>
              <tbody>
                {rows.map((subscription) => (
                  <tr key={subscription.id}>
                    <Td>
                      <div className="text-text">{subscription.user_email}</div>
                      <div className="num text-[11px] text-subtle">#{subscription.user_id}</div>
                    </Td>
                    <Td className="text-muted">{subscription.plan.name}</Td>
                    <Td><StatusChip status={subscription.status} /></Td>
                    <Td className="text-xs text-muted" title={formatDateTime(subscription.expires_at)}>
                      {formatDate(subscription.expires_at)}
                    </Td>
                    <Td>
                      <div className="flex flex-wrap gap-1">
                        {subscription.entitlements.length === 0
                          ? "—"
                          : subscription.entitlements.map((entitlement) => (
                              <StatusChip
                                key={entitlement.id}
                                status={entitlement.status}
                                label={entitlement.strategy.slug}
                              />
                            ))}
                      </div>
                    </Td>
                    <Td align="right">
                      <div className="flex flex-nowrap justify-end gap-1">
                        {subscription.status !== "ACTIVE" &&
                          subscription.status !== "CANCELLED" && (
                            <Button
                              variant="secondary"
                              size="sm"
                              onClick={() => void runAction(subscription.id, "activate")}
                            >
                              Activate
                            </Button>
                          )}
                        {subscription.status === "ACTIVE" && (
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => void runAction(subscription.id, "suspend")}
                          >
                            Suspend
                          </Button>
                        )}
                        {subscription.status !== "CANCELLED" &&
                          subscription.status !== "EXPIRED" && (
                            <Button
                              variant="secondary"
                              size="sm"
                              onClick={() => void runAction(subscription.id, "renew")}
                            >
                              Renew 30d
                            </Button>
                          )}
                        {subscription.status !== "CANCELLED" && (
                          <Button
                            variant="danger"
                            size="sm"
                            onClick={() =>
                              setPendingCancel({
                                id: subscription.id,
                                label: `${subscription.plan.name} for ${subscription.user_email}`,
                              })
                            }
                          >
                            Cancel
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

      {pendingCancel && (
        <ConfirmDialog
          open
          title="Cancel subscription"
          message={`Cancelling ${pendingCancel.label} revokes its strategy entitlements immediately. This cannot be reversed by re-activating the same record.`}
          confirmLabel="Cancel subscription"
          destructive
          onConfirm={() => void runAction(pendingCancel.id, "cancel")}
          onCancel={() => setPendingCancel(null)}
        />
      )}
    </div>
  );
}
