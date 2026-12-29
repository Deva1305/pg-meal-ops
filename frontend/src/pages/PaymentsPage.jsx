import { useCallback, useEffect, useMemo, useState } from 'react'
import { AlertCircle, Check, ChevronDown, CircleDollarSign, Clock3, CreditCard, Plus, RefreshCw, Search, X } from 'lucide-react'
import api from '../services/api.js'
import { formatDateLabel } from '../services/dates.js'

const methods = { CASH: 'Cash', UPI: 'UPI', CARD: 'Card', BANK_TRANSFER: 'Bank transfer', OTHER: 'Other' }
const states = { SUCCESS: 'Paid', PENDING: 'Pending', FAILED: 'Failed', REFUNDED: 'Refunded' }
const today = () => {
  const date = new Date()
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
}
const paymentMonth = value => {
  const raw = String(value || '')
  if (/^\d{4}-\d{2}/.test(raw)) return raw.slice(0, 7)
  const parsed = new Date(raw)
  return Number.isNaN(parsed.getTime()) ? '' : `${parsed.getUTCFullYear()}-${String(parsed.getUTCMonth() + 1).padStart(2, '0')}`
}
const money = value => new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 }).format(Number(value) || 0)

export default function PaymentsPage() {
  const [payments, setPayments] = useState([])
  const [subscriptions, setSubscriptions] = useState([])
  const [balances, setBalances] = useState([])
  const [balanceMonth, setBalanceMonth] = useState('')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [modalOpen, setModalOpen] = useState(false)
  const [balanceEditing, setBalanceEditing] = useState(null)
  const [balanceValue, setBalanceValue] = useState('')
  const [filter, setFilter] = useState('ALL')
  const [query, setQuery] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [form, setForm] = useState({ subscription_id: '', amount: '', payment_date: today(), payment_method: 'UPI', payment_status: 'SUCCESS', transaction_reference: '', notes: '' })

  const loadData = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [paymentResponse, subscriptionResponse, balanceResponse] = await Promise.all([api.get('/payments'), api.get('/subscriptions'), api.get('/payments/balances')])
      setPayments(paymentResponse.data.payments || [])
      setSubscriptions((subscriptionResponse.data.subscriptions || []).filter(item => item.status === 'ACTIVE'))
      setBalances(balanceResponse.data.balances || [])
      setBalanceMonth(balanceResponse.data.month || '')
    } catch (err) {
      setError(err.response?.data?.message || 'Could not load payment records. Check the server connection and try again.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { loadData() }, [loadData])

  const totals = useMemo(() => payments.reduce((result, payment) => {
    result.count += 1
    const amount = Number(payment.amount) || 0
    if (payment.payment_status === 'SUCCESS') result.collected += amount
    if (payment.payment_status === 'PENDING') { result.pending += amount; result.pendingCount += 1 }
    if (payment.payment_status === 'FAILED') result.failedCount += 1
    return result
  }, { count: 0, collected: 0, pending: 0, pendingCount: 0, failedCount: 0 }), [payments])
  const totalBalanceDue = balances.reduce((sum, row) => sum + (Number(row.balance) || 0), 0)

  const latestPayments = useMemo(() => {
    const latestByCustomer = new Map()
    payments.forEach(payment => {
      const key = String(payment.customer_id || payment.full_name || payment.payment_id)
      const previous = latestByCustomer.get(key)
      if (!previous || Number(payment.payment_id) > Number(previous.payment_id)) latestByCustomer.set(key, payment)
    })
    return [...latestByCustomer.values()].sort((a, b) => Number(b.payment_id) - Number(a.payment_id))
  }, [payments])

  const visiblePayments = useMemo(() => latestPayments.filter(payment => {
    const matchesFilter = filter === 'ALL' || payment.payment_status === filter
    const searchable = `${payment.full_name || ''} ${payment.customer_code || ''} ${payment.transaction_reference || ''} ${payment.payment_method || ''}`.toLowerCase()
    return matchesFilter && searchable.includes(query.trim().toLowerCase())
  }), [latestPayments, filter, query])

  const paymentableSubscriptions = useMemo(() => {
    const month = paymentMonth(form.payment_date)
    const alreadyEnteredCustomerIds = new Set(payments
      .filter(payment => paymentMonth(payment.payment_date) === month
        && !['FAILED', 'REFUNDED'].includes(String(payment.payment_status || '').toUpperCase()))
      .map(payment => String(payment.customer_id)))
    const newestSubscriptionByCustomer = new Map()
    subscriptions
      .slice()
      .sort((a, b) => Number(b.subscription_id) - Number(a.subscription_id))
      .forEach(subscription => {
        const key = String(subscription.customer_id)
        if (!alreadyEnteredCustomerIds.has(key) && !newestSubscriptionByCustomer.has(key)) newestSubscriptionByCustomer.set(key, subscription)
      })
    return [...newestSubscriptionByCustomer.values()]
  }, [subscriptions, payments, form.payment_date])

  const selectedSubscription = subscriptions.find(item => String(item.subscription_id) === String(form.subscription_id))
  const selectedBalance = balances.find(item => String(item.subscription_id) === String(form.subscription_id))

  function chooseSubscription(subscriptionId) {
    const subscription = subscriptions.find(item => String(item.subscription_id) === String(subscriptionId))
    setForm(current => ({ ...current, subscription_id: subscriptionId, amount: subscription ? String(Number(subscription.monthly_amount || 0) + Number(subscription.delivery_amount || 0)) : '' }))
  }

  async function recordPayment(event) {
    event.preventDefault()
    if (!selectedSubscription) return
    setSaving(true)
    setError('')
    setNotice('')
    try {
      const { data } = await api.post('/payments', {
        customer_id: selectedSubscription.customer_id,
        subscription_id: selectedSubscription.subscription_id,
        payment_date: form.payment_date,
        amount: Number(form.amount),
        payment_method: form.payment_method,
        payment_status: form.payment_status,
        transaction_reference: form.transaction_reference.trim() || null,
        notes: form.notes.trim() || null,
      })
      setPayments(current => [data.payment, ...current])
      const balanceResponse = await api.get('/payments/balances')
      setBalances(balanceResponse.data.balances || [])
      setBalanceMonth(balanceResponse.data.month || '')
      setNotice(`Payment recorded for ${data.payment.full_name}.`)
      setModalOpen(false)
      setForm({ subscription_id: '', amount: '', payment_date: today(), payment_method: 'UPI', payment_status: 'SUCCESS', transaction_reference: '', notes: '' })
    } catch (err) {
      setError(err.response?.data?.message || 'Could not record this payment. Please check the details and try again.')
    } finally {
      setSaving(false)
    }
  }

  function editPreviousBalance(row) { setBalanceEditing(row); setBalanceValue(String(row.previous_balance || 0)); setError(''); setNotice('') }
  async function savePreviousBalance(event) {
    event.preventDefault()
    if (!balanceEditing) return
    setSaving(true); setError('')
    try {
      await api.put(`/payments/balances/${balanceEditing.subscription_id}`, { balance_due: Number(balanceValue) })
      setNotice(`Previous balance saved for ${balanceEditing.full_name}.`)
      setBalanceEditing(null)
      const result = await api.get('/payments/balances')
      setBalances(result.data.balances || [])
      setBalanceMonth(result.data.month || '')
    } catch (err) { setError(err.response?.data?.message || 'Could not save the previous balance.') }
    finally { setSaving(false) }
  }

  return <div className="payments-page">
    <div className="welcome-row payments-title-row"><div><div className="eyebrow"><span className="eyebrow-dot" /> PAYMENT MANAGEMENT</div><h1>Payments</h1><p className="page-subtitle">Track collections and record resident payments.</p></div><button className="primary-button" onClick={() => { setError(''); setNotice(''); setModalOpen(true) }}><Plus size={16} /> Record payment</button></div>
    {error && <div className="delivery-message error-message" role="alert"><AlertCircle size={17} /><span>{error}</span><button onClick={loadData}>Try again</button></div>}
    {notice && <div className="delivery-message success-message" role="status"><Check size={16} /><span>{notice}</span><button aria-label="Dismiss message" onClick={() => setNotice('')}>×</button></div>}

    <section className="payment-stats" aria-label="Payment summary">
      <article className="payment-stat"><span className="payment-stat-icon violet"><CircleDollarSign size={18} /></span><div><span>Total collected</span><strong>{loading ? '—' : money(totals.collected)}</strong><small>Successful payments</small></div></article>
      <article className="payment-stat"><span className="payment-stat-icon amber"><Clock3 size={18} /></span><div><span>Pending amount</span><strong>{loading ? '—' : money(totals.pending)}</strong><small>{totals.pendingCount} pending {totals.pendingCount === 1 ? 'payment' : 'payments'}</small></div></article>
      <article className="payment-stat"><span className="payment-stat-icon green"><CreditCard size={18} /></span><div><span>Payment records</span><strong>{loading ? '—' : totals.count}</strong><small>{totals.failedCount} failed</small></div></article>
      <article className="payment-stat"><span className="payment-stat-icon violet"><CircleDollarSign size={18} /></span><div><span>Customer balances</span><strong>{loading ? '—' : money(totalBalanceDue)}</strong><small>Unpaid amounts carried forward</small></div></article>
    </section>

    <section className="panel payments-board balance-board">
      <div className="delivery-board-heading"><div><div className="section-kicker">MONTHLY ACCOUNT BALANCES</div><h2>Balance due by customer</h2></div><span className="breakdown-date">{balanceMonth ? new Date(`${balanceMonth}T00:00:00`).toLocaleDateString('en-IN', { month: 'long', year: 'numeric' }) : ''}</span></div>
      {loading ? <div className="delivery-empty"><RefreshCw size={22} className="spinning" /><strong>Loading balances</strong></div> : balances.length === 0 ? <div className="breakdown-loading">No active subscriptions to show.</div> : <div className="payments-table-wrap"><table className="payments-table balance-table"><thead><tr><th>Customer</th><th>Plan / month</th><th>Delivery / month</th><th>Paid this month</th><th>Previous balance</th><th className="amount-column">Balance due</th><th></th></tr></thead><tbody>{balances.map(row => <tr key={row.subscription_id}><td><div className="payment-customer"><span>{(row.full_name || '?').split(/\s+/).slice(0, 2).map(part => part[0]).join('').toUpperCase()}</span><div><strong>{row.full_name}</strong><small>{row.customer_code}</small></div></div></td><td>{money(row.monthly_plan_amount)}</td><td>{money(row.delivery_amount)}</td><td>{money(row.paid_this_month)}</td><td>{money(row.previous_balance)}</td><td className="amount-column payment-amount">{money(row.balance)}</td><td><button className="secondary-button compact-action" onClick={() => editPreviousBalance(row)} aria-label={`Set previous balance for ${row.full_name}`}>Set balance</button></td></tr>)}</tbody></table></div>}
    </section>

    <section className="panel payments-board">
      <div className="delivery-board-heading"><div><div className="section-kicker">LATEST PAYMENT PER CUSTOMER</div><h2>Recent payments</h2></div><button className="icon-button refresh-button" onClick={loadData} aria-label="Refresh payments" disabled={loading}><RefreshCw size={17} className={loading ? 'spinning' : ''} /></button></div>
      <div className="payments-controls"><div className="payment-filters" role="group" aria-label="Filter latest payments by customer">{[['ALL', 'All', latestPayments.length], ['SUCCESS', 'Paid', latestPayments.filter(p => p.payment_status === 'SUCCESS').length], ['PENDING', 'Pending', latestPayments.filter(p => p.payment_status === 'PENDING').length], ['FAILED', 'Failed', latestPayments.filter(p => p.payment_status === 'FAILED').length]].map(([key, label, count]) => <button key={key} onClick={() => setFilter(key)} className={`delivery-filter ${filter === key ? 'selected' : ''}`}>{label}<span>{loading ? '—' : count}</span></button>)}</div><label className="delivery-search"><Search size={16} /><input value={query} onChange={event => setQuery(event.target.value)} placeholder="Search resident or reference…" /><span className="sr-only">Search payments</span></label></div>
      {loading ? <div className="delivery-empty"><RefreshCw size={22} className="spinning" /><strong>Loading payments</strong><span>Fetching payment records.</span></div> : visiblePayments.length === 0 ? <div className="delivery-empty"><span className="delivery-empty-icon"><CreditCard size={22} /></span><strong>{payments.length ? 'No matching payments' : 'No payment records yet'}</strong><span>{payments.length ? 'Try a different search or status filter.' : 'Record a payment to start the collection history.'}</span>{!payments.length && <button className="text-action" onClick={() => setModalOpen(true)}>Record first payment <Plus size={14} /></button>}</div> : <div className="payments-table-wrap"><table className="payments-table"><thead><tr><th>Resident</th><th>Date</th><th>Method</th><th>Reference</th><th>Status</th><th className="amount-column">Amount</th></tr></thead><tbody>{visiblePayments.map(payment => <tr key={payment.payment_id}><td><div className="payment-customer"><span>{(payment.full_name || '?').split(/\s+/).slice(0, 2).map(part => part[0]).join('').toUpperCase()}</span><div><strong>{payment.full_name || 'Resident'}</strong><small>{payment.customer_code || `Payment #${payment.payment_id}`}</small></div></div></td><td>{formatDateLabel(payment.payment_date)}</td><td>{methods[payment.payment_method] || payment.payment_method}</td><td className="payment-reference">{payment.transaction_reference || '—'}</td><td><span className={`payment-status status-${(payment.payment_status || '').toLowerCase()}`}>{states[payment.payment_status] || payment.payment_status}</span></td><td className="amount-column payment-amount">{money(payment.amount)}</td></tr>)}</tbody></table></div>}
      {!loading && visiblePayments.length > 0 && <div className="payments-table-footer">Showing the latest payment for {visiblePayments.length} of {latestPayments.length} customers. Totals and balances include all payment records.</div>}
    </section>

    {balanceEditing && <div className="payment-modal-scrim" role="presentation" onMouseDown={event => { if (event.target === event.currentTarget && !saving) setBalanceEditing(null) }}><section className="payment-modal" role="dialog" aria-modal="true" aria-labelledby="balance-modal-title"><div className="payment-modal-heading"><div><div className="section-kicker">CUSTOMER BALANCE</div><h2 id="balance-modal-title">Set previous balance</h2></div><button className="icon-button" aria-label="Close" onClick={() => setBalanceEditing(null)} disabled={saving}><X size={18} /></button></div><form onSubmit={savePreviousBalance}><div className="selected-resident-note full-field">{balanceEditing.full_name} · enter the amount owed before this month’s bill.</div><label className="payment-form-field full-field"><span>Previous amount owed</span><div className="amount-input"><span>₹</span><input required type="number" min="0" step="0.01" value={balanceValue} onChange={event => setBalanceValue(event.target.value)} /></div></label><div className="payment-modal-actions full-field"><button type="button" className="secondary-button" onClick={() => setBalanceEditing(null)} disabled={saving}>Cancel</button><button type="submit" className="primary-button" disabled={saving}>{saving ? 'Saving…' : 'Save balance'}</button></div></form></section></div>}
    {modalOpen && <div className="payment-modal-scrim" role="presentation" onMouseDown={event => { if (event.target === event.currentTarget && !saving) setModalOpen(false) }}><section className="payment-modal" role="dialog" aria-modal="true" aria-labelledby="payment-modal-title"><div className="payment-modal-heading"><div><div className="section-kicker">COLLECTION ENTRY</div><h2 id="payment-modal-title">Record payment</h2></div><button className="icon-button" aria-label="Close" onClick={() => setModalOpen(false)} disabled={saving}><X size={18} /></button></div><form onSubmit={recordPayment}>
      <label className="payment-form-field full-field"><span>Resident subscription <b>*</b></span><div className="payment-select-wrap"><select required value={form.subscription_id} onChange={event => chooseSubscription(event.target.value)}><option value="">Select resident</option>{paymentableSubscriptions.map(subscription => <option key={subscription.subscription_id} value={subscription.subscription_id}>{subscription.full_name} · {subscription.customer_code} · {money(Number(subscription.monthly_amount || 0) + Number(subscription.delivery_amount || 0))}/month</option>)}</select><ChevronDown size={15} /></div>{subscriptions.length === 0 ? <small>No active subscriptions available.</small> : paymentableSubscriptions.length === 0 ? <small>Every active customer already has a payment entry for {form.payment_date.slice(0, 7)}. They will appear again when you choose another month.</small> : null}</label>
      {selectedSubscription && <div className="selected-resident-note full-field">{selectedSubscription.plan_name || 'Active plan'}: monthly plan {money(selectedSubscription.monthly_amount)} + delivery {money(selectedSubscription.delivery_amount)}. {selectedBalance ? `Previous balance ${money(selectedBalance.previous_balance)} · total due ${money(selectedBalance.balance)} this month.` : ''}</div>}
      <label className="payment-form-field"><span>Amount <b>*</b></span><div className="amount-input"><span>₹</span><input required type="number" min="0.01" step="0.01" value={form.amount} onChange={event => setForm({ ...form, amount: event.target.value })} placeholder="0.00" /></div></label>
      <label className="payment-form-field"><span>Payment date <b>*</b></span><input required type="date" value={form.payment_date} onChange={event => setForm(current => ({ ...current, payment_date: event.target.value, subscription_id: '', amount: '' }))} /></label>
      <label className="payment-form-field"><span>Method <b>*</b></span><div className="payment-select-wrap"><select value={form.payment_method} onChange={event => setForm({ ...form, payment_method: event.target.value })}>{Object.entries(methods).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select><ChevronDown size={15} /></div></label>
      <label className="payment-form-field"><span>Status</span><div className="payment-select-wrap"><select value={form.payment_status} onChange={event => setForm({ ...form, payment_status: event.target.value })}><option value="SUCCESS">Paid</option><option value="PENDING">Pending</option></select><ChevronDown size={15} /></div></label>
      <label className="payment-form-field full-field"><span>Transaction reference</span><input value={form.transaction_reference} onChange={event => setForm({ ...form, transaction_reference: event.target.value })} placeholder="UPI transaction ID, receipt number…" /></label>
      <label className="payment-form-field full-field"><span>Notes</span><textarea rows="2" value={form.notes} onChange={event => setForm({ ...form, notes: event.target.value })} placeholder="Optional note" /></label>
      {error && <div className="payment-form-error" role="alert"><AlertCircle size={15} />{error}</div>}
      <div className="payment-modal-actions"><button type="button" className="secondary-button" onClick={() => setModalOpen(false)} disabled={saving}>Cancel</button><button type="submit" className="primary-button" disabled={saving || !paymentableSubscriptions.length}>{saving ? 'Saving…' : 'Save payment'}</button></div>
      </form></section></div>}
  </div>
}
