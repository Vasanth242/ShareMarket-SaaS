import type { ReactNode } from "react";

export function cn(...parts: Array<string | false | null | undefined>): string {
  return parts.filter(Boolean).join(" ");
}

export function Panel({
  children,
  className,
  title,
  actions,
}: {
  children: ReactNode;
  className?: string;
  title?: ReactNode;
  actions?: ReactNode;
}) {
  return (
    <section
      className={cn(
        "rounded-lg border border-border bg-surface",
        className
      )}
    >
      {(title || actions) && (
        <header className="flex items-center justify-between gap-3 border-b border-border px-4 py-3">
          <h2 className="text-sm font-semibold tracking-wide text-text">{title}</h2>
          {actions}
        </header>
      )}
      <div className="p-4">{children}</div>
    </section>
  );
}

export function PageHeader({
  title,
  subtitle,
  actions,
}: {
  title: string;
  subtitle?: string;
  actions?: ReactNode;
}) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-text">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-muted">{subtitle}</p>}
      </div>
      {actions && <div className="flex items-center gap-2">{actions}</div>}
    </div>
  );
}

export function Button({
  children,
  variant = "secondary",
  className,
  onClick,
  disabled,
  type = "button",
}: {
  children: ReactNode;
  variant?: "primary" | "secondary" | "ghost" | "danger";
  className?: string;
  onClick?: () => void;
  disabled?: boolean;
  type?: "button" | "submit";
}) {
  const variants: Record<string, string> = {
    primary:
      "bg-accent text-[oklch(0.18_0.02_250)] hover:bg-accentstrong font-semibold",
    secondary:
      "bg-surface2 text-text border border-border hover:border-accent",
    ghost: "text-muted hover:text-text",
    danger: "bg-transparent text-loss border border-loss hover:bg-loss/10",
  };
  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      className={cn(
        "inline-flex min-h-[36px] items-center justify-center gap-2 rounded px-3 py-1.5 text-sm transition-colors disabled:cursor-not-allowed disabled:opacity-50",
        variants[variant],
        className
      )}
    >
      {children}
    </button>
  );
}

const STATUS_STYLES: Record<string, string> = {
  RUNNING: "text-profit border-profit/40 bg-profit/10",
  ACTIVE: "text-profit border-profit/40 bg-profit/10",
  CONNECTED: "text-profit border-profit/40 bg-profit/10",
  VALID: "text-profit border-profit/40 bg-profit/10",
  FILLED: "text-profit border-profit/40 bg-profit/10",
  OK: "text-profit border-profit/40 bg-profit/10",
  SUCCESS: "text-profit border-profit/40 bg-profit/10",
  GRANTED: "text-profit border-profit/40 bg-profit/10",
  PAUSED: "text-warn border-warn/40 bg-warn/10",
  WARN: "text-warn border-warn/40 bg-warn/10",
  PENDING: "text-warn border-warn/40 bg-warn/10",
  PARTIAL: "text-warn border-warn/40 bg-warn/10",
  PARTIALLY_FILLED: "text-warn border-warn/40 bg-warn/10",
  ACKED: "text-info border-info/40 bg-info/10",
  INFO: "text-info border-info/40 bg-info/10",
  OPEN: "text-info border-info/40 bg-info/10",
  STOPPED: "text-muted border-border bg-surface2",
  DISCONNECTED: "text-muted border-border bg-surface2",
  NONE: "text-muted border-border bg-surface2",
  CANCELLED: "text-muted border-border bg-surface2",
  FAIL: "text-loss border-loss/40 bg-loss/10",
  FAILED: "text-loss border-loss/40 bg-loss/10",
  ERROR: "text-loss border-loss/40 bg-loss/10",
  REJECTED: "text-loss border-loss/40 bg-loss/10",
  SUSPENDED: "text-loss border-loss/40 bg-loss/10",
  EXPIRED: "text-loss border-loss/40 bg-loss/10",
  REAUTH_REQUIRED: "text-warn border-warn/40 bg-warn/10",
  DEGRADED: "text-warn border-warn/40 bg-warn/10",
};

export function StatusChip({ status, label }: { status: string; label?: string }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded border px-2 py-0.5 text-xs font-medium",
        STATUS_STYLES[status] ?? "text-muted border-border bg-surface2"
      )}
    >
      <span aria-hidden className="text-[0.7em]">●</span>
      {label ?? status.replace(/_/g, " ")}
    </span>
  );
}

export function ModeBadge({ mode }: { mode: "PAPER" | "LIVE" }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded border px-2 py-0.5 text-xs font-semibold",
        mode === "LIVE"
          ? "border-loss/50 bg-loss/15 text-loss"
          : "border-info/40 bg-info/10 text-info"
      )}
    >
      {mode === "LIVE" ? "LIVE" : "PAPER"}
    </span>
  );
}

export function StatusDot({ health }: { health: "OK" | "WARN" | "FAIL" }) {
  const color =
    health === "OK" ? "bg-profit" : health === "WARN" ? "bg-warn" : "bg-loss";
  return (
    <span className="inline-flex items-center gap-1.5 text-xs text-muted">
      <span className={cn("h-2 w-2 rounded-full", color)} aria-hidden />
      {health}
    </span>
  );
}

export function MetricTile({
  label,
  value,
  delta,
  sub,
}: {
  label: string;
  value: string;
  delta?: number;
  sub?: string;
}) {
  return (
    <div className="rounded-lg border border-border bg-surface px-4 py-3">
      <div className="text-xs uppercase tracking-wide text-muted">{label}</div>
      <div className="num mt-1 text-xl font-semibold text-text">{value}</div>
      <div className="mt-1 flex items-center gap-2 text-xs">
        {typeof delta === "number" && (
          <span className={cn("num", delta >= 0 ? "text-profit" : "text-loss")}>
            {delta >= 0 ? "▲" : "▼"} {Math.abs(delta)}%
          </span>
        )}
        {sub && <span className="text-muted">{sub}</span>}
      </div>
    </div>
  );
}

export function PnlCell({ value, suffix = "" }: { value: number; suffix?: string }) {
  const positive = value >= 0;
  return (
    <span className={cn("num font-medium", positive ? "text-profit" : "text-loss")}>
      {positive ? "+" : "−"}₹{Math.abs(value).toLocaleString("en-IN")}
      {suffix}
    </span>
  );
}

export function Table({
  children,
  caption,
}: {
  children: ReactNode;
  caption?: string;
}) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse text-sm">
        {caption && <caption className="sr-only">{caption}</caption>}
        {children}
      </table>
    </div>
  );
}

export function Th({
  children,
  align = "left",
}: {
  children: ReactNode;
  align?: "left" | "right" | "center";
}) {
  return (
    <th
      scope="col"
      className={cn(
        "border-b border-border px-3 py-2 text-xs font-semibold uppercase tracking-wide text-muted",
        align === "right" && "text-right",
        align === "center" && "text-center",
        align === "left" && "text-left"
      )}
    >
      {children}
    </th>
  );
}

export function Td({
  children,
  align = "left",
  className,
}: {
  children: ReactNode;
  align?: "left" | "right" | "center";
  className?: string;
}) {
  return (
    <td
      className={cn(
        "border-b border-border/60 px-3 py-2 text-text",
        align === "right" && "text-right",
        align === "center" && "text-center",
        className
      )}
    >
      {children}
    </td>
  );
}

export function Banner({
  tone = "info",
  children,
}: {
  tone?: "info" | "warn" | "error" | "success";
  children: ReactNode;
}) {
  const tones: Record<string, string> = {
    info: "border-info/40 bg-info/10 text-info",
    warn: "border-warn/40 bg-warn/10 text-warn",
    error: "border-loss/40 bg-loss/10 text-loss",
    success: "border-profit/40 bg-profit/10 text-profit",
  };
  return (
    <div className={cn("rounded border px-3 py-2 text-sm", tones[tone])}>
      {children}
    </div>
  );
}

export function EmptyState({
  title,
  hint,
  action,
}: {
  title: string;
  hint?: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 rounded border border-dashed border-border px-6 py-12 text-center">
      <p className="text-sm font-medium text-text">{title}</p>
      {hint && <p className="max-w-md text-xs text-muted">{hint}</p>}
      {action}
    </div>
  );
}

export function Field({
  label,
  hint,
  error,
  children,
  htmlFor,
}: {
  label: string;
  hint?: string;
  error?: string;
  children: ReactNode;
  htmlFor?: string;
}) {
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={htmlFor} className="text-xs font-medium text-muted">
        {label}
      </label>
      {children}
      {hint && !error && <p className="text-xs text-muted">{hint}</p>}
      {error && (
        <p className="text-xs text-loss" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}

const inputBase =
  "w-full rounded border border-border bg-bg px-3 py-2 text-sm text-text placeholder:text-muted focus-visible:border-accent";

export function TextInput(props: React.InputHTMLAttributes<HTMLInputElement>) {
  return <input {...props} className={cn(inputBase, props.className)} />;
}

export function Select(props: React.SelectHTMLAttributes<HTMLSelectElement>) {
  return <select {...props} className={cn(inputBase, props.className)} />;
}

export function Toggle({
  checked,
  onChange,
  label,
}: {
  checked: boolean;
  onChange?: () => void;
  label: string;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      onClick={onChange}
      className={cn(
        "relative inline-flex h-6 w-11 items-center rounded-full border transition-colors",
        checked ? "border-accent bg-accent/30" : "border-border bg-surface2"
      )}
    >
      <span
        className={cn(
          "absolute h-4 w-4 rounded-full transition-transform",
          checked ? "translate-x-6 bg-accent" : "translate-x-1 bg-muted"
        )}
      />
    </button>
  );
}

export function RiskMeter({ pct }: { pct: number }) {
  const tone = pct >= 80 ? "bg-loss" : pct >= 55 ? "bg-warn" : "bg-profit";
  return (
    <div>
      <div className="mb-1 flex justify-between text-xs text-muted">
        <span>Risk utilisation</span>
        <span className="num">{pct}%</span>
      </div>
      <div className="h-2 w-full rounded-full bg-surface2" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
        <div className={cn("h-2 rounded-full", tone)} style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}
