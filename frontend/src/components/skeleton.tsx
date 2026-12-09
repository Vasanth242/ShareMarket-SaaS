import { cn } from "./primitives";

export function Skeleton({ className }: { className?: string }) {
  return (
    <div
      className={cn("animate-pulse rounded bg-surface2", className)}
      aria-hidden
    />
  );
}
