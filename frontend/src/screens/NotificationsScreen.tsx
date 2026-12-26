/** Notifications view — static stub; task 10 implements the real screen. */
export function NotificationsScreen() {
  return (
    <section className="section">
      <div className="section-head">
        <div>
          <div className="section-kicker">Push</div>
          <h1 className="section-title">Notifications</h1>
        </div>
        <p className="section-sub">What each of you gets, and where.</p>
      </div>
      <div className="section-body">
        <div className="card">
          <p>
            Notification content lands in the next task — it will read <code>GET /api/v1/notifications</code>.
          </p>
        </div>
      </div>
    </section>
  )
}
