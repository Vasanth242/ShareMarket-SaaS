/* Formatting helpers. Every function is null-safe: missing data renders an
   em dash, never a fabricated zero. */

export const PLACEHOLDER = "—";

function toNumber(value: string | number | null | undefined): number | null {
  if (value === null || value === undefined || value === "") return null;
  const parsed = typeof value === "number" ? value : Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

export function formatNumber(value: string | number | null | undefined, digits = 2): string {
  const parsed = toNumber(value);
  if (parsed === null) return PLACEHOLDER;
  return parsed.toLocaleString(undefined, {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

export function formatQuantity(value: string | number | null | undefined): string {
  const parsed = toNumber(value);
  if (parsed === null) return PLACEHOLDER;
  return parsed.toLocaleString(undefined, { maximumFractionDigits: 4 });
}

export function formatMoney(
  value: string | number | null | undefined,
  currency = "INR"
): string {
  const parsed = toNumber(value);
  if (parsed === null) return PLACEHOLDER;
  try {
    return parsed.toLocaleString(undefined, {
      style: "currency",
      currency,
      maximumFractionDigits: 2,
    });
  } catch {
    return `${currency} ${formatNumber(parsed)}`;
  }
}

/** Signed P&L: explicit + or − so direction never depends on colour alone. */
export function formatSigned(value: string | number | null | undefined, digits = 2): string {
  const parsed = toNumber(value);
  if (parsed === null) return PLACEHOLDER;
  const formatted = parsed.toLocaleString(undefined, {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
  return parsed > 0 ? `+${formatted}` : formatted;
}

export function pnlTone(value: string | number | null | undefined): "profit" | "loss" | "neutral" {
  const parsed = toNumber(value);
  if (parsed === null || parsed === 0) return "neutral";
  return parsed > 0 ? "profit" : "loss";
}

export function formatPercent(value: string | number | null | undefined, digits = 2): string {
  const parsed = toNumber(value);
  if (parsed === null) return PLACEHOLDER;
  return `${parsed.toFixed(digits)}%`;
}

/** Timestamps arrive as UTC ISO strings and are shown in IST. */
export function formatDateTime(value: string | null | undefined): string {
  if (!value) return PLACEHOLDER;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return PLACEHOLDER;
  return new Intl.DateTimeFormat("en-IN", {
    timeZone: "Asia/Kolkata",
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return PLACEHOLDER;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return PLACEHOLDER;
  return new Intl.DateTimeFormat("en-IN", {
    timeZone: "Asia/Kolkata",
    dateStyle: "medium",
  }).format(date);
}

export function relativeAge(value: string | null | undefined): string {
  if (!value) return PLACEHOLDER;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return PLACEHOLDER;
  const seconds = Math.max(0, Math.round((Date.now() - date.getTime()) / 1000));
  if (seconds < 60) return `${seconds}s ago`;
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`;
  if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`;
  return `${Math.floor(seconds / 86400)}d ago`;
}
