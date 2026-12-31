# Home Assist — frontend

Vite 8 + React 18.3.1 + TypeScript app for home-assist: the vaporwave
theme — the only theme, `src/styles/themes/vaporwave.css`, imported first
in `src/main.tsx` — its Daylight/Lamplight mode toggle, and a typed fetch
client for the `/api/v1` API. Vitest runs the tests, oxlint the linter,
Tailwind 3 (preflight disabled) and lucide-react round out the stack.
Four views switch from the sidebar (no routing library; Calendar is the
default):

- **Calendar** — month grid (prev/next navigation, today highlighted),
  fetched from `GET /api/v1/calendar?start&end` for the visible month, and
  the single home for notifications: clicking a day opens a create modal
  locked to that day with a time-only picker; clicking a notification chip
  opens an edit modal with a combined date+time control (the day can
  change) plus delete behind a confirmation. Pre-flight validation: title
  required, scheduled time in the future, description required, at least
  one E.164 recipient, and an end date required when recurring.
  Notification events are visually distinct from personal events; empty
  days render the mockup's `.cal-empty` treatment, and out-of-month cells
  carry no chips, so events never leak across month boundaries.
- **Recipes** — a full-width grid of square cards (`.recipe-grid` /
  `.recipe-cell`: three across, two below 940px, one below 720px). Each
  card shows the recipe's thumbnail from `GET /api/v1/recipes/{id}/image`
  when `has_image` is true, otherwise a dashed placeholder chip carrying
  the recipe's initial, plus a quick add-to-list corner action (default 1
  serving). The toolbar "Add recipe" action opens the add-from-link form
  (`POST /api/v1/recipes/from-url`) in a portal modal. Clicking a card
  opens a detail portal modal: inline editing (the PATCH payload always
  carries the whole ingredient set because the backend replaces it
  wholesale), delete with confirmation, a servings count for adding to
  the shopping list, and a directions slideshow with Prev/Next and a
  "Step N of M" indicator — stored order preserved, blank lines dropped.
  "Add to shopping list" confirms with the returned list length, then
  pings the refresh bus.
- **Shopping list** — the flat shared item list in API order (oldest
  first), with an add-item form, done toggles, inline edits, single deletes
  with confirmation, bulk delete via per-row checkboxes with a header
  select-all and a "Delete selected (n)" button, and an "SMS my list"
  sender: the phone goes through an E.164 pre-flight, and the backend
  decides the SMS content (unchecked items only), so the client never
  filters. Quantity inputs step by 0.01 and are rounded to 2 decimals
  before submit; displayed quantities never exceed 2 decimals.
- **Topics** — the scheduled-search dashboard: each row carries the name,
  query, a tolerance badge (low/moderate/high), the interval, an enabled
  toggle, and the next run ("not scheduled" when due). The create form
  validates name, query, and a whole-hour interval of 1–720 before
  `POST /api/v1/topics`; **Run now** posts to `/topics/{id}/run` and
  reports the searched/stored/duplicate/filtered counts inline (keyed by
  topic, so the note survives the post-run reload) and as a toast. Rows
  edit tolerance/interval/enabled inline (PATCH) and delete behind a
  confirm bar. Picking a row loads its summaries from
  `GET /topics/{id}/summaries` — title, source, clickable link, relevance
  badge (hot glow at ≥ 0.8), timestamp — with an empty note when none are
  stored yet. The list card sits left; the create form and summaries
  panel stack right.

The standalone Notifications view is gone — `NotificationsScreen.tsx`, its
sidebar item, and its route were removed; the calendar above is the only
place notifications are created, edited, or deleted.

The views stay in sync through a tiny refresh bus (`src/lib/refresh.ts`):
each screen subscribes: Calendar and Recipes use `subscribeRefresh`, and
their successful creates/deletes call `notifyRefresh`, so both refetch.

See the [root README](../README.md) for the full project docs.

## Components & structure

- `src/components/Toast.tsx` — `ToastHost`, mounted once in `App.tsx`
  outside the keyed view wrapper; renders the stacked toasts.
- `src/components/toastStore.ts` — the toast store: `pushToast` /
  `dismissToast` / `useToastList`, with the `ToastKind` and `ToastItem`
  types. Screens raise toasts on successful and failed mutations.
- `src/components/Skeleton.tsx` — shimmer placeholder (`rows`, `height`,
  `className` props). All four screens carry an explicit `loading` flag
  and show skeletons during their first fetch.
- Icons come from `lucide-react`, named imports only (never barrel or
  namespace imports). The sidebar nav items use `CalendarDays`,
  `UtensilsCrossed`, `ShoppingCart`, and `Radar` (Topics) at size 16.

## Theme & styles

- **Vaporwave** is the active theme: `src/styles/themes/vaporwave.css`,
  imported first in `src/main.tsx`. It is the single source of truth for
  every design token and component class — components reference tokens only
  (`var(--...)`), never raw hex. The root-level `themes/*.css` files are
  mockup sources the app never reads.
- Styles layer in exactly this order in `src/main.tsx`: vaporwave theme →
  `src/styles/motion.css` (the `--motion-*` timing tokens and `--vw-ease`,
  keyframes for toast-in/out, the skeleton shimmer, the slideshow step-in,
  the ambient scanline/checker drift and the brand flicker, plus the
  reduced-motion override) → `src/styles/app.css` →
  `src/styles/tailwind.css` (the Tailwind entry, last, with preflight
  disabled in `frontend/tailwind.config.js` so utilities never reset the
  theme).
- `src/styles/app.css` holds app-shell **geometry** only (layout, grids,
  calendar, spacing); color, radius, shadow and font come from the theme.
  Two token-referencing exceptions are allowed: the `.avatar` background
  fallback and the small-screen `.cal-day` radius.
- Palette — light: daytime vapor, pale lavender ground `--bg #ece4fb`,
  surfaces `#f7f2ff`, deepened teal `--primary #0b7c70` and hot magenta
  `--accent #c2186e`, flat (no glow). Dark: neon void `--bg #0b0618`,
  surfaces `#1e1040`, neon aqua `--primary #64f4e0` and magenta
  `--accent #ff2e97`, plus a soft neon halo (`--glow`). Person colors:
  person-a peach `#ffb8a5` (dark) / burnt peach `#9c4d16` (light);
  person-b cyan `#2de2e6` (dark) / deepened cyan `#0e6e73` (light).
- Type: VT323 (display), IBM Plex Mono (mono/UI accents) and Inter
  (body), linked from `index.html`.
  Mode is `document.documentElement.dataset.mode`, persisted by
  `src/components/Topbar.tsx` under `ha-homeassist-mode` and re-applied by
  the inline script in `index.html` before first paint.
- The sidebar nav pills are shrunk to fit the icons: `padding: 6px 10px` /
  `font-size: 13px` in `themes/vaporwave.css`, tightened to `6px 9px` at 940px
  in `app.css`.
- Shopping list uses `.grid-2.split` (1.35fr content / 1fr form), collapsing
  to one column below 720px; recipes use the full-width `.recipe-grid` card
  grid (three across, two below 940px, one below 720px).
- `.item-check` keeps a 20px visual box with a 32px `::before` hit-area
  overlay, so the checkbox stays visually light but easy to tap.

## Development

Requires Node.js (and the backend for real data — the sidebar falls back to
static people when the API is down).

```bash
npm install
npm run dev        # Vite dev server on http://localhost:5173
```

Or from the repo root: `make frontend-dev`. The dev server proxies `/api`
to `http://localhost:8000` (`vite.config.ts`), so run `make dev` alongside
it. Production is nginx (`nginx.conf`) serving `dist/` with SPA fallback
(`try_files $uri $uri/ /index.html`) and `/api/` proxied to the backend
container, so one origin covers everything.

## Scripts

- `dev` — Vite dev server with HMR
- `build` — type-check (`tsc -b`), then build for production into `dist/`
- `typecheck` — `tsc --noEmit`
- `lint` — oxlint
- `test` — vitest

The frontend gate, from `frontend/`:

```bash
export PATH="$HOME/.local/nodejs/bin:$PATH"   # if node is not on PATH
npm test && npm run typecheck && npm run lint
```

Lint currently reports exactly five `react(set-state-in-effect)`
warnings (RecipesScreen, CalendarScreen, ShoppingListScreen, and two in
TopicsScreen) — known and out of scope.
