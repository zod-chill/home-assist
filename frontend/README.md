# Home Assist — frontend

Vite + React 18 + TypeScript app for home-assist: the Timber theme,
Daylight/Lamplight mode toggle, and a typed fetch client for the `/api/v1`
API. Three views switch from the sidebar (no routing library; Calendar is
the default):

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

The standalone Notifications view is gone — `NotificationsScreen.tsx`, its
sidebar item, and its route were removed; the calendar above is the only
place notifications are created, edited, or deleted.

The views stay in sync through a tiny refresh bus (`src/lib/refresh.ts`):
each screen subscribes with `subscribeRefresh`, and successful
creates/deletes call `notifyRefresh`, so both refetch.

See the [root README](../README.md) for the full project docs.

## Components & structure

- `src/components/Toast.tsx` — `ToastHost`, mounted once in `App.tsx`
  outside the keyed view wrapper; renders the stacked toasts.
- `src/components/toastStore.ts` — the toast store: `pushToast` /
  `dismissToast` / `useToastList`, with the `ToastKind` and `ToastItem`
  types. Screens raise toasts on successful and failed mutations.
- `src/components/Skeleton.tsx` — shimmer placeholder (`rows`, `height`,
  `className` props). All three screens carry an explicit `loading` flag
  and show skeletons during their first fetch.
- Icons come from `lucide-react`, named imports only (never barrel or
  namespace imports). The sidebar nav items use `CalendarDays`,
  `UtensilsCrossed`, and `ShoppingCart` at size 16.

## Theme & styles

- **Timber** is the active theme: `src/styles/themes/timber.css`, imported
  first in `src/main.tsx`. It is the single source of truth for every design
  token and component class — components reference tokens only
  (`var(--...)`), never raw hex. The unused `themes/atelier.css` alternative
  stays in the tree for CSS-import swaps; the root-level `themes/*.css`
  files are mockup sources the app never reads.
- Styles layer in exactly this order in `src/main.tsx`: timber theme →
  `src/styles/motion.css` (the `--motion-*` timing tokens, keyframes for
  toast-in/out, the skeleton shimmer, and the slideshow step-in, plus the
  reduced-motion override) → `src/styles/app.css` →
  `src/styles/tailwind.css` (the Tailwind entry, last, with preflight
  disabled in `frontend/tailwind.config.js` so utilities never reset the
  theme).
- `src/styles/app.css` holds app-shell **geometry** only (layout, grids,
  calendar, spacing); color, radius, shadow and font come from the theme.
  Two token-referencing exceptions are allowed: the `.avatar` background
  fallback and the small-screen `.cal-day` radius.
- Palette — light: parchment `--bg #f4ebd9`, warm surfaces, topaz
  `--primary #a5731c`, terracotta seal `--accent #b25b4e`, flat (no
  gradients, `--glow: none`). Dark: roasted walnut `--bg #261c12`, surfaces
  `#322718`, lantern amber `--primary #e3b14c` and `--accent #d98d6a`, plus
  an amber halo.
- Type: Bitter (display) and Spline Sans (body), linked from `index.html`.
  Mode is `document.documentElement.dataset.mode`, persisted by
  `src/components/Topbar.tsx` under `ha-homeassist-mode` and re-applied by
  the inline script in `index.html` before first paint.
- The sidebar nav pills are shrunk to fit the icons: `padding: 6px 10px` /
  `font-size: 13px` in `themes/timber.css`, tightened to `6px 9px` at 940px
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
it.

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

Lint currently reports exactly three pre-existing
`react(set-state-in-effect)` warnings (RecipesScreen, CalendarScreen,
ShoppingListScreen) — known and out of scope.
