# Design previews

Self-contained mockups of the real screens: shared calendar, grocery list,
recipe storage (including the future "paste a link → summarize → save →
add ingredients" flow), and notification settings.

- `conservatory.html`, `kiln.html`, `timber.html` — open directly in a browser.
  The markup is identical in all three; the only differences are the active
  theme CSS, the font link, the brand icon, and the spec footer.
- `demo.css` — layout geometry for the previews only (sidebar, grids,
  calendar, mode-toggle icon). It carries **no colors** — every visual comes
  from the theme file, so these previews are faithful to what React will
  render. `demo.css` is not shipped with the app.
- The **Daylight / Lamplight** button toggles dark mode; the choice is
  persisted in `localStorage` under `ha-<theme>-mode`.
- Demo data is Christmas week 2026 (today = Tue Dec 22).
