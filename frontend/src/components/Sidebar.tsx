import { useEffect, useState } from 'react'
import { CalendarDays, Radar, ShoppingCart, UtensilsCrossed, type LucideIcon } from 'lucide-react'
import { endpoints } from '../lib/api'
import { personVariant } from '../lib/people'
import type { PersonRead } from '../lib/types'
import type { View } from '../App'

const NAV_ITEMS: { view: View; label: string; icon: LucideIcon }[] = [
  { view: 'calendar', label: 'Calendar', icon: CalendarDays },
  { view: 'recipes', label: 'Recipes', icon: UtensilsCrossed },
  { view: 'shopping-list', label: 'Shopping list', icon: ShoppingCart },
  { view: 'topics', label: 'Topics', icon: Radar },
]

/**
 * First letter, extended to two when another person shares the first letter,
 * so two people whose names start with the same letter stay distinguishable.
 */
function initials(name: string, otherNames: string[]): string {
  const trimmed = name.trim()
  const first = trimmed.charAt(0).toUpperCase()
  if (otherNames.some((other) => other.trim().charAt(0).toUpperCase() === first)) {
    return trimmed.slice(0, 2)
  }
  return first
}

/** App sidebar: view nav plus the people card fed by `GET /people`. */
export function Sidebar({ view, onNavigate }: { view: View; onNavigate: (view: View) => void }) {
  const [people, setPeople] = useState<PersonRead[]>([])

  useEffect(() => {
    let cancelled = false
    endpoints
      .people()
      .then((rows) => {
        if (!cancelled) setPeople(rows)
      })
      .catch((err: unknown) => {
        // API down — the people card stays hidden until the next mount.
        console.warn('people fetch failed', err)
      })
    return () => {
      cancelled = true
    }
  }, [])

  return (
    <aside className="sidebar">
      <nav className="nav" aria-label="Views">
        {NAV_ITEMS.map((item) => (
          <a
            key={item.view}
            href={`#${item.view}`}
            className={view === item.view ? 'active' : undefined}
            onClick={(e) => {
              e.preventDefault()
              onNavigate(item.view)
            }}
          >
            <item.icon size={16} aria-hidden="true" />
            {item.label}
          </a>
        ))}
      </nav>
      {people.length > 0 && (
        <div className="side-card">
          <h3>The two of you</h3>
          <div className="people">
            {people.map((person, index) => {
              const otherNames = people
                .filter((p) => p.id !== person.id)
                .map((p) => p.name)
              return (
                <div className="person" key={person.id}>
                  <span className={`avatar ${personVariant(index)}`.trim()}>
                    {initials(person.name, otherNames)}
                  </span>
                  <span>{person.name}</span>
                </div>
              )
            })}
          </div>
        </div>
      )}
    </aside>
  )
}
