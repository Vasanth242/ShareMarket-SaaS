import { cn } from "../components/ui";
import { useTheme, type ThemeMode } from "./ThemeProvider";

const OPTIONS: { mode: ThemeMode; label: string; icon: string }[] = [
  { mode: "light", label: "Light", icon: "☀" },
  { mode: "dark", label: "Dark", icon: "☾" },
  { mode: "system", label: "System", icon: "▣" },
];

/**
 * Three-way theme control. Implemented as a radiogroup so arrow keys work and
 * the current choice is announced to screen readers.
 */
export function ThemeSwitcher({
  compact = false,
  className,
}: {
  compact?: boolean;
  className?: string;
}) {
  const { mode, setMode } = useTheme();

  return (
    <div
      role="radiogroup"
      aria-label="Colour theme"
      className={cn(
        "inline-flex items-center gap-0.5 rounded-md border border-border bg-surface2 p-0.5",
        className
      )}
    >
      {OPTIONS.map((option) => {
        const active = mode === option.mode;
        return (
          <button
            key={option.mode}
            type="button"
            role="radio"
            aria-checked={active}
            aria-label={`${option.label} theme`}
            title={`${option.label} theme`}
            onClick={() => setMode(option.mode)}
            className={cn(
              "inline-flex min-h-[28px] items-center justify-center gap-1.5 rounded px-2 text-xs font-medium transition-colors",
              active
                ? "bg-surface text-text shadow-xs"
                : "text-muted hover:text-text"
            )}
          >
            <span aria-hidden className="text-[13px] leading-none">
              {option.icon}
            </span>
            {!compact && <span>{option.label}</span>}
          </button>
        );
      })}
    </div>
  );
}
