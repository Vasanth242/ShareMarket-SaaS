import type { ReactNode } from "react";
import { cn } from "./primitives";

/* --------------------------------------------------------------------- panel */

export function Panel({
  children,
  className,
  title,
  subtitle,
  actions,
  flush = false,
}: {
  children: ReactNode;
  className?: string;
  title?: ReactNode;
  subtitle?: ReactNode;
  actions?: ReactNode;
  flush?: boolean;
}) {
  return (
    <section
      className={cn(
        "overflow-hidden rounded-2xl border border-border bg-surface shadow-sm",
        className
      )}
    >
      {(title || actions) && (
        <header className="flex items-start justify-between gap-3 px-5 pb-1 pt-5">
          <div className="min-w-0">
            {title && (
              <h2 className="truncate text-sm font-semibold text-text">{title}</h2>
            )}
            {subtitle && <p className="mt-0.5 text-xs text-muted">{subtitle}</p>}
          </div>
          {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
        </header>
      )}
      <div className={flush ? "" : "p-5"}>{children}</div>
    </section>
  );
}

/* --------------------------------------------------------------- page header */

export function PageHeader({
  title,
  subtitle,
  actions,
  meta,
}: {
  title: string;
  subtitle?: string;
  actions?: ReactNode;
  meta?: ReactNode;
}) {
  return (
    <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
      <div className="min-w-0">
        <h1 className="text-xl font-semibold tracking-tight text-text">{title}</h1>
        {subtitle && <p className="mt-1 max-w-2xl text-sm text-muted">{subtitle}</p>}
        {meta && <div className="mt-2 flex flex-wrap items-center gap-2">{meta}</div>}
      </div>
      {actions && <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function Section({
  title,
  description,
  actions,
  children,
  className,
}: {
  title: string;
  description?: string;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={cn("space-y-3", className)}>
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold text-text">{title}</h2>
          {description && <p className="text-xs text-muted">{description}</p>}
        </div>
        {actions}
      </div>
      {children}
    </section>
  );
}

export function Toolbar({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <div className={cn("flex flex-wrap items-center gap-2", className)}>{children}</div>
  );
}

/* -------------------------------------------------------------- metric cards */

export function MetricCard({
  label,
  value,
  hint,
  tone = "neutral",
  icon,
  footer,
}: {
  label: string;
  value: ReactNode;
  hint?: string;
  tone?: "neutral" | "profit" | "loss" | "warn" | "info";
  icon?: ReactNode;
  footer?: ReactNode;
}) {
  const valueTone =
    tone === "profit"
      ? "text-profit"
      : tone === "loss"
      ? "text-loss"
      : tone === "warn"
      ? "text-warn"
      : tone === "info"
      ? "text-info"
      : "text-text";
  return (
    <div className="rounded-2xl border border-border bg-surface p-5 shadow-sm">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-medium text-muted">{label}</span>
        {icon && <span className="text-subtle">{icon}</span>}
      </div>
      <div className={cn("num mt-2 text-2xl font-semibold leading-tight tracking-tight", valueTone)}>
        {value}
      </div>
      {hint && <div className="mt-1 text-xs text-subtle">{hint}</div>}
      {footer && <div className="mt-3 border-t border-border pt-2">{footer}</div>}
    </div>
  );
}

/** Backwards-compatible alias used by existing pages. */
export function MetricTile({
  label,
  value,
  sub,
}: {
  label: string;
  value: string;
  sub?: string;
}) {
  return <MetricCard label={label} value={value} hint={sub} />;
}

export function StatDelta({ value, suffix }: { value: number; suffix?: string }) {
  const positive = value > 0;
  const negative = value < 0;
  return (
    <span
      className={cn(
        "num text-xs font-medium",
        positive && "text-profit",
        negative && "text-loss",
        !positive && !negative && "text-muted"
      )}
    >
      {positive ? "+" : ""}
      {value.toLocaleString(undefined, { maximumFractionDigits: 2 })}
      {suffix}
    </span>
  );
}
