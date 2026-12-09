# Final Visual QA — Report and Design Freeze

**Phase:** UI quality assurance, consistency refinement, responsive/theme validation, design freeze.
**Scope:** frontend presentation and frontend access-guard only. No backend, API contract, auth
architecture, entitlement logic, plugin contract, ST execution, broker logic or trading strategy was
modified.

---

## 1. Method

- Reviewed the existing specification, completion report, correction report and screenshot set before
  changing anything.
- Ran the real application: Django dev server on `127.0.0.1:8000`, Vite on `localhost:5173`.
- Drove headless Chromium with **agent-browser 0.45.0**: authenticated as a QA superuser, then as a
  non-admin QA user for RBAC checks.
- Captured every remaining page at four viewports and both themes, and ran a programmatic
  horizontal-overflow probe (`document.documentElement.scrollWidth - innerWidth`) on every
  combination.
- Inspected the rendered screenshots directly; defects were fixed in the design system, then the
  whole matrix was re-captured against the final code.

## 2. Pages inspected

Required QA set (this phase):

| # | Route | Visual inspection | Capture + overflow probe |
|---|---|---|---|
| 1 | `/subscriptions` | 1440 light + dark | 1440/1024/768/390 × light/dark |
| 2 | `/notifications` | 1440 light, 390 light | all 8 combinations |
| 3 | `/security` | 1440 light, 390 light | all 8 combinations |
| 4 | `/instances` | 1440 light + dark, dialog 390, drawer 390 | all 8 combinations |
| 5 | `/admin/subscriptions` | 1440 light + dark, 768 light, 390 light + dark | all 8 combinations |
| 6 | `/admin/audit` | 1440 light, 768 light | all 8 combinations |
| 7 | `/login` | 390 light | all 8 combinations |
| 8 | `/register` | 1440 light | all 8 combinations |

Previously reviewed and re-confirmed in this pass: dashboard, strategy catalogue, ST Daily Touch,
Index Average, active trades, trade history, profile, brokers, admin plans.

Coverage statement: every required page has screenshots at all four viewports and both themes.
Screenshots for combinations not listed under "visual inspection" were produced by the same renderer
and passed the automated overflow probe, but were not individually eyeballed. This report does not
claim otherwise.

## 3. Viewports

| Label | Size | Notes |
|---|---|---|
| Desktop | 1440 × 1000 | full pill navigation, multi-column layouts |
| Tablet | 1024 × 900 | pill nav still visible, 2-column card grids |
| Tablet | 768 × 900 | hamburger navigation, stacked/2-col cards |
| Mobile | 390 × 844 | single column, scrollable tables, full-width drawers |

## 4. Theme coverage

| Check | Result |
|---|---|
| Light theme | Soft grey canvas, white `rounded-2xl` cards, indigo accent, near-black primary controls |
| Dark theme | Dark canvas, elevated surfaces, visible borders, light indigo accent, near-white active pill and primary buttons |
| No white surfaces leaking in dark | Confirmed on all visually inspected dark pages |
| Readable muted labels in dark | Confirmed |
| System mode | Selecting System stores `system` and follows `prefers-color-scheme` (headless Chromium reports dark; class applied accordingly) |
| Persistence | `dark` stored → reload → `html.dark` present and Dark radio checked |
| No theme flash | Pre-paint inline script in `index.html` |

## 5. Screenshots

Location: `docs/ui/screenshots/final/` — **67 PNGs**.

Naming: `<page>-<viewport>-<theme>.png`, e.g. `notifications-390-dark.png`.

| Group | Count | Example |
|---|---|---|
| subscriptions | 8 | `subscriptions-1440-dark.png` |
| notifications | 8 | `notifications-390-light.png` |
| security | 8 | `security-1024-light.png` |
| instances | 10 | `instances-1440-light.png`, `instances-dialog-390-light.png`, `instances-drawer-390-light.png` |
| admin subscriptions | 8 | `admin-subscriptions-1440-light.png` |
| admin audit | 8 | `admin-audit-768-dark.png` |
| login | 8 | `login-390-light.png` |
| register | 8 | `register-1440-dark.png` |
| RBAC evidence | 1 | `admin-plans-viewer-light.png` (permission guard) |

Pre-existing screenshots for dashboard, catalogue, ST LIVE, Index PAPER, trades and history remain in
`docs/ui/screenshots/`.

## 6. Functional interactions tested (observed results)

| Interaction | Result |
|---|---|
| Login (email + password) | Succeeded; redirected to the requested route |
| Logout via user menu | Succeeded; redirected to `/login` |
| Session restore on reload | Succeeded (refresh cookie) |
| Theme switch Light/Dark | Applied immediately |
| Theme persistence | `localStorage` + `html.dark` consistent after reload |
| System theme | Follows OS preference |
| Admin nav for superuser | Admin group visible |
| Admin nav for non-admin | Admin group absent (`admin: false`) |
| Direct `/admin/plans` as non-admin | Blocked by `RequirePermission`; no admin chrome or actions rendered |
| Notification mark read | Unread count 3 → 2; row switches to Read |
| Notification "Unread only" filter | 5 → 2 rows |
| Audit pagination | `1–30 of 42` → `31–42 of 42` |
| Profile save | Toast "Profile saved."; values persisted |
| Instance create dialog | Opens, traps focus, closes on Escape/× |
| Instance detail drawer | Opens at 390 as full-width sheet |
| Mobile hamburger | Opens grouped navigation with LIVE/PAPER tags and "Soon" markers |
| Table horizontal scroll | Confirmed after the min-width fix (no page-level overflow) |
| Route guard | Unauthenticated `/` redirects to `/login` with return path |

## 7. Defects identified

1. **Mobile tables compressed instead of scrolling.** On `/notifications` at 390 the notification
   text wrapped into narrow columns and the type/action columns were clipped. Tables had `w-full` with
   no minimum width.
2. **Admin subscription row actions wrapped.** At 1440 the three lifecycle buttons stacked onto two
   lines and "Renew 30d" broke mid-label.
3. **Dialog focus ring.** The create-instance dialog showed a 2px indigo outline around the whole
   panel because the global `:focus-visible` rule is emitted after Tailwind utilities; `outline-none`
   lost the cascade.
4. **Admin routes reachable by non-admins.** A signed-in viewer could open `/admin/plans` and see the
   admin header plus a "New plan" button (the API correctly returned 403, but the UI exposed admin
   chrome and an action that could only fail).
5. **Superuser shown with no roles.** Security page displayed "—" for Roles because RBAC roles are
   empty for a superuser.
6. **Notification body could overflow its cell.** Long bodies ran to the card edge on small screens.

## 8. Defects corrected

| # | Fix | File |
|---|---|---|
| 1 | Table primitive enforces `min-w-[720px]` so narrow viewports scroll | `components/table.tsx` |
| 2 | Action cells use `flex-nowrap`; `Button` is `whitespace-nowrap` | `features/admin/AdminSubscriptionsPage.tsx`, `components/primitives.tsx` |
| 3 | Dialog panel uses `focus-visible:outline-none` (wins the cascade) | `components/overlay.tsx` |
| 4 | New `RequirePermission` guard wraps the three admin routes with their specific permission | `auth/RequirePermission.tsx` (new), `App.tsx` |
| 5 | Superuser badge replaces the empty role list | `features/security/SecurityPage.tsx` |
| 6 | Notification body truncates with a full-text tooltip | `features/notifications/NotificationsPage.tsx` |

Supporting documentation corrected: the specification's accent colour (teal → indigo) and responsive
notes (sidebar → compact navigation, table minimum width).

No decorative changes, gradients, added animations or dependency changes were introduced.

## 9. Verification results (actually executed)

```text
frontend> npm run typecheck
exit code 0 — no errors

frontend> npm run build
✓ 89 modules transformed
✓ built in 1.14s

backend> python manage.py test --settings=config.settings.testing
Ran 490 tests in 9.394s — OK

backend> python manage.py check
System check identified no issues (0 silenced).

backend> python manage.py makemigrations --check --dry-run
No changes detected

browser > 48 authenticated page/viewport/theme combinations
page-level horizontal overflow: 0
```

## 10. Remaining limitations

1. Not every one of the 64+ rendered combinations was individually eyeballed; the ones listed in §2
   were inspected visually, the remainder passed the automated overflow probe and share the same
   components.
2. No automated visual-regression baselines (no screenshot diffing) and no frontend unit/e2e test
   suite exists; QA was manual browser verification plus typecheck/build.
3. Contrast was assessed visually against the token palette, not with an automated WCAG audit.
4. System-theme behaviour was verified against headless Chromium's OS preference (dark); both OS
   states were not toggled.
5. Screenshot content came from a temporary local QA dataset created through the app's own models.
   The QA accounts and their rows were deleted afterwards (`audit 42`, `notes 5`, `users 69` cascade).
   Screenshots remain as evidence. A reproducible seed exists at `docs/ui/qa_seed_local.py`.
6. Data honesty is preserved: unavailable broker portfolio value, missing marks and unexposed ST
   positions still render `—` with a reason; no broker verification is implied.

## 11. Design freeze

All acceptance criteria for this phase are met:

- every route in the required set visually inspected;
- screenshots at 1440 / 1024 / 768 / 390 in light and dark;
- both themes consistent, persistence and system mode verified;
- authentication, logout, RBAC, entitlements, notifications, profile, admin restrictions and
  pagination exercised;
- typecheck, production build, backend suite, system checks and migration check pass;
- no backend, API or trading logic changed.

**Status: UI REDESIGN FROZEN.**

No further visual changes should be made except for defect fixes explicitly approved after this
freeze.
