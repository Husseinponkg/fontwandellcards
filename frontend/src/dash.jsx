import { Link, useNavigate } from 'react-router-dom'
import Brand from './components/Brand.jsx'
import { clearSession, getEmail } from './session.js'

export default function Dash() {
  const navigate = useNavigate()
  const email = getEmail()

  function signOut() {
    clearSession()
    navigate('/', { replace: true })
  }

  return (
    <div className="workspace-page">
      <header className="workspace-header">
        <Brand />
        <nav className="workspace-nav" aria-label="Dashboard navigation">
          <Link className="workspace-active" to="/dashboard">Overview</Link>
          <Link to="/rsvps">RSVPs</Link>
          <Link to="/card">Card maker</Link>
          <Link to="/package-pay">Package & payment</Link>
        </nav>
        <div className="account-menu">
          <span className="account-avatar" aria-hidden="true">{email.charAt(0).toUpperCase() || 'F'}</span>
          <span className="account-email">{email}</span>
          <button type="button" className="button button-outline button-small" onClick={signOut}>Log out</button>
        </div>
      </header>

      <main className="dashboard-main">
        <div className="dashboard-greeting">
          <div>
            <p className="eyebrow">YOUR CREATIVE SPACE</p>
            <h1>Welcome back<span className="heading-period">.</span></h1>
            <p className="dashboard-subtitle">A little planning makes a moment last forever.</p>
          </div>
          <Link className="button button-dark" to="/card">＋ Create a card</Link>
        </div>

        <section className="dashboard-hero">
          <div className="dashboard-hero-copy">
            <span className="hero-label">THE GOOD THINGS START HERE</span>
            <h2>Make the invite<br />part of the memory.</h2>
            <p>Design an invitation or contribution card, send it to your guests, and collect their replies.</p>
            <Link className="button button-light" to="/card">Open card maker <span aria-hidden="true">↗</span></Link>
          </div>
          <div className="dashboard-hero-art" aria-hidden="true">
            <div className="dash-card dash-card-back" />
            <div className="dash-card dash-card-front">
              <span>YOU’RE INVITED</span>
              <b>Celebrate<br />together</b>
              <i>✳</i>
              <small>MAKE A MOMENT OF IT</small>
            </div>
            <span className="dash-spark dash-spark-one">✦</span>
            <span className="dash-spark dash-spark-two">✳</span>
          </div>
        </section>

        <section className="dashboard-bottom">
          <div className="dashboard-section-heading">
            <div><p className="eyebrow">GET STARTED</p><h2>Your next steps</h2></div>
          </div>
          <div className="action-grid">
            <Link className="action-card" to="/card">
              <span className="action-icon action-icon-lime">✳</span>
              <span className="action-card-copy"><b>Create an invitation</b><small>Share your event details beautifully.</small></span>
              <span className="action-arrow" aria-hidden="true">↗</span>
            </Link>
            <Link className="action-card" to="/card">
              <span className="action-icon action-icon-peach">↗</span>
              <span className="action-card-copy"><b>Make a contribution card</b><small>Share payment and contribution details.</small></span>
              <span className="action-arrow" aria-hidden="true">↗</span>
            </Link>
          </div>
        </section>
      </main>
      <footer className="workspace-footer"><span>FontSmart Cards</span><span>Make every moment count.</span></footer>
    </div>
  )
}
