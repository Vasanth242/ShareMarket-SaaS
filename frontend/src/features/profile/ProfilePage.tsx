import { useCallback, useState } from "react";
import {
  Banner,
  Button,
  ErrorState,
  Field,
  LoadingRows,
  PageHeader,
  Panel,
  TextInput,
  Badge,
} from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { useToast } from "../../components/ui";
import { toUserMessage } from "../../api/errors";
import { fetchProfile, updateProfile } from "../../services/auth";
import { ThemeSwitcher } from "../../theme/ThemeSwitcher";
import { useTheme } from "../../theme/ThemeProvider";
import { formatDateTime } from "../../lib/format";

export function ProfilePage() {
  const profile = useAsync(useCallback(() => fetchProfile(), []));
  const toast = useToast();
  const { mode } = useTheme();

  const [displayName, setDisplayName] = useState<string | null>(null);
  const [timezone, setTimezone] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const currentName = displayName ?? profile.data?.display_name ?? "";
  const currentTimezone = timezone ?? profile.data?.timezone ?? "";

  async function onSave(event: React.FormEvent) {
    event.preventDefault();
    setSaving(true);
    try {
      await updateProfile({ display_name: currentName, timezone: currentTimezone });
      toast.success("Profile saved.");
      await profile.reload();
      setDisplayName(null);
      setTimezone(null);
    } catch (err) {
      toast.error(toUserMessage(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div>
      <PageHeader
        title="Profile"
        subtitle="Your identity and workspace preferences."
      />

      <div className="grid items-start gap-4 lg:grid-cols-3">
        <Panel title="Identity" className="lg:col-span-2">
          {profile.loading ? (
            <LoadingRows rows={3} />
          ) : profile.error ? (
            <ErrorState error={profile.error} onRetry={profile.reload} />
          ) : (
            <form onSubmit={onSave} className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <Field label="Email" htmlFor="profile-email" hint="Login identifier (read-only)">
                  <TextInput
                    id="profile-email"
                    value={profile.data?.email ?? ""}
                    readOnly
                    disabled
                  />
                </Field>
                <Field label="Display name" htmlFor="profile-name">
                  <TextInput
                    id="profile-name"
                    value={currentName}
                    onChange={(event) => setDisplayName(event.target.value)}
                  />
                </Field>
                <Field label="Timezone" htmlFor="profile-tz" hint="e.g. Asia/Kolkata or UTC">
                  <TextInput
                    id="profile-tz"
                    value={currentTimezone}
                    onChange={(event) => setTimezone(event.target.value)}
                  />
                </Field>
              </div>
              <div className="flex items-center gap-2">
                <Button variant="primary" type="submit" disabled={saving}>
                  {saving ? "Saving…" : "Save changes"}
                </Button>
                <span className="text-xs text-subtle">
                  Updated {formatDateTime(profile.data?.updated_at)}
                </span>
              </div>
            </form>
          )}
        </Panel>

        <div className="space-y-4">
          <Panel title="Appearance">
            <p className="text-xs text-muted">
              Choose a theme. “System” follows your operating system and updates automatically.
            </p>
            <div className="mt-3">
              <ThemeSwitcher />
            </div>
            <p className="mt-2 text-xs text-subtle">
              Current: <span className="text-text">{mode}</span>. Saved on this device.
            </p>
          </Panel>

          <Panel title="Account">
            <dl className="space-y-2 text-sm">
              <div className="flex items-center justify-between gap-3">
                <dt className="text-muted">Execution</dt>
                <dd>
                  <Badge tone="info" dot={false}>
                    Paper default
                  </Badge>
                </dd>
              </div>
              <div className="flex items-center justify-between gap-3">
                <dt className="text-muted">Live trading</dt>
                <dd>
                  <Badge tone="neutral" dot={false}>
                    Not enabled here
                  </Badge>
                </dd>
              </div>
            </dl>
            <p className="mt-3 text-xs text-subtle">
              Live execution for ST Daily Touch runs in its external service and is never triggered
              from this application.
            </p>
          </Panel>
        </div>
      </div>
    </div>
  );
}
