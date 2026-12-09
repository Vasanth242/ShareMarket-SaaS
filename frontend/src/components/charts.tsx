import { useId } from "react";
import type { ReactNode } from "react";
import { cn } from "./primitives";

/**
 * Dependency-free financial charts. Every series is passed in from real API
 * data; these components never synthesise points. A series that is too short
 * renders an explicit empty state instead of a fake trend.
 */

export interface SeriesPoint {
  label: string;
  value: number;
}

const TONE_VAR = {
  accent: "var(--accent)",
  profit: "var(--profit)",
  loss: "var(--loss)",
  warn: "var(--warn)",
  info: "var(--info)",
} as const;

type Tone = keyof typeof TONE_VAR;

export function ChartEmpty({
  title = "No data yet",
  hint,
  height = 160,
}: {
  title?: string;
  hint?: string;
  height?: number;
}) {
  return (
    <div
      className="flex flex-col items-center justify-center rounded-lg border border-dashed border-border bg-surface2 px-4 text-center"
      style={{ minHeight: height }}
    >
      <p className="text-sm font-medium text-muted">{title}</p>
      {hint && <p className="mt-1 max-w-xs text-xs text-subtle">{hint}</p>}
    </div>
  );
}

/* ------------------------------------------------------------ line / area */

export function LineAreaChart({
  points,
  height = 220,
  tone = "accent",
  emptyHint,
  valueFormat = (value: number) => value.toLocaleString(),
}: {
  points: SeriesPoint[];
  height?: number;
  tone?: Tone;
  emptyHint?: string;
  valueFormat?: (value: number) => string;
}) {
  const gradientId = useId().replace(/:/g, "");
  if (points.length < 2) {
    return (
      <ChartEmpty
        height={height}
        title="Not enough history to plot"
        hint={emptyHint ?? "Two or more completed data points are required."}
      />
    );
  }

  const values = points.map((point) => point.value);
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || Math.abs(max) || 1;
  const pad = span * 0.12;
  const low = min - pad;
  const high = max + pad;
  const range = high - low || 1;

  const coords = points.map((point, index) => {
    const x = (index / (points.length - 1)) * 100;
    const y = 100 - ((point.value - low) / range) * 100;
    return { x, y };
  });

  const line = coords
    .map((point, index) => `${index === 0 ? "M" : "L"}${point.x.toFixed(2)},${point.y.toFixed(2)}`)
    .join(" ");
  const area = `${line} L100,100 L0,100 Z`;

  return (
    <div>
      <div className="relative" style={{ height }}>
        <svg
          viewBox="0 0 100 100"
          preserveAspectRatio="none"
          className="h-full w-full"
          role="img"
          aria-label={`Line chart with ${points.length} points, from ${valueFormat(points[0].value)} to ${valueFormat(points[points.length - 1].value)}`}
        >
          <defs>
            <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={TONE_VAR[tone]} stopOpacity="0.28" />
              <stop offset="100%" stopColor={TONE_VAR[tone]} stopOpacity="0.02" />
            </linearGradient>
          </defs>
          {[0, 25, 50, 75, 100].map((y) => (
            <line
              key={y}
              x1="0"
              y1={y}
              x2="100"
              y2={y}
              stroke="var(--border)"
              strokeWidth="1"
              vectorEffect="non-scaling-stroke"
            />
          ))}
          <path d={area} fill={`url(#${gradientId})`} />
          <path
            d={line}
            fill="none"
            stroke={TONE_VAR[tone]}
            strokeWidth="2"
            strokeLinejoin="round"
            strokeLinecap="round"
            vectorEffect="non-scaling-stroke"
          />
          <line
            x1={coords[coords.length - 1].x}
            y1={coords[coords.length - 1].y}
            x2={coords[coords.length - 1].x}
            y2="100"
            stroke={TONE_VAR[tone]}
            strokeWidth="1"
            strokeDasharray="3 3"
            vectorEffect="non-scaling-stroke"
            opacity="0.5"
          />
        </svg>
      </div>
      <div className="mt-2 flex items-center justify-between text-[11px] text-subtle">
        <span>{points[0].label}</span>
        <span className="num text-muted">{valueFormat(points[points.length - 1].value)}</span>
        <span>{points[points.length - 1].label}</span>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------- donut */

export interface DonutSegment {
  label: string;
  value: number;
  tone: Tone;
}

export function DonutChart({
  segments,
  total,
  centerLabel,
  valueFormat = (value: number) => value.toLocaleString(),
  size = 176,
}: {
  segments: DonutSegment[];
  total: number;
  centerLabel?: string;
  valueFormat?: (value: number) => string;
  size?: number;
}) {
  const visible = segments.filter((segment) => segment.value > 0);
  if (total <= 0 || visible.length === 0) {
    return <ChartEmpty height={size} title="No exposure" hint="Nothing is currently allocated." />;
  }

  const radius = 42;
  const circumference = 2 * Math.PI * radius;
  let offset = 0;

  return (
    <div className="flex flex-wrap items-center gap-5">
      <div className="relative shrink-0" style={{ width: size, height: size }}>
        <svg viewBox="0 0 100 100" className="h-full w-full -rotate-90" role="img" aria-label="Allocation breakdown">
          <circle cx="50" cy="50" r={radius} fill="none" stroke="var(--surface-2)" strokeWidth="12" />
          {visible.map((segment) => {
            const fraction = segment.value / total;
            const dash = fraction * circumference;
            const element = (
              <circle
                key={segment.label}
                cx="50"
                cy="50"
                r={radius}
                fill="none"
                stroke={TONE_VAR[segment.tone]}
                strokeWidth="12"
                strokeDasharray={`${dash} ${circumference - dash}`}
                strokeDashoffset={-offset}
                strokeLinecap="butt"
              />
            );
            offset += dash;
            return element;
          })}
        </svg>
        <div className="absolute inset-0 grid place-content-center text-center">
          <div className="num text-base font-semibold text-text">{valueFormat(total)}</div>
          <div className="text-[11px] text-subtle">{centerLabel ?? "Total"}</div>
        </div>
      </div>
      <ul className="min-w-[8rem] flex-1 space-y-1.5">
        {visible.map((segment) => (
          <li key={segment.label} className="flex items-center justify-between gap-3 text-xs">
            <span className="flex min-w-0 items-center gap-1.5">
              <span
                aria-hidden
                className="h-2 w-2 shrink-0 rounded-full"
                style={{ background: TONE_VAR[segment.tone] }}
              />
              <span className="truncate text-muted">{segment.label}</span>
            </span>
            <span className="num shrink-0 text-text">
              {Math.round((segment.value / total) * 100)}%
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

/* -------------------------------------------------------------- bar series */

export function ColumnChart({
  points,
  height = 168,
  valueFormat = (value: number) => value.toLocaleString(),
}: {
  points: SeriesPoint[];
  height?: number;
  valueFormat?: (value: number) => string;
}) {
  if (points.length === 0) {
    return <ChartEmpty height={height} title="No daily P&L" hint="Closed paper trades populate this chart." />;
  }
  const maxPositive = Math.max(...points.map((point) => Math.max(0, point.value)), 0);
  const maxNegative = Math.max(...points.map((point) => Math.max(0, -point.value)), 0);
  const total = maxPositive + maxNegative || 1;
  const upper = (maxPositive / total) * 100;

  return (
    <div>
      <div className="flex gap-1" style={{ height }}>
        {points.map((point) => (
          <div key={point.label} className="flex h-full flex-1 flex-col" title={`${point.label}: ${valueFormat(point.value)}`}>
            <div className="flex items-end justify-center" style={{ height: `${upper}%` }}>
              {point.value > 0 && (
                <div
                  className="w-full rounded-t-sm bg-profit"
                  style={{ height: `${(point.value / (maxPositive || 1)) * 100}%` }}
                />
              )}
            </div>
            <div className="border-t border-border" />
            <div className="flex items-start justify-center" style={{ height: `${100 - upper}%` }}>
              {point.value < 0 && (
                <div
                  className="w-full rounded-b-sm bg-loss"
                  style={{ height: `${(Math.abs(point.value) / (maxNegative || 1)) * 100}%` }}
                />
              )}
            </div>
          </div>
        ))}
      </div>
      <div className="mt-2 flex justify-between text-[11px] text-subtle">
        <span>{points[0].label}</span>
        <span>{points[points.length - 1].label}</span>
      </div>
    </div>
  );
}

export function BarSeries({
  items,
  max,
  valueFormat = (value: number) => String(value),
}: {
  items: { label: string; value: number; tone?: Tone }[];
  max?: number;
  valueFormat?: (value: number) => string;
}) {
  if (items.length === 0) {
    return <ChartEmpty height={120} title="No strategy results" />;
  }
  const ceiling = max ?? Math.max(...items.map((item) => Math.abs(item.value)), 1);
  return (
    <ul className="space-y-3">
      {items.map((item) => (
        <li key={item.label}>
          <div className="flex items-center justify-between gap-2 text-xs">
            <span className="truncate text-muted">{item.label}</span>
            <span className="num shrink-0 text-text">{valueFormat(item.value)}</span>
          </div>
          <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-surface2">
            <div
              className="h-full rounded-full"
              style={{
                width: `${Math.min(100, (Math.abs(item.value) / ceiling) * 100)}%`,
                background: TONE_VAR[item.tone ?? "accent"],
              }}
            />
          </div>
        </li>
      ))}
    </ul>
  );
}

/* ----------------------------------------------------------------- heatmap */

export function ActivityHeatmap({
  matrix,
  rowLabels,
  colLabels,
}: {
  /** matrix[row][col] = count */
  matrix: number[][];
  rowLabels: string[];
  colLabels: string[];
}) {
  const max = Math.max(...matrix.flat(), 1);
  const hasAny = matrix.flat().some((value) => value > 0);

  if (!hasAny) {
    return (
      <ChartEmpty
        height={150}
        title="No trading activity yet"
        hint="Paper orders are plotted by weekday and four-hour block."
      />
    );
  }

  return (
    <div className="overflow-x-auto">
      <div className="inline-grid gap-1" style={{ gridTemplateColumns: `auto repeat(${colLabels.length}, minmax(20px, 1fr))` }}>
        <span />
        {colLabels.map((label) => (
          <span key={label} className="text-center text-[10px] text-subtle">
            {label}
          </span>
        ))}
        {matrix.map((row, rowIndex) => (
          <div key={rowLabels[rowIndex]} className="contents">
            <span className="pr-2 text-[10px] text-subtle">{rowLabels[rowIndex]}</span>
            {row.map((value, colIndex) => {
              const ratio = value / max;
              return (
                <span
                  key={colIndex}
                  title={`${rowLabels[rowIndex]} ${colLabels[colIndex]}: ${value} order(s)`}
                  className="grid h-5 min-w-[20px] place-items-center rounded-[3px] text-[9px] font-medium"
                  style={{
                    background:
                      value === 0
                        ? "var(--surface-2)"
                        : `color-mix(in oklch, var(--accent) ${18 + ratio * 72}%, var(--surface))`,
                    color: ratio > 0.55 ? "var(--accent-contrast)" : "var(--text-muted)",
                  }}
                >
                  {value > 0 ? value : ""}
                </span>
              );
            })}
          </div>
        ))}
      </div>
    </div>
  );
}

/* --------------------------------------------------------------- wrappers */

export function ChartCard({
  title,
  subtitle,
  value,
  actions,
  children,
  className,
}: {
  title: string;
  subtitle?: string;
  value?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section
      className={cn(
        "rounded-2xl border border-border bg-surface p-5 shadow-sm",
        className
      )}
    >
      <header className="mb-4 flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <h2 className="text-sm font-semibold text-text">{title}</h2>
          {subtitle && <p className="mt-0.5 text-xs text-muted">{subtitle}</p>}
        </div>
        {actions}
      </header>
      {value && <div className="mb-3">{value}</div>}
      {children}
    </section>
  );
}

/** Small inline trend used inside metric cards. */
export function Sparkline({
  values,
  width = 96,
  height = 28,
  tone = "accent",
  label,
}: {
  values: number[];
  width?: number;
  height?: number;
  tone?: Tone;
  label?: string;
}) {
  if (values.length < 2) return null;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const step = width / (values.length - 1);
  const path = values
    .map((value, index) => {
      const x = index * step;
      const y = height - ((value - min) / span) * height;
      return `${index === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} role={label ? "img" : "presentation"} aria-label={label}>
      <path d={path} fill="none" stroke={TONE_VAR[tone]} strokeWidth={1.75} strokeLinejoin="round" strokeLinecap="round" />
    </svg>
  );
}

/** Vertical usage meter for exposure vs limit. */
export function ProgressMeter({
  value,
  max,
  tone = "accent",
  label,
  caption,
}: {
  value: number | null;
  max: number | null;
  tone?: Tone;
  label?: string;
  caption?: string;
}) {
  if (value === null || max === null || max <= 0) {
    return (
      <div>
        {label && <div className="text-xs text-muted">{label}</div>}
        <div className="mt-1 text-sm text-subtle">—</div>
        {caption && <div className="text-xs text-subtle">{caption}</div>}
      </div>
    );
  }
  const ratio = Math.max(0, Math.min(1, value / max));
  return (
    <div>
      {label && (
        <div className="flex items-center justify-between text-xs text-muted">
          <span>{label}</span>
          <span className="num">{Math.round(ratio * 100)}%</span>
        </div>
      )}
      <div className="mt-1.5 h-2 overflow-hidden rounded-full bg-surface2">
        <div className="h-full rounded-full" style={{ width: `${ratio * 100}%`, background: TONE_VAR[tone] }} />
      </div>
      {caption && <div className="mt-1 text-xs text-subtle">{caption}</div>}
    </div>
  );
}
