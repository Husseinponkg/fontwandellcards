import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { apiRequest } from './api.js'
import Brand from './components/Brand.jsx'

export default function Register() {
  const [form, setForm] = useState({ name: '', email: '', phone: '', password: '' })
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const navigate = useNavigate()

  function updateField(event) {
    setForm((current) => ({ ...current, [event.target.name]: event.target.value }))
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setLoading(true)
    try {
      const result = await apiRequest('/auth/register', {
        method: 'POST',
        body: JSON.stringify(form),
      })
      navigate('/login', {
        replace: true,
        state: { notice: result.message || 'Account created. You can now log in.' },
      })
    } catch (requestError) {
      setError(requestError.message || 'Unable to create your account. Please try again.')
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
      <div className="auth-layout register-layout">
        <section className="auth-story">
          <p className="eyebrow"><span className="eyebrow-dot" /> Make room for a good moment</p>
          <h1>Start with a<br />hello. Celebrate<br /><em>everything.</em></h1>
          <p>Set up your space and make invitations that feel like you.</p>
          <div className="register-points">
            <span><b>✳</b> Personal invitations</span>
            <span><b>✳</b> Simple sharing by SMS</span>
            <span><b>✳</b> Guest responses in one place</span>
          </div>
        </section>

        <section className="auth-card">
          <div className="auth-card-heading">
            <span className="form-kicker">GET STARTED</span>
            <h2>Create your account</h2>
            <p>It only takes a moment.</p>
          </div>
          {error && <p className="form-error" role="alert">{error}</p>}
          <form className="auth-form" onSubmit={handleSubmit}>
            <label htmlFor="register-name">Your name</label>
            <input
              id="register-name"
              name="name"
              autoComplete="name"
              placeholder="Amina Mushi"
              value={form.name}
              onChange={updateField}
              required
            />
            <label htmlFor="register-email">Email address</label>
            <input
              id="register-email"
              type="email"
              name="email"
              autoComplete="email"
              placeholder="you@example.com"
              value={form.email}
              onChange={updateField}
              required
            />
            <label htmlFor="register-phone">Phone number</label>
            <input
              id="register-phone"
              type="tel"
              name="phone"
              autoComplete="tel"
              placeholder="+255 7XX XXX XXX"
              value={form.phone}
              onChange={updateField}
              required
            />
            <label htmlFor="register-password">Password</label>
            <input
              id="register-password"
              type="password"
              name="password"
              autoComplete="new-password"
              placeholder="Choose a password"
              value={form.password}
              onChange={updateField}
              required
            />
            <button className="button button-dark auth-submit" type="submit" disabled={loading}>
              {loading ? 'Creating account…' : 'Create account'} <span aria-hidden="true">↗</span>
            </button>
          </form>
          <p className="auth-switch">Already have an account? <Link to="/login">Log in</Link></p>
        </section>
      </div>
    </main>
  )
}
