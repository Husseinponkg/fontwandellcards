import { useRef } from 'react'
import { Link } from 'react-router-dom'
import { apiUrl } from './api.js'
import Brand from './components/Brand.jsx'
import { getToken } from './session.js'

export default function Card() {
  const editorUrl = apiUrl('/cards/')
  const frameRef = useRef(null)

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
        <iframe
          ref={frameRef}
          className="card-editor-frame"
          src={editorUrl}
          title="Invitation and contribution card maker"
          onLoad={passSessionToEditor}
        />
      </main>
    </div>
  )
}
