import { useCallback } from "react";
import {
  Badge,
  Banner,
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
import {
  listMyEntitlements,
  listMySubscriptions,
  listPlans,
} from "../../services/subscriptions";
import { formatDate, formatMoney } from "../../lib/format";

export function SubscriptionsPage() {
  const plans = useAsync(useCallback(() => listPlans(), []));
  const subs = useAsync(useCallback(() => listMySubscriptions(), []));
  const entitlements = useAsync(useCallback(() => listMyEntitlements(), []));

  const loading = plans.loading || subs.loading || entitlements.loading;
  const error = plans.error || subs.error || entitlements.error;

  return (
    <div>
      <PageHeader
        title="Subscriptions"
        subtitle="Your plan, its validity window and the strategies it unlocks."
        meta={
          <Badge tone="neutral" dot={false}>
            No payment gateway integrated
          </Badge>
        }
      />

      <Banner tone="info">
        Plans are assigned and activated by an administrator in this release. Validity is computed
        from the effective dates, so access expires correctly even without a background job.
      </Banner>

      {loading ? (
        <div className="mt-4"><LoadingRows rows={4} /></div>
      ) : error ? (
        <div className="mt-4">
          <ErrorState
            error={error}
            onRetry={() => {
              void plans.reload();
              void subs.reload();
              void entitlements.reload();
            }}
          />
        </div>
      ) : (
        <>
          <div className="mt-4">
            <Panel title="My subscriptions" flush>
              {(subs.data ?? []).length === 0 ? (
                <div className="p-4">
                  <EmptyState
                    title="No subscriptions"
                    hint="An administrator can assign a plan to your account."
                  />
                </div>
              ) : (
                <Table caption="My subscriptions">
                  <thead>
                    <tr>
                      <Th>Plan</Th>
                      <Th>Status</Th>
                      <Th>Starts</Th>
                      <Th>Expires</Th>
                      <Th>Strategy access</Th>
                    </tr>
                  </thead>
                  <tbody>
                    {(subs.data ?? []).map((subscription) => (
                      <tr key={subscription.id}>
                        <Td>
                          <div className="text-text">{subscription.plan.name}</div>
                          <div className="text-[11px] text-subtle">{subscription.plan.slug}</div>
                        </Td>
                        <Td><StatusChip status={subscription.status} /></Td>
                        <Td className="text-xs text-muted">{formatDate(subscription.start_at)}</Td>
                        <Td className="text-xs text-muted">{formatDate(subscription.expires_at)}</Td>
                        <Td>
                          <div className="flex flex-wrap gap-1">
                            {subscription.entitlements.length === 0
                              ? "—"
                              : subscription.entitlements.map((entitlement) => (
                                  <StatusChip
                                    key={entitlement.id}
                                    status={entitlement.status}
                                    label={entitlement.strategy.name}
                                  />
                                ))}
                          </div>
                        </Td>
                      </tr>
                    ))}
                  </tbody>
                </Table>
              )}
            </Panel>
          </div>

          <div className="mt-4">
            <Panel title="Strategy entitlements" flush>
              {(entitlements.data ?? []).length === 0 ? (
                <div className="p-4">
                  <EmptyState
                    title="No strategy access"
                    hint="Access is granted through an active subscription."
                  />
                </div>
              ) : (
                <Table caption="Entitlements">
                  <thead>
                    <tr>
                      <Th>Strategy</Th>
                      <Th>Status</Th>
                      <Th>Effective from</Th>
                      <Th>Effective until</Th>
                    </tr>
                  </thead>
                  <tbody>
                    {(entitlements.data ?? []).map((entitlement) => (
                      <tr key={entitlement.id}>
                        <Td>
                          <div className="text-text">{entitlement.strategy.name}</div>
                          <div className="text-[11px] text-subtle">
                            {entitlement.strategy.slug}
                          </div>
                        </Td>
                        <Td><StatusChip status={entitlement.status} /></Td>
                        <Td className="text-xs text-muted">{formatDate(entitlement.effective_from)}</Td>
                        <Td className="text-xs text-muted">{formatDate(entitlement.effective_until)}</Td>
                      </tr>
                    ))}
                  </tbody>
                </Table>
              )}
            </Panel>
          </div>

          <div className="mt-4">
            <Panel title="Available plans">
              {(plans.data ?? []).length === 0 ? (
                <EmptyState
                  title="No plans configured"
                  hint="Plans have not been created yet."
                />
              ) : (
                <ul className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
                  {(plans.data ?? []).map((plan) => (
                    <li
                      key={plan.id}
                      className="flex flex-col rounded-lg border border-border p-4 transition-colors hover:border-borderstrong"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <h3 className="text-sm font-semibold text-text">{plan.name}</h3>
                        <Badge tone="neutral" dot={false}>
                          {plan.duration_days} days
                        </Badge>
                      </div>
                      <div className="num mt-2 text-xl font-semibold text-text">
                        {formatMoney(plan.price, plan.currency)}
                      </div>
                      {plan.description && (
                        <p className="mt-1 text-xs text-muted">{plan.description}</p>
                      )}
                      <div className="mt-3 flex flex-wrap gap-1">
                        {plan.strategies.length === 0 ? (
                          <span className="text-xs text-subtle">No strategies included</span>
                        ) : (
                          plan.strategies.map((strategy) => (
                            <Badge key={strategy.slug} tone="accent" dot={false}>
                              {strategy.name}
                            </Badge>
                          ))
                        )}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </Panel>
          </div>
        </>
      )}
    </div>
  );
}
