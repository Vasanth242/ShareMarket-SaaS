import type { ReactNode } from "react";

export function cn(...parts: Array<string | false | null | undefined>): string {
  return parts.filter(Boolean).join(" ");
}

/* ------------------------------------------------------------------ buttons */

type ButtonVariant = "primary" | "secondary" | "ghost" | "danger" | "subtle";

const BUTTON_VARIANTS: Record<ButtonVariant, string> = {
  primary:
    "bg-action text-actiontext hover:bg-actionhover border border-transparent font-medium shadow-xs",
  secondary:
    "bg-surface text-text border border-border hover:border-borderstrong hover:bg-surface2",
  subtle: "bg-surface2 text-text border border-transparent hover:bg-surface3",
  ghost: "text-muted hover:text-text hover:bg-surface2 border border-transparent",
  danger: "bg-transparent text-loss border border-loss hover:bg-losssoft",
};

export function Button({
  children,
  variant = "secondary",
  className,
  onClick,
  disabled,
  type = "button",
  size = "md",
  title,
  ariaLabel,
}: {
  children: ReactNode;
  variant?: ButtonVariant;
  className?: string;
  onClick?: () => void;
  disabled?: boolean;
  type?: "button" | "submit";
  size?: "sm" | "md";
  title?: string;
  ariaLabel?: string;
}) {
  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      title={title}
      aria-label={ariaLabel}
      className={cn(
        "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-md transition-colors",
        "disabled:cursor-not-allowed disabled:opacity-50",
        size === "sm" ? "min-h-8 px-2.5 text-xs" : "min-h-9 px-3 text-sm",
        BUTTON_VARIANTS[variant],
        className
      )}
    >
      {children}
    </button>
  );
}

export function IconButton({
  label,
  onClick,
  children,
  className,
  disabled,
}: {
  label: string;
  onClick?: () => void;
  children: ReactNode;
  className?: string;
  disabled?: boolean;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      aria-label={label}
      title={label}
      className={cn(
        "inline-grid h-9 w-9 place-items-center rounded-md border border-transparent",
        "text-muted transition-colors hover:bg-surface2 hover:text-text",
        "disabled:cursor-not-allowed disabled:opacity-50",
        className
      )}
    >
      {children}
    </button>
  );
}

/* -------------------------------------------------------------------- badges */

type Tone = "profit" | "loss" | "warn" | "info" | "neutral" | "accent";

const TONE_STYLES: Record<Tone, string> = {
  profit: "text-profit bg-profitsoft border-profit",
  loss: "text-loss bg-losssoft border-loss",
  warn: "text-warn bg-warnsoft border-warn",
  info: "text-info bg-infosoft border-info",
  neutral: "text-muted bg-neutralsoft border-border",
  accent: "text-accent bg-accentsoft border-accent",
};

export function Badge({
  tone = "neutral",
  children,
  className,
  dot = true,
}: {
  tone?: Tone;
  children: ReactNode;
  className?: string;
  dot?: boolean;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 whitespace-nowrap rounded border px-2 py-0.5 text-xs font-medium",
        TONE_STYLES[tone],
        className
      )}
    >
      {dot && <span aria-hidden className="text-[0.6em] leading-none">●</span>}
      {children}
    </span>
  );
}

const STATUS_TONES: Record<string, Tone> = {
  OK: "profit",
  ACTIVE: "profit",
  RUNNING: "profit",
  CONNECTED: "profit",
  COMPLETE: "profit",
  SUCCESS: "profit",
  VERIFIED: "profit",
  CLEAR: "profit",
  WARN: "warn",
  DEGRADED: "warn",
  PENDING: "warn",
  DELAYED: "warn",
  STALE: "warn",
  INFO: "info",
  RESERVED: "info",
  ENTRY_UNCERTAIN: "warn",
  UNKNOWN: "neutral",
  NOT_INITIALIZED: "neutral",
  ERROR: "loss",
  FAIL: "loss",
  FAILED: "loss",
  REJECTED: "loss",
  UNPROTECTED: "loss",
  BREACHED: "loss",
  DISABLED: "neutral",
  STOPPED: "neutral",
  CLOSED: "neutral",
  EXPIRED: "neutral",
  REVOKED: "loss",
};

function toneFor(status: string): Tone {
  return STATUS_TONES[String(status).toUpperCase()] ?? "neutral";
}

function humanize(value: string): string {
  const upper = value.toUpperCase();
  if (upper === "OK" || upper === "LIVE" || upper === "PAPER") return upper;
  return value
    .replace(/_/g, " ")
    .toLowerCase()
    .replace(/\b[a-z]/g, (letter) => letter.toUpperCase());
}

export function StatusChip({ status, label }: { status: string; label?: string }) {
  return <Badge tone={toneFor(status)}>{label ?? humanize(status)}</Badge>;
}

/** Execution-mode marker. LIVE is deliberately the only red, filled badge. */
export function ModeBadge({ mode }: { mode: "PAPER" | "LIVE" }) {
  if (mode === "LIVE") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded border border-loss bg-loss px-2 py-0.5 text-xs font-bold uppercase tracking-wide text-inverse">
        <span aria-hidden className="h-1.5 w-1.5 rounded-full bg-inverse" />
        LIVE
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 rounded border border-info bg-infosoft px-2 py-0.5 text-xs font-semibold uppercase tracking-wide text-info">
      <span aria-hidden className="h-1.5 w-1.5 rounded-full bg-info" />
      PAPER
    </span>
  );
}

export function Divider({ className }: { className?: string }) {
  return <hr className={cn("border-0 border-t border-border", className)} />;
}
