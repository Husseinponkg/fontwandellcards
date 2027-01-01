import { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { apiRequest, apiUrl } from './api.js'
import Brand from './components/Brand.jsx'
import { clearSession, getEmail, getToken } from './session.js'

export default function Rsvps() {
  const navigate = useNavigate()
  const email = getEmail()
  const [report, setReport] = useState(null)
  const [filter, setFilter] = useState('all')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [exporting, setExporting] = useState(false)
  const [deletingRecord, setDeletingRecord] = useState('')
  const [refreshKey, setRefreshKey] = useState(0)

  const [access, setAccess] = useState(null)
  useEffect(() => {
    let active = true
    apiRequest('/payments/access/my', { headers: { Authorization: `Bearer ${getToken()}` } })
      .then((r) => { if (active) setAccess(r) })
      .catch(() => {})
    apiRequest('/cards/tenant/rsvps', {
      headers: { Authorization: `Bearer ${getToken()}` },
    })
      .then((result) => {
        if (active) setReport(result)
      })
      .catch((requestError) => {
        if (active) setError(requestError.message || 'Could not load RSVP records.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [refreshKey])

  const records = useMemo(() => {
    const allRecords = report?.records || []
    if (filter === 'attending') return allRecords.filter((row) => row.response === 'attending')
    if (filter === 'declined') return allRecords.filter((row) => row.response === 'declined')
    return allRecords
  }, [filter, report])

  function signOut() {
    clearSession()
    navigate('/', { replace: true })
  }

  function refreshRecords() {
    setLoading(true)
    setError('')
    setRefreshKey((current) => current + 1)
  }

  async function deleteRecord(record) {
    const recordKey = `${record.record_source}:${record.record_id}`
    if (!window.confirm('Permanently remove this RSVP response? The invitation will remain.')) return

    setDeletingRecord(recordKey)
    setError('')
    try {
      await apiRequest(`/cards/tenant/rsvps/${record.record_source}/${record.record_id}`, {
        method: 'DELETE',
        headers: { Authorization: `Bearer ${getToken()}` },
      })
      refreshRecords()
    } catch (requestError) {
      setError(requestError.message || 'Could not delete the RSVP response.')
    } finally {
      setDeletingRecord('')
    }
  }

  async function exportRecords() {
    setExporting(true)
    setError('')
    try {
      const response = await fetch(apiUrl('/cards/tenant/rsvps.xlsx'), {
        headers: { Authorization: `Bearer ${getToken()}` },
      })
      if (!response.ok) {
        const payload = await response.json()
        throw new Error(payload.detail || `Export failed (${response.status}).`)
      }
      const objectUrl = URL.createObjectURL(await response.blob())
      const link = document.createElement('a')
      link.href = objectUrl
      link.download = 'rsvp-records.xlsx'
      document.body.appendChild(link)
      link.click()
      link.remove()
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000)
    } catch (requestError) {
      setError(requestError.message || 'Could not export RSVP records.')
    } finally {
      setExporting(false)
    }
  }

  const summary = report?.summary || { total: 0, attending: 0, not_attending: 0 }

  return (
    <div className="workspace-page">
      <header className="workspace-header">
        <Brand />
        <nav className="workspace-nav" aria-label="Dashboard navigation">
          <Link to="/dashboard">Overview</Link>
          <Link className="workspace-active" to="/rsvps">RSVPs</Link>
          <Link to="/card">Card maker</Link>
        </nav>
        <div className="account-menu">
          <span className="account-avatar" aria-hidden="true">{email.charAt(0).toUpperCase() || 'F'}</span>
          <span className="account-email">{email}</span>
          <button type="button" className="button button-outline button-small" onClick={signOut}>Log out</button>
        </div>
      </header>

      <main className="rsvp-dashboard-main">
        <div className="rsvp-page-heading">
          <div>
            <p className="eyebrow">YOUR GUESTS</p>
            <h1>RSVP overview<span className="heading-period">.</span></h1>
            <p>View the latest attendance replies for your cards.</p>
          </div>
          <div className="rsvp-page-actions">
            <button
              type="button"
              className="button button-outline"
              onClick={refreshRecords}
              disabled={loading}
            >
              Refresh
            </button>
            <button
              type="button"
              className="button button-dark"
              onClick={exportRecords}
              disabled={exporting || loading || summary.total === 0}
            >
              {exporting ? 'Preparing Excel…' : 'Download Excel'}
            </button>
          </div>
        </div>

        {error && <p className="form-error rsvp-error" role="alert">{error}</p>}
        {access && !access.has_access ? (
          <div className="rsvp-records-section" style={{padding:24}}>
            <h2>Payment approval required</h2>
            <p>Buy a package and pay by admin till number. After admin confirms payment, you can access card creation, sending, and RSVPs.</p>
            <p><strong>Package SMS credits:</strong> {access.sms_credits ?? access.card_credits ?? 0} | <strong>Package WhatsApp credits:</strong> {access.whatsapp_credits ?? 0} | <strong>Latest order:</strong> {access.latest_order?.status || 'none'} | <strong>Latest payment:</strong> {access.latest_payment?.status || 'none'}</p>
            <Link className="button button-dark" to="/package-pay">Go to Package & Payment</Link>
          </div>
        ) : (
        <>
        <section className="rsvp-summary" aria-label="RSVP totals">
          <article className="rsvp-summary-card">
            <span>Total replies</span>
            <strong>{loading ? '—' : summary.total}</strong>
          </article>
          <article className="rsvp-summary-card rsvp-summary-attending">
            <span>Attending</span>
            <strong>{loading ? '—' : summary.attending}</strong>
          </article>
          <article className="rsvp-summary-card rsvp-summary-declined">
            <span>Not attending</span>
            <strong>{loading ? '—' : summary.not_attending}</strong>
          </article>
        </section>

        <section className="rsvp-records-section">
          <div className="rsvp-records-heading">
            <div>
              <h2>Guest responses</h2>
              <p>Only your tenant account’s card replies are shown.</p>
            </div>
            <label className="rsvp-filter">
              <span>Filter</span>
              <select value={filter} onChange={(event) => setFilter(event.target.value)}>
                <option value="all">All replies</option>
                <option value="attending">Attending</option>
                <option value="declined">Not attending</option>
              </select>
            </label>
          </div>

          {loading ? (
            <p className="rsvp-empty" role="status">Loading RSVP records…</p>
          ) : records.length === 0 ? (
            <p className="rsvp-empty">
              {summary.total === 0 ? 'No RSVP replies have been recorded yet.' : 'No replies match this filter.'}
            </p>
          ) : (
            <div className="rsvp-table-scroll">
              <table className="rsvp-table">
                <thead>
                  <tr>
                    <th>Event</th>
                    <th>Guest</th>
                    <th>Phone</th>
                    <th>Response</th>
                    <th>Message</th>
                    <th>Received</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {records.map((record) => (
                    <tr key={`${record.record_source}:${record.record_id}`}>
                      <td>{record.event || 'Untitled event'}</td>
                      <td>{record.name}</td>
                      <td>{record.phone}</td>
                      <td>
                        <span className={`rsvp-status rsvp-status-${record.response}`}>
                          {record.response === 'attending' ? 'Attending' : 'Not attending'}
                        </span>
                      </td>
                      <td>{record.message || '—'}</td>
                      <td>{record.responded_at || '—'}</td>
                      <td>
                        <button
                          type="button"
                          className="button button-outline button-small rsvp-delete-button"
                          onClick={() => deleteRecord(record)}
                          disabled={Boolean(deletingRecord)}
                        >
                          {deletingRecord === `${record.record_source}:${record.record_id}` ? 'Deleting…' : 'Delete'}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
        </>
        )}
      </main>
      <footer className="workspace-footer"><span>FontSmart Cards</span><span>Make every moment count.</span></footer>
    </div>
  )
}
