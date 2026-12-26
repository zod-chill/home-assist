/** Calendar view — static stub; task 10 implements the real screen. */
export function CalendarScreen() {
  return (
    <section className="section">
      <div className="section-head">
        <div>
          <div className="section-kicker">Schedule</div>
          <h1 className="section-title">Calendar</h1>
        </div>
        <p className="section-sub">The week, as the API sees it.</p>
      </div>
      <div className="section-body">
        <div className="card">
          <p>Calendar content lands in the next task — it will read <code>GET /api/v1/calendar</code>.</p>
        </div>
      </div>
    </section>
  )
}
