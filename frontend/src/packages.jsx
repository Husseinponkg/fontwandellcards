import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { apiRequest } from './api.js'
import Brand from './components/Brand.jsx'
import { getToken } from './session.js'

function authHeaders() {
  const token = getToken()
  return token ? { Authorization: `Bearer ${token}` } : {}
}

export default function PackagePay() {
  const [packages, setPackages] = useState([])
  const [accounts, setAccounts] = useState([])
  const [orders, setOrders] = useState([])
  const [access, setAccess] = useState(null)
  const [selectedPackage, setSelectedPackage] = useState(null)
  const [selectedAccount, setSelectedAccount] = useState('')
  const [order, setOrder] = useState(null)
  const [form, setForm] = useState({ payer_phone: '', payer_name: '', receipt_reference: '', amount_paid_tzs: '' })
  const [error, setError] = useState('')
  const [msg, setMsg] = useState('')
  const [loading, setLoading] = useState(false)

  async function load() {
    setError('')
    try {
      const [pkgs, accs, ords, acc] = await Promise.all([
        apiRequest('/package/packs'),
        apiRequest('/payments/accounts?active_only=true'),
        apiRequest('/payments/orders/my', { headers: authHeaders() }),
        apiRequest('/payments/access/my', { headers: authHeaders() }),
      ])
      setPackages(Array.isArray(pkgs) ? pkgs : [])
      setAccounts(Array.isArray(accs) ? accs : [])
      setOrders(Array.isArray(ords) ? ords : [])
      setAccess(acc)
    } catch (e) {
      setError(e.message || 'Failed to load payment info')
    }
  }

  useEffect(() => { load() }, [])

  async function choosePackage(pkg) {
    setError(''); setMsg(''); setLoading(true)
    try {
      const created = await apiRequest('/payments/orders', {
        method: 'POST',
        headers: authHeaders(),
        body: JSON.stringify({ package_id: pkg.id }),
      })
      setSelectedPackage(pkg)
      setOrder(created)
      setForm((f) => ({ ...f, amount_paid_tzs: String(pkg.price_tzs ?? created.total_amount_tzs ?? '') }))
      setMsg(`Order ${created.order_number} created. Pay using the till number below, then submit proof.`)
      await load()
    } catch (e) {
      setError(e.message || 'Failed to create order')
    } finally {
      setLoading(false)
    }
  }

  async function submitPayment(e) {
    e.preventDefault()
    setError(''); setMsg(''); setLoading(true)
    try {
      const acct = accounts.find((a) => String(a.id) === String(selectedAccount))
      if (!order) throw new Error('Select a package first')
      if (!acct) throw new Error('Select a payment till number')
      await apiRequest('/payments/submit', {
        method: 'POST',
        headers: authHeaders(),
        body: JSON.stringify({
          order_id: order.id,
          payment_account_id: acct.id,
          payment_channel: acct.payment_type,
          receipt_reference: form.receipt_reference,
          payer_phone: form.payer_phone,
          payer_name: form.payer_name || null,
          amount_paid_tzs: Number(form.amount_paid_tzs),
          receipt_screenshot_url: null,
        }),
      })
      setMsg('Payment submitted. Wait for admin approval. After approval you can create/send cards.')
      setForm({ payer_phone: '', payer_name: '', receipt_reference: '', amount_paid_tzs: '' })
      setSelectedAccount('')
      await load()
    } catch (e2) {
      setError(e2.message || 'Failed to submit payment')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="workspace-page">
      <header className="workspace-header">
        <Brand />
        <nav className="workspace-nav">
          <Link to="/dashboard">Dashboard</Link>
          <span className="workspace-active">Package & Payment</span>
        </nav>
      </header>
      <main className="rsvp-dashboard-main">
        <div className="rsvp-page-heading">
          <div>
            <p className="eyebrow">PAYMENT FIRST</p>
            <h1>Choose package<span className="heading-period">.</span></h1>
            <p>Pay by till number, submit proof, then wait for admin approval. Tenant SMS/card sends are limited by package credits (1 credit = 1 send). Admin NextSMS balance is separate.</p>
          </div>
        </div>

        {error && <p className="form-error">{error}</p>}
        {msg && <p style={{color:'#1a7f37'}}>{msg}</p>}

        <section className="rsvp-summary" aria-label="Access status">
          <article className="rsvp-summary-card">
            <span>Package SMS credits</span>
            <strong>{access ? access.sms_credits ?? access.card_credits : '—'}</strong>
          </article>
          <article className="rsvp-summary-card">
            <span>Package WhatsApp credits</span>
            <strong>{access ? access.whatsapp_credits ?? 0 : '—'}</strong>
          </article>
          <article className="rsvp-summary-card">
            <span>Access</span>
            <strong>{access?.has_access ? 'Approved' : 'Locked'}</strong>
          </article>
          <article className="rsvp-summary-card">
            <span>Latest order</span>
            <strong>{access?.latest_order?.status || 'None'}</strong>
          </article>
        </section>

        <section className="rsvp-records-section">
          <h2>1. Select a package</h2>
          <div className="table-wrapper">
            <table className="sms-table">
              <thead><tr><th>Name</th><th>Price (TZS)</th><th>Package SMS credits</th><th>Package WhatsApp credits</th><th>Action</th></tr></thead>
              <tbody>
                {packages.length === 0 ? <tr><td colSpan="5">No packages found.</td></tr> : packages.map((p) => (
                  <tr key={p.id}>
                    <td>{p.name}</td><td>{Number(p.price_tzs||0).toLocaleString()}</td><td>{p.sms_credits}</td><td>{p.whatsapp_credits}</td>
                    <td><button className="button button-dark button-small" disabled={loading} onClick={() => choosePackage(p)}>Buy / Pay</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="rsvp-records-section" style={{marginTop:24}}>
          <h2>2. Pay via till number</h2>
          <p>Select an admin till number, make payment manually, then submit the reference below.</p>
          <div className="table-wrapper">
            <table className="sms-table">
              <thead><tr><th>Type</th><th>Network</th><th>Till/Number</th><th>Account name</th><th>Instructions</th><th>Select</th></tr></thead>
              <tbody>
                {accounts.length === 0 ? <tr><td colSpan="6">No payment account configured by admin yet.</td></tr> : accounts.map((a) => (
                  <tr key={a.id}>
                    <td>{a.payment_type}</td><td>{a.network_or_provider}</td><td>{a.till_number}</td><td>{a.account_name}</td><td>{a.ussd_instructions || '-'}</td>
                    <td><input type="radio" name="acct" checked={String(selectedAccount)===String(a.id)} onChange={() => setSelectedAccount(String(a.id))} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <form className="auth-form" onSubmit={submitPayment} style={{maxWidth:520, marginTop:16}}>
            <label>Order</label>
            <input className="form-input" value={order ? `${order.order_number} (TZS ${order.total_amount_tzs})` : 'Select package first'} readOnly />
            <label>Payer phone</label>
            <input className="form-input" value={form.payer_phone} onChange={(e)=>setForm({...form,payer_phone:e.target.value})} required />
            <label>Payer name</label>
            <input className="form-input" value={form.payer_name} onChange={(e)=>setForm({...form,payer_name:e.target.value})} />
            <label>Receipt/reference number</label>
            <input className="form-input" value={form.receipt_reference} onChange={(e)=>setForm({...form,receipt_reference:e.target.value})} required />
            <label>Amount paid (TZS)</label>
            <input className="form-input" type="number" min="1" value={form.amount_paid_tzs} onChange={(e)=>setForm({...form,amount_paid_tzs:e.target.value})} required />
            <button className="button button-dark" disabled={loading || !order} type="submit">{loading ? 'Submitting...' : 'I have paid - Submit proof'}</button>
          </form>
        </section>

        <section className="rsvp-records-section" style={{marginTop:24}}>
          <h2>My orders</h2>
          <div className="table-wrapper">
            <table className="sms-table">
              <thead><tr><th>Order</th><th>Package</th><th>Amount</th><th>Status</th></tr></thead>
              <tbody>
                {orders.length === 0 ? <tr><td colSpan="4">No orders yet.</td></tr> : orders.map((o) => (
                  <tr key={o.id}><td>{o.order_number}</td><td>{o.package_name || o.package_id}</td><td>{Number(o.total_amount_tzs||0).toLocaleString()}</td><td>{o.status}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </main>
    </div>
  )
}
