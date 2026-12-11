import { useEffect, useState } from 'react'
import { apiRequest } from '../api.js'
import { getToken } from '../session.js'
import '../App.css'

function authHeaders() {
  const token = getToken()
  return token ? { Authorization: `Bearer ${token}` } : {}
}

export default function AdminPayments() {
  const [accounts, setAccounts] = useState([])
  const [payments, setPayments] = useState([])
  const [orders, setOrders] = useState([])
  const [error, setError] = useState('')
  const [msg, setMsg] = useState('')
  const [form, setForm] = useState({
    payment_type: 'lipa_namba', network_or_provider: '', till_number: '', account_name: '', ussd_instructions: '', is_active: true,
  })
  const sortedPayments = [...payments].sort((a, b) => (a.status === 'pending' ? 0 : 1) - (b.status === 'pending' ? 0 : 1));
  const pendingCount = payments.filter((p) => p.status === 'pending').length;

  async function load() {
    setError('')
    try {
      const [a, p, o] = await Promise.all([
        apiRequest('/payments/accounts?active_only=false'),
        apiRequest('/payments/admin', { headers: authHeaders() }),
        apiRequest('/payments/orders', { headers: authHeaders() }),
      ])
      setAccounts(Array.isArray(a) ? a : [])
      setPayments(Array.isArray(p) ? p : [])
      setOrders(Array.isArray(o) ? o : [])
    } catch (e) {
      setError(e.message || 'Failed to load admin payments')
    }
  }
  useEffect(() => { load() }, [])

  async function createAccount(e) {
    e.preventDefault(); setError(''); setMsg('')
    try {
      await apiRequest('/payments/accounts', { method: 'POST', headers: authHeaders(), body: JSON.stringify(form) })
      setMsg('Payment account saved')
      setForm({ payment_type: 'lipa_namba', network_or_provider: '', till_number: '', account_name: '', ussd_instructions: '', is_active: true })
      await load()
    } catch (e2) { setError(e2.message || 'Failed to save account') }
  }

  async function review(id, status) {
    setError(''); setMsg('')
    try {
      await apiRequest(`/payments/admin/${id}/review`, {
        method: 'POST', headers: authHeaders(), body: JSON.stringify({ status, admin_remarks: status === 'confirmed' ? 'Payment confirmed' : 'Payment rejected' })
      })
      setMsg(`Payment ${status}`)
      await load()
    } catch (e) { setError(e.message || 'Failed to review payment') }
  }

  return (
    <div className="sms-container">
      <div className="sms-header">
        <div>
          <p className="eyebrow"><span className="eyebrow-dot" />Manual Payments</p>
          <h2 className="sms-title">Payments & Till Numbers<span className="heading-period">.</span></h2>
        </div>
        <button className="button button-dark" onClick={load}>Refresh</button>
      </div>
      {error && <p className="sms-error">{error}</p>}
      {msg && <p style={{color:'#1a7f37'}}>{msg}</p>}

      <div className="table-wrapper" style={{padding:20, marginBottom:24}}>
        <h3>Create till/payment account</h3>
        <form className="auth-form" onSubmit={createAccount} style={{maxWidth:520}}>
          <label>Payment type</label>
          <select className="form-input" value={form.payment_type} onChange={(e)=>setForm({...form,payment_type:e.target.value})}>
            <option value="lipa_namba">lipa_namba</option>
            <option value="selcom_namba">selcom_namba</option>
          </select>
          <label>Network/provider</label>
          <input className="form-input" value={form.network_or_provider} onChange={(e)=>setForm({...form,network_or_provider:e.target.value})} required />
          <label>Till/number</label>
          <input className="form-input" value={form.till_number} onChange={(e)=>setForm({...form,till_number:e.target.value})} required />
          <label>Account name</label>
          <input className="form-input" value={form.account_name} onChange={(e)=>setForm({...form,account_name:e.target.value})} required />
          <label>USSD instructions</label>
          <textarea
            className="form-input"
            rows={4}
            placeholder={"Example:\n*150*00#\n1. Pay\n2. Enter till number..."}
            value={form.ussd_instructions}
            onChange={(e)=>setForm({...form,ussd_instructions:e.target.value})}
          />
          <button className="button button-dark" type="submit">Save account</button>
        </form>
      </div>

      <div className="table-wrapper" style={{marginBottom:24}}>
        <h3 style={{padding:16}}>Payment accounts</h3>
        <table className="sms-table"><thead><tr><th>Type</th><th>Network</th><th>Till</th><th>Name</th><th>Active</th></tr></thead>
          <tbody>{accounts.length===0 ? <tr><td colSpan="5">No accounts.</td></tr> : accounts.map(a=>(<tr key={a.id}><td>{a.payment_type}</td><td>{a.network_or_provider}</td><td>{a.till_number}</td><td>{a.account_name}</td><td>{String(a.is_active)}</td></tr>))}</tbody>
        </table>
      </div>

      <div className="table-wrapper" style={{marginBottom:24}}>
        <h3 style={{padding:16}}>Payment submissions (approve/reject) {pendingCount > 0 ? `- ${pendingCount} pending` : ''}</h3>
        <table className="sms-table"><thead><tr><th>Tenant</th><th>Order</th><th>Amount</th><th>Receipt</th><th>Phone</th><th>Status</th><th>Action</th></tr></thead>
          <tbody>{sortedPayments.length===0 ? <tr><td colSpan="7">No payments.</td></tr> : sortedPayments.map(p=>(
            <tr key={p.id}>
              <td>{p.tenant_name || p.tenant_email || p.tenant_id}</td>
              <td>{p.order_number || p.order_id}</td>
              <td>{Number(p.amount_paid_tzs||0).toLocaleString()}</td>
              <td>{p.receipt_reference}</td>
              <td>{p.payer_phone}</td>
              <td>{p.status}</td>
              <td>{p.status==='pending' ? (<><button className="button button-dark button-small" onClick={()=>review(p.id,'confirmed')}>Approve</button> <button className="button button-outline button-small" onClick={()=>review(p.id,'rejected')}>Reject</button></>) : '-'}</td>
            </tr>
          ))}</tbody>
        </table>
      </div>

      <div className="table-wrapper">
        <h3 style={{padding:16}}>Orders</h3>
        <table className="sms-table"><thead><tr><th>Order</th><th>Tenant</th><th>Package</th><th>Amount</th><th>Status</th></tr></thead>
          <tbody>{orders.length===0 ? <tr><td colSpan="5">No orders.</td></tr> : orders.map(o=>(<tr key={o.id}><td>{o.order_number}</td><td>{o.tenant_name || o.tenant_email}</td><td>{o.package_name}</td><td>{Number(o.total_amount_tzs||0).toLocaleString()}</td><td>{o.status}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  )
}
