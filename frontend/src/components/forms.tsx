import type { ReactNode } from "react";
import { cn } from "./primitives";

const CONTROL =
  "rounded-md border border-border bg-surface px-3 py-2 text-sm text-text " +
  "placeholder:text-subtle transition-colors hover:border-borderstrong " +
  "focus-visible:border-accent disabled:cursor-not-allowed disabled:bg-surface2 disabled:text-muted";

/** Full width unless the caller sets an explicit width utility. */
function widthClass(className?: string): string {
  return className && /(^|\s)w-/.test(className) ? "" : "w-full";
}

export function Field({
  label,
  hint,
  error,
  children,
  htmlFor,
  required,
}: {
  label: string;
  hint?: string;
  error?: string;
  children: ReactNode;
  htmlFor?: string;
  required?: boolean;
}) {
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={htmlFor} className="text-xs font-medium text-muted">
        {label}
        {required && <span className="ml-0.5 text-loss">*</span>}
      </label>
      {children}
      {hint && !error && <p className="text-xs text-subtle">{hint}</p>}
      {error && (
        <p className="text-xs text-loss" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}

export function TextInput(props: React.InputHTMLAttributes<HTMLInputElement>) {
  const { className, ...rest } = props;
  return <input {...rest} className={cn(CONTROL, widthClass(className), className)} />;
}

export function TextArea(props: React.TextareaHTMLAttributes<HTMLTextAreaElement>) {
  const { className, ...rest } = props;
  return (
    <textarea
      {...rest}
      className={cn(CONTROL, widthClass(className), "font-mono text-xs", className)}
    />
  );
}

export function Select(props: React.SelectHTMLAttributes<HTMLSelectElement>) {
  const { className, ...rest } = props;
  return (
    <select
      {...rest}
      className={cn(CONTROL, widthClass(className), "cursor-pointer pr-8", className)}
    />
  );
}

export function Checkbox({
  label,
  checked,
  onChange,
  id,
  description,
}: {
  label: string;
  checked: boolean;
  onChange: (checked: boolean) => void;
  id?: string;
  description?: string;
}) {
  return (
    <label htmlFor={id} className="flex cursor-pointer items-start gap-2 text-sm text-text">
      <input
        id={id}
        type="checkbox"
        checked={checked}
        onChange={(event) => onChange(event.target.checked)}
        className="mt-0.5 h-4 w-4 cursor-pointer rounded border-border accent-[var(--accent)]"
      />
      <span>
        {label}
        {description && <span className="block text-xs text-subtle">{description}</span>}
      </span>
    </label>
  );
}
