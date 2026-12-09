import { Link } from 'react-router-dom'
import Brand from './components/Brand.jsx'
import { getToken, getRole } from './session.js'
import './App.css'

const features = [
  {
    number: '01',
    title: 'Make it yours',
    description: 'Build invitations and contribution cards with your event details and a style that fits.',
  },
  {
    number: '02',
    title: 'Reach every guest',
    description: 'Share a card link or send a regular SMS that works on basic phones too.',
  },
  {
    number: '03',
    title: 'Keep everyone in sync',
    description: 'Give guests a QR code to scan and a simple way to RSVP or send a note.',
  },
]

export default function Home() {
  const authenticated = Boolean(getToken()) && getRole() === 'tenant'

  return (
    <div className="home-page">
      <header className="site-header">
        <Brand />
        <nav className="site-nav" aria-label="Main navigation">
          <a href="#how-it-works">How it works</a>
          <Link className="nav-login" to={authenticated ? '/dashboard' : '/login'}>
            {authenticated ? 'Dashboard' : 'Log in'}
          </Link>
          <Link className="button button-small button-dark" to={authenticated ? '/card' : '/register'}>
            {authenticated ? 'Create a card' : 'Get started'}
          </Link>
         <Link className="nav-login" to="/admins">Admins</Link>

        </nav>
      </header>

      <main>
        <section className="hero-section">
          <div className="hero-copy">
            <p className="eyebrow"><span className="eyebrow-dot" /> Invitations made personal</p>
            <h1>Bring your people <em>together.</em></h1>
            <p className="hero-description">
              Create a beautiful invitation, share it by link or SMS, and hear back from every guest.
            </p>
            <div className="hero-actions">
              <Link className="button button-dark" to={authenticated ? '/card' : '/register'}>
                Create your first card <span aria-hidden="true">↗</span>
              </Link>
              <a className="text-link" href="#how-it-works">See how it works</a>
            </div>
            <div className="hero-note">
              <span className="note-icon" aria-hidden="true">✦</span>
              <span>Share with anyone — no app download needed.</span>
            </div>
          </div>

          <div className="hero-art" aria-label="Sample invitation card preview">
            <div className="art-orbit orbit-one" />
            <div className="art-orbit orbit-two" />
            <article className="preview-card">
              <div className="preview-card-top"><span>AN OCCASION TO CELEBRATE</span><span>✦</span></div>
              <div className="preview-card-content">
                <span className="preview-flower" aria-hidden="true">✳</span>
                <p className="preview-script">Together with joy</p>
                <h2>A day to<br />remember</h2>
                <div className="preview-rule" />
                <p className="preview-details">SATURDAY, 14 JUNE<br />DAR ES SALAAM</p>
                <span className="preview-card-bottom">YOU’RE INVITED</span>
              </div>
            </article>
            <div className="floating-tag"><span className="tag-dot" /> Your story, beautifully told</div>
            <div className="floating-stamp" aria-hidden="true">FS<br /><span>✦</span></div>
          </div>
        </section>

        <section className="feature-strip" id="how-it-works">
          <div className="section-intro">
            <p className="eyebrow">A little more thoughtful</p>
            <h2>Every detail, in one place.</h2>
          </div>
          <div className="feature-grid">
            {features.map((feature) => (
              <article className="feature-item" key={feature.number}>
                <span className="feature-number">{feature.number}</span>
                <h3>{feature.title}</h3>
                <p>{feature.description}</p>
              </article>
            ))}
          </div>
        </section>

        <section className="bottom-cta">
          <p>Have something worth celebrating?</p>
          <Link className="button button-light" to={authenticated ? '/card' : '/register'}>
            Let’s make your card <span aria-hidden="true">↗</span>
          </Link>
        </section>
      </main>
      <footer className="site-footer"><Brand /><span>Made for moments that matter.</span></footer>
    </div>
  )
}
