import { useState } from 'react'

const MODE_STORAGE_KEY = 'ha-homeassist-mode'

type Mode = 'light' | 'dark'

function currentMode(): Mode {
  return document.documentElement.dataset.mode === 'dark' ? 'dark' : 'light'
}

const TODAY = new Date().toLocaleDateString('en-US', {
  weekday: 'long',
  month: 'short',
  day: 'numeric',
})

/** App topbar: brand, current date, and the Daylight/Lamplight mode toggle. */
export function Topbar() {
  const [mode, setMode] = useState<Mode>(currentMode)

  function toggleMode() {
    const next: Mode = mode === 'dark' ? 'light' : 'dark'
    setMode(next)
    document.documentElement.dataset.mode = next
    try {
      localStorage.setItem(MODE_STORAGE_KEY, next)
    } catch {
      // Storage unavailable (private mode) — the toggle still works for this session.
    }
  }

  return (
    <header className="topbar">
      <div className="topbar-inner">
        <div className="brand">
          <span className="brand-mark">
            <svg
              width="22"
              height="22"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.7"
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              <circle cx="12" cy="12" r="9" />
              <circle cx="12" cy="12" r="5.2" />
              <circle cx="12" cy="12" r="1.6" />
              <path d="M12 3v2.4" />
            </svg>
          </span>
          <span className="brand-name">Home Assist</span>
          <span className="brand-sub">Jared &amp; Jordan</span>
        </div>
        <div className="topbar-spacer" />
        <span className="topbar-date">{TODAY}</span>
        <button
          className="mode-btn"
          type="button"
          onClick={toggleMode}
          aria-label={mode === 'dark' ? 'Switch to daylight mode' : 'Switch to lamplight mode'}
        >
          <span className="mode-icons">
            <svg
              className="i-sun"
              width="15"
              height="15"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              aria-hidden="true"
            >
              <circle cx="12" cy="12" r="4" />
              <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
            </svg>
            <svg
              className="i-moon"
              width="15"
              height="15"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              <path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z" />
            </svg>
          </span>
          <span>{mode === 'dark' ? 'Lamplight' : 'Daylight'}</span>
        </button>
      </div>
    </header>
  )
}
