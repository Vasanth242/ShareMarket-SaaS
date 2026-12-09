import { useState } from "react";
import {
  Badge,
  Banner,
  Button,
  Field,
  PageHeader,
  Panel,
  StatusChip,
  TextInput,
} from "../../components/ui";
import { useToast } from "../../components/ui";
import { useAuth } from "../../auth/AuthContext";
import { toUserMessage } from "../../api/errors";
import { changePassword } from "../../services/auth";

export function SecurityPage() {
  const { user } = useAuth();
  const toast = useToast();
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    if (newPassword !== confirm) {
      setError("New passwords do not match.");
      return;
    }
    setSaving(true);
    try {
      await changePassword(currentPassword, newPassword);
      setCurrentPassword("");
      setNewPassword("");
      setConfirm("");
      toast.success("Password updated. Other sessions were signed out.");
    } catch (err) {
      setError(toUserMessage(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div>
      <PageHeader
        title="Security"
        subtitle="Authentication, sessions and account protection."
      />

      <div className="grid items-start gap-4 lg:grid-cols-2">
        <Panel title="Change password">
          <form onSubmit={onSubmit} className="space-y-3">
            {error && <Banner tone="error">{error}</Banner>}
            <Field label="Current password" htmlFor="cur" required>
              <TextInput
                id="cur"
                type="password"
                autoComplete="current-password"
                required
                value={currentPassword}
                onChange={(event) => setCurrentPassword(event.target.value)}
              />
            </Field>
            <Field
              label="New password"
              htmlFor="new"
              hint="At least 12 characters, not entirely numeric."
              required
            >
              <TextInput
                id="new"
                type="password"
                autoComplete="new-password"
                required
                value={newPassword}
                onChange={(event) => setNewPassword(event.target.value)}
              />
            </Field>
            <Field label="Confirm new password" htmlFor="confirm" required>
              <TextInput
                id="confirm"
                type="password"
                autoComplete="new-password"
                required
                value={confirm}
                onChange={(event) => setConfirm(event.target.value)}
              />
            </Field>
            <Button variant="primary" type="submit" disabled={saving}>
              {saving ? "Updating…" : "Update password"}
            </Button>
            <p className="text-xs text-subtle">
              Changing your password revokes all refresh tokens. Active access tokens expire within
              15 minutes.
            </p>
          </form>
        </Panel>

        <div className="space-y-4">
          <Panel title="Session">
            <dl className="space-y-2 text-sm">
              <div className="flex items-center justify-between gap-3">
                <dt className="text-muted">Email</dt>
                <dd className="truncate text-text">{user?.email ?? "—"}</dd>
              </div>
              <div className="flex items-center justify-between gap-3">
                <dt className="text-muted">Roles</dt>
                <dd className="flex flex-wrap justify-end gap-1">
                  {(user?.roles ?? []).length > 0 ? (
                    user?.roles.map((role) => (
                      <Badge key={role} tone="neutral" dot={false}>
                        {role}
                      </Badge>
                    ))
                  ) : user?.is_superuser ? (
                    <Badge tone="accent" dot={false}>
                      Superuser
                    </Badge>
                  ) : (
                    "—"
                  )}
                </dd>
              </div>
              <div className="flex items-center justify-between gap-3">
                <dt className="text-muted">Access token</dt>
                <dd className="text-text">In memory</dd>
              </div>
              <div className="flex items-center justify-between gap-3">
                <dt className="text-muted">Refresh token</dt>
                <dd className="text-text">httpOnly cookie</dd>
              </div>
            </dl>
          </Panel>

          <Panel title="Multi-factor authentication">
            <Banner tone="neutral">
              MFA is an extension point and is not enabled in this release.
            </Banner>
            <div className="mt-3 flex items-center justify-between rounded-md border border-border px-3 py-2">
              <div>
                <div className="text-sm text-text">Authenticator app</div>
                <div className="text-xs text-subtle">Not configured</div>
              </div>
              <StatusChip status="DISABLED" label="Not enabled" />
            </div>
          </Panel>
        </div>
      </div>
    </div>
  );
}
