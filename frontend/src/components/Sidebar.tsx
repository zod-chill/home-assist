import { useEffect, useState } from 'react'
import { CalendarDays, Radar, ShoppingCart, UtensilsCrossed, type LucideIcon } from 'lucide-react'
import { endpoints } from '../lib/api'
import type { PersonRead } from '../lib/types'
import type { View } from '../App'

/** Static fallback used when the API is down, mirroring the mockup. */
const FALLBACK_PEOPLE: PersonRead[] = [
  { id: 'jared', name: 'Jared', color: '', is_active: true },
  { id: 'jordan', name: 'Jordan', color: '', is_active: true },
]

const NAV_ITEMS: { view: View; label: string; icon: LucideIcon }[] = [
  { view: 'calendar', label: 'Calendar', icon: CalendarDays },
  { view: 'recipes', label: 'Recipes', icon: UtensilsCrossed },
  { view: 'shopping-list', label: 'Shopping list', icon: ShoppingCart },
  { view: 'topics', label: 'Topics', icon: Radar },
]

/** Theme avatar variant for a person, keyed off the seed names. */
function avatarVariant(name: string): string {
  const n = name.toLowerCase()
  if (n.includes('jared')) return 'jared'
  if (n.includes('jordan')) return 'jordan'
  return ''
}

/**
 * First letter, extended to two when another person shares the first letter,
 * so Jared → "J" and Jordan → "Jo" (Atelier theme rule).
 */
function initials(name: string, otherNames: string[]): string {
  const trimmed = name.trim()
  const first = trimmed.charAt(0).toUpperCase()
  if (otherNames.some((other) => other.trim().charAt(0).toUpperCase() === first)) {
    return trimmed.slice(0, 2)
  }
  return first
}

/** App sidebar: view nav plus the "two of you" people card. */
export function Sidebar({ view, onNavigate }: { view: View; onNavigate: (view: View) => void }) {
  const [people, setPeople] = useState<PersonRead[]>(FALLBACK_PEOPLE)

  useEffect(() => {
    let cancelled = false
    endpoints
      .people()
      .then((rows) => {
        if (!cancelled) setPeople(rows)
      })
      .catch((err: unknown) => {
        // API down — keep the fallback people.
        console.warn('people fetch failed, using fallback', err)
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
      <div className="side-card">
        <h3>The two of you</h3>
        <div className="people">
          {people.map((person) => {
            const otherNames = people.filter((p) => p.id !== person.id).map((p) => p.name)
            return (
              <div className="person" key={person.id}>
                <span className={`avatar ${avatarVariant(person.name)}`.trim()}>
                  {initials(person.name, otherNames)}
                </span>
              <span>
                {person.name}
                <br />
                <span className="person-role">
                  {person.name === 'Jared'
                    ? 'keeps the starter alive'
                    : person.name === 'Jordan'
                      ? 'runs the grocery list'
                      : ''}
                </span>
              </span>
            </div>
          )
          })}
        </div>
      </div>
    </aside>
  )
}
