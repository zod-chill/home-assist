import { useState } from 'react'
import { Topbar } from './components/Topbar'
import { Sidebar } from './components/Sidebar'
import { CalendarScreen } from './screens/CalendarScreen'
import { NotificationsScreen } from './screens/NotificationsScreen'

/** The two views the shell switches between (no routing library). */
export type View = 'calendar' | 'notifications'

function App() {
  const [view, setView] = useState<View>('calendar')

  return (
    <>
      <Topbar />
      <div className="layout">
        <Sidebar view={view} onNavigate={setView} />
        <main className="content">
          {view === 'calendar' ? <CalendarScreen /> : <NotificationsScreen />}
        </main>
      </div>
    </>
  )
}

export default App
