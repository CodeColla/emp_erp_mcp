# Handoff: Sutra — HR, Facilities & Payroll Operations Platform

## Overview
Sutra is an internal operations platform for a mid-size Indian company (300–1000 employees, offices across states). It replaces paper + scattered spreadsheets for three staff teams — **HR**, **Admin/Facilities**, and **Payroll** — plus a light **employee self-service portal**. It is a desktop-first, data-dense web app handling real employee pay and identity data, so the UI is tuned for trust, precision, and tabular density.

This bundle contains one interactive HTML prototype covering the full information architecture, the shared app shell, all three role workspaces, shared admin, and the employee portal — with five golden-path flows wired end-to-end.

## About the Design Files
`Sutra.dc.html` is a **design reference created in HTML** — a clickable prototype showing intended look and behavior. It is **not production code to copy**. It is authored in a bespoke streaming-template runtime (`<x-dc>` template + a `Component` logic class + `support.js`); **do not port that runtime**. The task is to **recreate these designs in the target codebase's existing environment** (the React app where you already built the first pass of the portal), reusing its component library, routing, data layer, and design-system primitives.

Where the codebase already has an equivalent (e.g. your existing portal shell, table, or button), prefer it and match the visual spec below. Only introduce new primitives where none exist.

### How to open the reference
Open `Sutra.dc.html` in a browser. Navigate with the **left nav**, switch teams with the **workspace switcher** (top-left, next to the logo — includes "Employee self-service" as a 4th entry), and reach the **Design System** + **Screen inventory** pages via the top-bar "Design system" button.

## Fidelity
**High-fidelity.** Final colors, typography, spacing, component treatments, and interactions. Recreate pixel-faithfully using your codebase's libraries. All hex values, sizes, and copy below are exact and taken from the prototype.

---

## Design Tokens

### Type
- **UI font:** `IBM Plex Sans` (weights 400/500/600/700).
- **Numeric / IDs / money / dates:** `IBM Plex Mono` (weights 400/500/600), always with `font-variant-numeric: tabular-nums` behavior. Use mono for every currency amount, statutory ID, account number, date, and count in tables.
- Loaded via Google Fonts.

### Type scale (px / weight / tracking)
- Display: 30 / 600 / -0.02em
- Page title (`h1`): 21 / 600 / -0.01em
- Card/section title: 14 / 600
- Subhead: 15 / 500
- Body: 13 / 400
- Secondary / meta: 12.5 / 400
- Micro / table header: 10.5–11 / 600, uppercase, letter-spacing 0.05em
- KPI number: 22–27 / 600 / -0.02em (mono)

### Color — Light theme (primary/shipped)
| Token | Hex | Use |
|---|---|---|
| Primary | `#3B52E0` | buttons, active nav, links, accents |
| Primary hover | `#2F43C4` | button/link hover |
| Primary tint | `#EEF0FD` (also `#ECEEFC`) | active nav bg, badges, avatar bg |
| Ink | `#12151B` | primary text |
| Muted | `#4A5160` / `#545B68` | secondary text |
| Faint | `#818897` / `#9AA2B1` | tertiary text, table headers |
| Page bg | `#F5F6F8` | app background |
| Surface | `#FFFFFF` | cards, tables, bars |
| Surface-2 | `#FAFBFC` | table header row, inset tiles |
| Border | `#E6E8EE` | card/table borders |
| Border-2 | `#EEF0F3` / `#F2F3F6` | row dividers, tracks |
| Success | `#12805C` on `#E7F4EE` | active/verified/paid |
| Warning | `#A86611` on `#F9EFDD` | on-leave/pending/review |
| Danger | `#C0362C` on `#FBEAE8` | urgent/rejected/SLA-breach |
| Info | `#2568C9` on `#E9F1FC` | onboarding/assigned/medium |
| Accent (Payroll) | `#6B4BD6` on `#F2EEFC` | payroll role, reveal chips |

### Color — Dark theme (speced; not yet live in the prototype)
Recreate against these. Same semantic roles.
| Token | Hex |
|---|---|
| Primary | `#6B78E8` | Primary tint `#1E2440` | Ink `#E8EBF1` | Muted `#9AA2B1` |
| Surface `#171B23` | Surface-2 `#1F242E` | Line `#2A303C` | Page `#0F1218` |
| Success `#34B98A` | Warning `#D99A3A` | Danger `#E06A5F` | Info `#5B9BF0` | Accent `#9B82F0` |

Maintain WCAG AA contrast in both themes; visible keyboard focus (`outline: 2px solid #3B52E0; outline-offset: 2px`).

### Spacing & radius
- Spacing scale (px): 4, 8, 12, 16, 24, 32.
- Radius: 6 (chips/cells), 8 (buttons/inputs), 11–12 (cards/tables), 14–16 (modals/large panels), 100px (pills/badges/toggles).
- Card shadow is minimal; rely on 1px borders. Modals: `0 24px 60px rgba(16,20,30,.30)`. Popovers: `0 14px 40px rgba(16,20,30,.16)`.

### Workspace accent dots
HR `#3B52E0` · Facilities `#12805C` · Payroll `#6B4BD6` · Portal `#A3AAB6`.

---

## Component Inventory
Recreate these as reusable primitives (or map to existing ones):

1. **Top bar** (56px): logo (rounded `#3B52E0` tile with 3 nodes) + wordmark; **workspace switcher** button+popover; global search input; "Design system" link; theme toggle `◐`; user chip (avatar + name + roles).
2. **Workspace switcher** — popover listing HR / Facilities / Payroll / Employee self-service, each with accent dot, label, description, active check. Selecting a workspace **reshapes the entire left nav** and resets route to that workspace's dashboard.
3. **Left nav** (236px): per-workspace item list (active state = `#EEF0FD` bg, `#2F3A7A` bold text, 6px primary square indicator; numeric badge pill for counts) + an "Administration" section (Settings, Users & Roles, Audit Log, Company profile) + signed-in footer. **Nav items a role can't use never render.**
4. **Data table**: sticky `#FAFBFC` header (uppercase micro labels), 1px row dividers, row hover `#F7F8FB`, selectable rows w/ checkbox, mono numerics right-aligned, pagination footer. Wide tables scroll inside their own container (custom scrollbar `.su-sc`).
5. **Filter bar**: inline search + select dropdowns in a bordered `#FFFFFF` rounded strip; result count at right.
6. **KPI card**: label (12/muted) + mono number (22–27/600) + delta line (success/warn/danger colored).
7. **Status badge**: pill, 11px/600, semantic bg+fg pairs (see tokens). Used for employee status, asset status, ticket priority, run state, etc.
8. **Detail-with-tabs**: header (avatar, title, status badge, meta line, actions, "last changed by" chip) + underline tab bar + per-tab panels.
9. **Side-panel drawer** (380px): right-anchored, for ticket quick-view (header, badges, meta grid, activity timeline, move actions).
10. **Modal / confirm dialog**: centered, 420–440px, icon tile + title + consequence copy + Cancel/confirm. Confirm copy always states the consequence (e.g. "Employee will be marked Resigned, not erased").
11. **Reject modal**: radio reasons + optional note (document rejection).
12. **Masked field + reveal**: value shown as `••••••1234F` (mono) with a "Reveal (logged)" button; revealing fires an audit toast and flips button to "Hide". Only Payroll/HR-appropriate roles see the control.
13. **Toast**: bottom-center dark pill `#12151B`, green check, auto-dismiss ~2.9s.
14. **Charts** (CSS/SVG): vertical bar chart (headcount, reports), donut via `conic-gradient` (dept split), horizontal bars (ticket priority, utilization), mini bar sets (report cards). Recreate with your charting lib or SVG.
15. **Kanban board**: columns (New→Assigned→In Progress→Resolved→Closed) with count chips; cards carry id, priority badge, title, office, and ‹ › move controls.
16. **Progress bar**: 6–8px track `#EEF0F3`, primary fill (onboarding, utilization).
17. **Toggle switch**: 38×22 pill, primary when on, white knob.
18. **States**: empty (icon tile + title + CTA), skeleton loading (`.su-skel` shimmer), no-results-after-filter, error.
19. **Annotation strip** (prototype-only): each screen shows Purpose · Roles · key-interaction pills — **for your reference; do not ship**.

---

## Screens / Views (by workspace)

For each: **Purpose** · **Roles who see it** · notable layout/components. All list views include search, multi-filter, sort, selectable rows + bulk actions, export, and a primary "＋ Create". Every module was designed for the full set: dashboard, list, detail, create, edit, delete/deactivate (soft-delete confirm), and the four states.

### Shared shell
- **Design System** page + **Screen inventory** page (reference docs; not app screens).

### HR workspace (role: HR Manager)
- **Dashboard** — KPIs (headcount 428, onboarding, docs-to-verify, on-leave), headcount bar chart, dept donut, doc-expiry list, birthdays/anniversaries.
- **Employees** (list) — directory of 428; columns Employee/Dept/Office/Joined/Status; salary column intentionally hidden (gated to Payroll). Row → profile.
- **Employee profile** (detail) — tabs: Overview · Documents · Onboarding · Leave & Attendance · Statutory IDs (masked+reveal). Header has Edit + Deactivate (soft-delete confirm), "last changed by" chip → audit.
- **Onboard wizard** (create) — 4 steps: Personal → Job & office → Compensation (Payroll-gated) → Documents & review. Finish creates the joiner, generates checklist, routes docs to verification queue.
- **Documents** — split verification queue: file list (left) + in-app preview (right) with Verify / Reject (reason). Empty state when cleared.
- **Onboarding** — board of in-progress checklist cards (progress %, next step, owner) + checklist templates.
- **Leave** — KPIs, approvals queue (Approve/Reject on pending), holiday calendar (state-specific, e.g. Kannada Rajyotsava = Bengaluru/KA).
- **Attendance** — monthly register (sticky employee col, color-coded P/A/L/H/W day cells, P/A/L/LOP summary) + pending regularizations.
- **Organization** — Departments table (head, headcount) + Offices capacity (utilization bars).
- **Reports & Analytics** — 4 report cards w/ mini bar charts.

### Facilities workspace (role: Admin / Facilities)
- **Dashboard** — open tickets/SLA, assets tracked, AMCs expiring, seat utilization; ticket-by-priority + assets-by-status charts.
- **Maintenance** — Kanban (5 columns) with ‹ › card moves + ticket drawer (activity timeline, move/resolve). Golden flow.
- **Assets & Inventory** — register (642 assets); status badges; per-row Assign/Return/View → confirm dialogs (assign moves out of pool; return moves back — history retained). Golden flow.
- **Vendors & AMCs** — directory + 30-day expiry alert strip + per-row Renew.
- **Premises & Seating** — per-office utilization cards + a Floor-3 seat map grid (occupied/free).
- **Reports** — maintenance cost, asset lifecycle, vendor spend, SLA.

### Payroll workspace (role: Payroll — most sensitive)
- **Dashboard** — monthly cost (₹6.42 Cr), on-payroll, statutory dues, exceptions; current run status.
- **Payroll Runs** (list) — monthly cycles w/ state badges.
- **Run detail** — **Draft → Review → Finalize → Paid** state machine (stepper + primary advance button). Finalize opens a lock confirm; on finalize generates payslips; Paid enables bank-transfer export. Per-employee rows (gross/LOP/deductions/net, mono), exceptions highlighted. Golden flow.
- **Salary Structures** — CTC list + breakup + revision history panel.
- **Payslips** — generated PDFs per employee/month w/ download.
- **Statutory** — PF/ESI/UAN/PAN/bank register, masked by default + reveal (logged).
- **Reports** — cost trend, dept split, statutory summary, LOP.

### Shared / Administration (role: Admins)
- **Users & Roles** — users w/ multi-role chips (a user may hold several roles, e.g. HR+Facilities), status (Active/Invited/Disabled).
- **Settings** — Localization (INR ₹ lakh/crore, Asia/Kolkata IST, Apr–Mar FY) + Security (mask-by-default toggle ON, 2FA required, 8-yr audit retention).
- **Company profile** — legal entity (GSTIN/PAN/CIN/PF/ESI), stats.
- **Audit Log** — first-class filterable trail (who/what/when IST) with action-type tags; also surfaced as "last changed by" chips on sensitive records.

### Employee self-service portal (role: Employee) — *you already started this*
- Simplified shell (own top bar, no ops sidebar, "← Back to operations").
- **Home** — welcome + onboarding progress; **My documents** with Upload/Re-upload → routes into the HR verification queue; onboarding checklist; leave balance + Apply; June payslip download; masked personal details + Reveal (own record).
- Map this to your existing portal codebase; the prototype shows the intended target state for the flows above.

---

## Golden-path flows (wire these end-to-end)
1. **HR onboard a joiner:** create (wizard) → checklist auto-appears → employee-uploaded docs land in verification queue → HR previews & verifies each → checklist completes → joiner active.
2. **HR verify a document:** open queue → in-app preview → Verify, or Reject with a reason the employee sees.
3. **Payroll run a month:** start run → attendance/LOP pulled → review rows/exceptions → Finalize (locks) → payslips generated → export bank-transfer sheet.
4. **Facilities resolve a ticket:** raise → assign w/ priority → move across kanban → resolve/close with cost logged.
5. **Facilities assign an asset:** find available laptop → assign to employee → later mark returned; history shows the chain.

## Interactions & Behavior
- **Routing:** single active route string `ws/screen` (e.g. `hr/employees`, `pay/run`, `portal/home`). Sub-routes: `hr/employee`, `hr/onboard`, `pay/run`. Switching workspace resets to `${ws}/dashboard`.
- **Nav reshape:** nav list is derived from active workspace; unauthorized items are absent (not disabled).
- **Reveal:** toggles masked↔full, writes an audit entry, shows a toast naming the record + field. Never reveal silently.
- **Confirms:** destructive/irreversible actions (deactivate, finalize, assign/return) open a dialog stating the consequence. Prefer soft-delete/deactivate over hard delete.
- **Kanban / run state machine:** advancing updates status + column counts / stepper; finalize is gated behind a lock confirm; a locked run is read-only (admin unlock required, audited).
- **Toasts:** transient confirmation, auto-dismiss ~2.9s.
- **Animations:** subtle `translateY(6–8px)+fade` entrances (~0.16–0.2s ease) on screen/modal mount; skeleton shimmer for loading.
- **Accessibility:** full keyboard nav of tables/forms, visible focus, AA contrast both themes. Desktop-first, usable to tablet; wide tables scroll within their container.

## State Management
- `workspace` (hr/fac/pay/portal), `route`, `wsMenuOpen`.
- Selection/detail: `selectedEmployeeId`, `employeeTab`, `previewDocId`, `drawerTicketId`, `selectedRunId`.
- Flow state: `wizardStep` (1–4), `runState` (Draft/Review/Finalized/Paid), `revealed` set (which masked fields are shown), collections that mutate (`docsQueue`, `tickets`).
- Ephemeral UI: `toast`, `confirmDialog` (title/body/label/action), `rejectModalOpen`.
- Data fetching: replace the prototype's in-memory seed arrays with your API/data layer. Amounts, IDs, and audit entries should come from the backend (auth, RBAC, encrypted gov IDs, doc storage already exist per the brief).

## India-specific rules (apply throughout)
- ₹ with lakh/crore grouping (`₹12,50,000`, `₹1.6 Cr`, `₹71.4L`); IST timestamps; offices across Karnataka/Maharashtra/Telangana/Delhi; state-specific professional tax & holidays; statutory fields Aadhaar/PAN/UAN/PF/ESI; bank account + IFSC. Mask all sensitive identifiers by default.

## Assets
No external image/icon assets — the logo is a CSS composition (rounded primary tile + 3 dots), icons are simple CSS/geometry, charts are CSS/SVG. Reproduce with your icon set and charting lib. Fonts: IBM Plex Sans + IBM Plex Mono (Google Fonts).

## Files
- `Sutra.dc.html` — the complete interactive reference (all screens, flows, seed data). Open in a browser to explore; read the `Component` logic class inside for exact seed data, state transitions, and handler behavior.
