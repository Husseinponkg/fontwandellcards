import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { apiRequest } from './api.js'
import Brand from './components/Brand.jsx'
import { saveSession } from './session.js'

export default function Login() {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const location = useLocation()
  const navigate = useNavigate()
  const notice = location.state?.notice

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setLoading(true)
    try {
      const result = await apiRequest('/auth/login', {
        method: 'POST',
        body: JSON.stringify({ email, password }),
      })
      if (!result.token) throw new Error('The server did not return a sign-in token.')
      saveSession(result.token, email, 'tenant')
      document.cookie = `fontsmartcards_token=${result.token}; path=/; SameSite=Lax`
      navigate('/dashboard', { replace: true })
    } catch (requestError) {
      setError(requestError.message || 'Unable to sign in. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="auth-page">
      <header className="auth-header">
        <Brand />
        <Link className="text-link" to="/">Back to home <span aria-hidden="true">↗</span></Link>
      </header>
      <div className="auth-layout">
        <section className="auth-story">
          <p className="eyebrow"><span className="eyebrow-dot" /> Welcome back</p>
          <h1>Your next<br />great gathering<br /><em>starts here.</em></h1>
          <p>Pick up where you left off and make the next moment memorable.</p>
          <div className="auth-quote">
            <span aria-hidden="true">“</span>
            <p>Good things are better when shared.</p>
          </div>
        </section>

        <section className="auth-card">
          <div className="auth-card-heading">
            <span className="form-kicker">YOUR ACCOUNT</span>
            <h2>Log in</h2>
            <p>Enter your details to continue.</p>
          </div>
          {notice && <p className="form-success" role="status">{notice}</p>}
          {error && <p className="form-error" role="alert">{error}</p>}
          <form className="auth-form" onSubmit={handleSubmit}>
            <label htmlFor="login-email">Email address</label>
            <input
              id="login-email"
              type="email"
              name="email"
              autoComplete="email"
              placeholder="you@example.com"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              required
            />
            <div className="label-row">
              <label htmlFor="login-password">Password</label>
            </div>
            <input
              id="login-password"
              type="password"
              name="password"
              autoComplete="current-password"
              placeholder="Enter your password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              required
            />
            <button className="button button-dark auth-submit" type="submit" disabled={loading}>
              {loading ? 'Signing in…' : 'Log in'} <span aria-hidden="true">↗</span>
            </button>
          </form>
          <p className="auth-switch">New to FontSmart Cards? <Link to="/register">Create an account</Link></p>
          <p className="auth-footnote">By continuing, you agree to use your account responsibly.</p>
        </section>
      </div>
    </main>
  )
}
