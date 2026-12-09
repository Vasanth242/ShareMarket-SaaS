import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { cn } from "./primitives";
import { Button } from "./primitives";

/* -------------------------------------------------------------------- alerts */

export function Banner({
  tone = "info",
  children,
  title,
  action,
}: {
  tone?: "info" | "warn" | "error" | "success" | "neutral";
  children: ReactNode;
  title?: string;
  action?: ReactNode;
}) {
  const tones: Record<string, string> = {
    info: "border-info bg-infosoft text-info",
    warn: "border-warn bg-warnsoft text-warn",
    error: "border-loss bg-losssoft text-loss",
    success: "border-profit bg-profitsoft text-profit",
    neutral: "border-border bg-surface2 text-muted",
  };
  return (
    <div className={cn("rounded-md border px-3 py-2 text-sm", tones[tone])} role="status">
      <div className="flex items-start justify-between gap-3">
        <div>
          {title && <p className="font-medium">{title}</p>}
          <div className={cn(title && "mt-0.5 text-xs opacity-90")}>{children}</div>
        </div>
        {action}
      </div>
    </div>
  );
}

/* -------------------------------------------------------------------- states */

export function EmptyState({
  title,
  hint,
  action,
  icon,
  compact = false,
}: {
  title: string;
  hint?: string;
  action?: ReactNode;
  icon?: ReactNode;
  compact?: boolean;
}) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center gap-1.5 rounded-lg border border-dashed border-border px-4 text-center",
        compact ? "py-6" : "py-12"
      )}
    >
      {icon && <div className="text-subtle">{icon}</div>}
      <p className="text-sm font-medium text-text">{title}</p>
      {hint && <p className="max-w-md text-xs text-muted">{hint}</p>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}

export function LoadingRows({ rows = 3 }: { rows?: number }) {
  return (
    <div className="space-y-2" role="status" aria-live="polite" aria-label="Loading">
      {Array.from({ length: rows }).map((_, index) => (
        <div key={index} className="h-9 w-full animate-pulse rounded bg-surface2" />
      ))}
      <span className="sr-only">Loading…</span>
    </div>
  );
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const message =
    error instanceof Error ? error.message : "Unexpected error. Please try again.";
  return (
    <div className="flex flex-col items-center gap-3 rounded-lg border border-loss bg-losssoft px-6 py-8 text-center">
      <p className="text-sm font-semibold text-loss">Something went wrong</p>
      <p className="max-w-md text-xs text-muted">{message}</p>
      {onRetry && (
        <Button variant="secondary" onClick={onRetry}>
          Retry
        </Button>
      )}
    </div>
  );
}

/* -------------------------------------------------------------------- toasts */

export type ToastTone = "success" | "error" | "info" | "warn";

interface Toast {
  id: number;
  tone: ToastTone;
  message: string;
}

interface ToastContextValue {
  push: (tone: ToastTone, message: string) => void;
  success: (message: string) => void;
  error: (message: string) => void;
}

const ToastContext = createContext<ToastContextValue | null>(null);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const counter = useRef(0);
  const timers = useRef<number[]>([]);

  const dismiss = useCallback((id: number) => {
    setToasts((current) => current.filter((toast) => toast.id !== id));
  }, []);

  const push = useCallback(
    (tone: ToastTone, message: string) => {
      counter.current += 1;
      const id = counter.current;
      setToasts((current) => [...current, { id, tone, message }].slice(-4));
      const timer = window.setTimeout(() => dismiss(id), 5000);
      timers.current.push(timer);
    },
    [dismiss]
  );

  useEffect(
    () => () => {
      timers.current.forEach((timer) => window.clearTimeout(timer));
    },
    []
  );

  const value = useMemo<ToastContextValue>(
    () => ({
      push,
      success: (message: string) => push("success", message),
      error: (message: string) => push("error", message),
    }),
    [push]
  );

  const tones: Record<ToastTone, string> = {
    success: "border-profit bg-surface text-text",
    error: "border-loss bg-surface text-text",
    info: "border-info bg-surface text-text",
    warn: "border-warn bg-surface text-text",
  };

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div
        className="pointer-events-none fixed bottom-4 right-4 z-50 flex w-[min(360px,calc(100vw-2rem))] flex-col gap-2"
        role="region"
        aria-label="Notifications"
      >
        {toasts.map((toast) => (
          <div
            key={toast.id}
            role="status"
            className={cn(
              "pointer-events-auto flex items-start gap-2 rounded-md border px-3 py-2 text-sm shadow-md",
              tones[toast.tone]
            )}
          >
            <span
              aria-hidden
              className={cn(
                "mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full",
                toast.tone === "success" && "bg-profit",
                toast.tone === "error" && "bg-loss",
                toast.tone === "warn" && "bg-warn",
                toast.tone === "info" && "bg-info"
              )}
            />
            <span className="flex-1 text-text">{toast.message}</span>
            <button
              type="button"
              onClick={() => dismiss(toast.id)}
              className="text-subtle hover:text-text"
              aria-label="Dismiss notification"
            >
              ×
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast(): ToastContextValue {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error("useToast must be used within ToastProvider");
  return ctx;
}
