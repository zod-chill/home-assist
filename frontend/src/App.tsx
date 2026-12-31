import { useState } from 'react'
import { Topbar } from './components/Topbar'
import { Sidebar } from './components/Sidebar'
import { ToastHost } from './components/Toast'
import { CalendarScreen } from './screens/CalendarScreen'
import { RecipesScreen } from './screens/RecipesScreen'
import { ShoppingListScreen } from './screens/ShoppingListScreen'
import { TopicsScreen } from './screens/TopicsScreen'

/** The views the shell switches between (no routing library). */
export type View = 'calendar' | 'recipes' | 'shopping-list' | 'topics'

function App() {
  const [view, setView] = useState<View>('calendar')

  return (
    <>
      <Topbar />
      <div className="layout">
        <Sidebar view={view} onNavigate={setView} />
        <main className="content">
          <div key={view} className="view-enter">
            {view === 'calendar' ? (
              <CalendarScreen />
            ) : view === 'recipes' ? (
              <RecipesScreen />
            ) : view === 'shopping-list' ? (
              <ShoppingListScreen />
            ) : (
              <TopicsScreen />
            )}
          </div>
        </main>
      </div>
      {/* toast stack lives outside the keyed wrapper so toasts survive
          view switches; mounted exactly once here */}
      <ToastHost />
    </>
  )
}

export default App