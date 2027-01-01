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
            <h2>Payment approval required</h2>
            <p>Your package payment must be approved before card sending is enabled.</p>
            <p>
              <strong>Package SMS credits:</strong> {access.sms_credits ?? access.card_credits ?? 0}
              {' | '}
              <strong>Package WhatsApp credits:</strong> {access.whatsapp_credits ?? 0}
            </p>
            <p><strong>Rule:</strong> 1 credit = 1 message sent to 1 recipient.</p>
            <p><strong>Latest order:</strong> {access.latest_order?.status || 'none'} | <strong>Latest payment:</strong> {access.latest_payment?.status || 'none'}</p>
            <p className="hint">Return here after your payment is approved. This page does not redirect to the payment area.</p>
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
