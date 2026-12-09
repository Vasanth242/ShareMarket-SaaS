import { Link } from "react-router-dom";
import { Button, EmptyState, PageHeader, Panel } from "../../components/ui";

/**
 * Honest placeholder for a route that exists in navigation but has no page yet.
 * It never simulates data or implies functionality that is not implemented.
 */
export function PlannedPage({
  title,
  description,
  alternative,
}: {
  title: string;
  description: string;
  alternative?: { label: string; to: string };
}) {
  return (
    <div>
      <PageHeader title={title} subtitle="Not implemented in this release." />
      <Panel>
        <EmptyState
          title={`${title} is not available yet`}
          hint={description}
          action={
            alternative ? (
              <Link to={alternative.to}>
                <Button variant="primary">{alternative.label}</Button>
              </Link>
            ) : null
          }
        />
      </Panel>
    </div>
  );
}
