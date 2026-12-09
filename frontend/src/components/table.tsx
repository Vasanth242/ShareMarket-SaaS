import { useMemo, useState, type ReactNode } from "react";
import { cn } from "./primitives";
import { Button } from "./primitives";

export function Table({
  children,
  caption,
  className,
}: {
  children: ReactNode;
  caption?: string;
  className?: string;
}) {
  return (
    <div className={cn("scroll-thin overflow-x-auto", className)}>
      {/* A minimum width keeps narrow viewports scrolling instead of squeezing
          columns into unreadable wrapped cells. */}
      <table className="w-full min-w-[720px] border-collapse text-sm">
        {caption && <caption className="sr-only">{caption}</caption>}
        {children}
      </table>
    </div>
  );
}

export function Th({
  children,
  align = "left",
  onSort,
  sorted,
  className,
}: {
  children: ReactNode;
  align?: "left" | "right" | "center";
  onSort?: () => void;
  sorted?: "asc" | "desc" | null;
  className?: string;
}) {
  const content = (
    <span className="inline-flex items-center gap-1">
      {children}
      {onSort && (
        <span aria-hidden className={cn("text-[0.8em]", sorted ? "text-accent" : "text-subtle")}>
          {sorted === "asc" ? "↑" : sorted === "desc" ? "↓" : "⇅"}
        </span>
      )}
    </span>
  );
  return (
    <th
      scope="col"
      aria-sort={sorted === "asc" ? "ascending" : sorted === "desc" ? "descending" : undefined}
      className={cn(
        "sticky top-0 z-[1] whitespace-nowrap border-b border-border bg-surface2 px-3 py-2",
        "text-2xs font-semibold uppercase tracking-wide text-muted",
        align === "right" && "text-right",
        align === "center" && "text-center",
        align === "left" && "text-left",
        className
      )}
    >
      {onSort ? (
        <button
          type="button"
          onClick={onSort}
          className="inline-flex items-center gap-1 rounded transition-colors hover:text-text"
        >
          {content}
        </button>
      ) : (
        content
      )}
    </th>
  );
}

export function Td({
  children,
  align = "left",
  className,
  colSpan,
  title,
}: {
  children: ReactNode;
  align?: "left" | "right" | "center";
  className?: string;
  colSpan?: number;
  title?: string;
}) {
  return (
    <td
      colSpan={colSpan}
      title={title}
      className={cn(
        "border-b border-border px-3 py-2.5 align-middle text-text",
        align === "right" && "text-right",
        align === "center" && "text-center",
        className
      )}
    >
      {children}
    </td>
  );
}

/** Neutral wrapper for an empty table body that keeps column widths stable. */
export function EmptyRow({ colSpan, children }: { colSpan: number; children: ReactNode }) {
  return (
    <tr>
      <Td colSpan={colSpan} className="py-10 text-center text-sm text-muted">
        {children}
      </Td>
    </tr>
  );
}

export function TableToolbar({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex flex-wrap items-center justify-between gap-2 border-b border-border px-3 py-2",
        className
      )}
    >
      {children}
    </div>
  );
}

export function Pagination({
  page,
  pageSize,
  total,
  onPageChange,
}: {
  page: number;
  pageSize: number;
  total: number;
  onPageChange: (page: number) => void;
}) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  const start = total === 0 ? 0 : (page - 1) * pageSize + 1;
  const end = Math.min(page * pageSize, total);
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 px-3 py-2">
      <p className="text-xs text-muted">
        {total === 0 ? "No rows" : `${start}–${end} of ${total}`}
      </p>
      <div className="flex items-center gap-1">
        <Button
          variant="ghost"
          size="sm"
          onClick={() => onPageChange(page - 1)}
          disabled={page <= 1}
        >
          Previous
        </Button>
        <span className="num px-2 text-xs text-muted">
          {page} / {pages}
        </span>
        <Button
          variant="ghost"
          size="sm"
          onClick={() => onPageChange(page + 1)}
          disabled={page >= pages}
        >
          Next
        </Button>
      </div>
    </div>
  );
}

export type SortDirection = "asc" | "desc";

/** Local-only sorting helper for already-fetched rows. */
export function useSortedRows<T>(
  rows: T[],
  initialKey: keyof T | null = null,
  initialDirection: SortDirection = "asc"
) {
  const [sortKey, setSortKey] = useState<keyof T | null>(initialKey);
  const [direction, setDirection] = useState<SortDirection>(initialDirection);

  const sorted = useMemo(() => {
    if (!sortKey) return rows;
    const copy = [...rows];
    copy.sort((a, b) => {
      const left = a[sortKey];
      const right = b[sortKey];
      if (left === right) return 0;
      if (left === null || left === undefined) return 1;
      if (right === null || right === undefined) return -1;
      const comparison =
        typeof left === "number" && typeof right === "number"
          ? left - right
          : String(left).localeCompare(String(right));
      return direction === "asc" ? comparison : -comparison;
    });
    return copy;
  }, [rows, sortKey, direction]);

  function toggleSort(key: keyof T) {
    if (sortKey === key) {
      setDirection((current) => (current === "asc" ? "desc" : "asc"));
    } else {
      setSortKey(key);
      setDirection("asc");
    }
  }

  return { rows: sorted, sortKey, direction, toggleSort };
}
