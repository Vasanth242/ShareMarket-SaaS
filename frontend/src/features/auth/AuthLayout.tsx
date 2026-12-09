import type { ReactNode } from "react";
import { ThemeSwitcher } from "../../theme/ThemeSwitcher";

/**
 * Split auth layout: a restrained product panel on large screens, form on the
 * right. No decorative imagery — typography and spacing carry the design.
 */
export function AuthLayout({
  title,
  subtitle,
  children,
  footer,
}: {
  title: string;
  subtitle: string;
  children: ReactNode;
  footer?: ReactNode;
}) {
  return (
    <div className="grid min-h-screen bg-bg lg:grid-cols-[1.05fr_1fr]">
      {/* Brand panel */}
      <aside className="relative hidden flex-col justify-between border-r border-border bg-surface p-10 lg:flex">
        <div className="flex items-center gap-2.5">
          <span className="grid h-9 w-9 place-items-center rounded-md bg-accent text-sm font-bold text-accentcontrast">
            S
          </span>
          <div>
            <div className="text-sm font-semibold leading-tight text-text">ShareMarket</div>
            <div className="text-[11px] text-subtle">Multi-strategy trading workspace</div>
          </div>
        </div>

        <div className="max-w-md">
          <h2 className="text-2xl font-semibold leading-snug tracking-tight text-text">
            One workspace for every strategy.
          </h2>
          <p className="mt-3 text-sm leading-relaxed text-muted">
            Monitor live and paper strategies side by side, with positions, risk and execution
            history attributed to the exact strategy instance that produced them.
          </p>
          <ul className="mt-6 space-y-3 text-sm">
            {[
              ["LIVE", "External execution engine, observed read-only"],
              ["PAPER", "Simulated fills with full audit trail"],
              ["Risk", "Central entitlements, exposure and guardrails"],
            ].map(([label, text]) => (
              <li key={label} className="flex items-start gap-3">
                <span className="mt-0.5 w-14 shrink-0 text-[10px] font-bold uppercase tracking-wide text-accent">
                  {label}
                </span>
                <span className="text-muted">{text}</span>
              </li>
            ))}
          </ul>
        </div>

        <p className="max-w-md text-xs leading-relaxed text-subtle">
          Paper trading is the default. Live execution is never enabled from this application
          without separate authorisation.
        </p>
      </aside>

      {/* Form panel */}
      <main className="flex flex-col">
        <div className="flex items-center justify-between px-5 py-4 lg:px-8">
          <div className="flex items-center gap-2 lg:invisible">
            <span className="grid h-8 w-8 place-items-center rounded-md bg-accent text-xs font-bold text-accentcontrast">
              S
            </span>
            <span className="text-sm font-semibold text-text">ShareMarket</span>
          </div>
          <ThemeSwitcher compact />
        </div>

        <div className="flex flex-1 items-center justify-center px-5 pb-12">
          <div className="w-full max-w-sm">
            <h1 className="text-xl font-semibold tracking-tight text-text">{title}</h1>
            <p className="mt-1 text-sm text-muted">{subtitle}</p>
            <div className="mt-6">{children}</div>
            {footer && <div className="mt-5 text-sm text-muted">{footer}</div>}
            <p className="mt-8 text-[11px] leading-relaxed text-subtle">
              Access token held in memory only; refresh token in an httpOnly, SameSite cookie.
            </p>
          </div>
        </div>
      </main>
    </div>
  );
}
