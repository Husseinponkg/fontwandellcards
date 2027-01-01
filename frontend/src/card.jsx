import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { apiRequest, apiUrl } from './api.js'
import Brand from './components/Brand.jsx'
import { getToken } from './session.js'

export default function Card() {
  const editorUrl = `${apiUrl('/cards/')}?studio=202701011345`
  const frameRef = useRef(null)
  const [access, setAccess] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    apiRequest('/payments/access/my', { headers: { Authorization: `Bearer ${getToken()}` } })
      .then(setAccess)
      .catch((e) => setError(e.message || 'Failed to check payment access'))
  }, [])

  function passSessionToEditor() {
    frameRef.current?.contentWindow?.postMessage(
      { type: 'fontsmartcards:auth', token: getToken() },
      window.location.origin,
    )
  }

  return (
    <div className="editor-page">
      <header className="workspace-header editor-header">
        <Brand />
        <nav className="workspace-nav">
          <Link to="/dashboard">← Dashboard</Link>
          <Link to="/rsvps">RSVPs</Link>
          <span className="workspace-active">Card maker</span>
        </nav>
        <a className="button button-outline button-small" href={editorUrl} target="_blank" rel="noreferrer">
          Open in new tab ↗
        </a>
      </header>
      <main className="editor-main">
        <div className="editor-heading">
          <div>
            <p className="eyebrow">YOUR NEXT MOMENT</p>
            <h1>Make a card<span className="heading-period">.</span></h1>
          </div>
          <p>Design your invite, preview it, then share it with your guests.</p>
        </div>
        {error && <p className="form-error">{error}</p>}
        {access && !access.can_send ? (
          <div className="rsvp-records-section" style={{padding:24}}>
            <h2>Payment required before card creation/sending</h2>
            <p>Buy a package and pay using the admin till number. After admin confirms payment, you will get card credits.</p>
            <p><strong>Your credits:</strong> {access.card_credits ?? 0} | <strong>Rule:</strong> 1 credit = 1 card send (1500 TZS, covers SMS/WhatsApp).</p>
            <p><strong>Latest order:</strong> {access.latest_order?.status || 'none'} | <strong>Latest payment:</strong> {access.latest_payment?.status || 'none'}</p>
            <Link className="button button-dark" to="/package-pay">Go to Package & Payment</Link>
          </div>
        ) : (
          <iframe
            ref={frameRef}
            className="card-editor-frame"
            src={editorUrl}
            title="Invitation and contribution card maker"
            onLoad={passSessionToEditor}
          />
        )}
      </main>
    </div>
  )
}
