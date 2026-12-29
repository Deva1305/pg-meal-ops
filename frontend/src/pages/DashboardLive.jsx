import { useEffect, useMemo, useState } from 'react'
import { Activity, ArrowRight, CalendarCheck, CreditCard, RefreshCw, Soup, Users, Wallet, AlertCircle, Clock3 } from 'lucide-react'
import { Link } from 'react-router-dom'
import api from '../services/api.js'
import { dateInputValue, formatDateLabel } from '../services/dates.js'

const localDate = () => {
  const date = new Date()
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
}
const formatMoney = value => new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 }).format(Number(value) || 0)

export default function DashboardLive() {
  const [summary, setSummary] = useState({ customers: [], subscriptions: [], payments: [], meals: null })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [now, setNow] = useState(() => new Date())
  async function load() {
    setLoading(true)
    setError('')
    const [customers, subscriptions, payments, meals] = await Promise.allSettled([
      api.get('/customers'), api.get('/subscriptions'), api.get('/payments'), api.get('/meal-lists', { params: { date: localDate() } }),
    ])
    const fulfilled = [customers, subscriptions, payments, meals].some(result => result.status === 'fulfilled')
    setSummary({ customers: customers.status === 'fulfilled' ? customers.value.data.customers || [] : [], subscriptions: subscriptions.status === 'fulfilled' ? subscriptions.value.data.subscriptions || [] : [], payments: payments.status === 'fulfilled' ? payments.value.data.payments || [] : [], meals: meals.status === 'fulfilled' ? meals.value.data : null })
    if (!fulfilled) setError('The server is not responding. Start the backend and check your database connection.')
    else if ([customers, subscriptions, payments, meals].some(result => result.status === 'rejected')) setError('Some dashboard data could not be loaded. Check the relevant endpoint and refresh.')
    setNow(new Date())
    setLoading(false)
  }
  useEffect(() => { load() }, [])
  const today = localDate()
  const monthPayments = summary.payments.filter(payment => dateInputValue(payment.payment_date).slice(0, 7) === today.slice(0, 7))
  const collected = monthPayments.filter(payment => payment.payment_status === 'SUCCESS').reduce((sum, payment) => sum + Number(payment.amount || 0), 0)
  const pending = monthPayments.filter(payment => payment.payment_status === 'PENDING').reduce((sum, payment) => sum + Number(payment.amount || 0), 0)
  const mealsToday = summary.meals ? [...(summary.meals.restaurant_meals || []), ...(summary.meals.delivery_meals || [])] : []
  const mealsByType = ['BREAKFAST', 'LUNCH', 'DINNER'].map(type => ({ type, total: mealsToday.filter(meal => meal.meal_type === type).length }))
  const latestPayments = useMemo(() => [...summary.payments].sort((a, b) => dateInputValue(b.payment_date).localeCompare(dateInputValue(a.payment_date)) || Number(b.payment_id) - Number(a.payment_id)).slice(0, 5), [summary.payments])
  const endingSubscriptions = useMemo(() => summary.subscriptions
    .filter(subscription => subscription.status === 'ACTIVE' && dateInputValue(subscription.end_date))
    .map(subscription => {
      const endDate = dateInputValue(subscription.end_date)
      const daysRemaining = Math.round((new Date(`${endDate}T00:00:00`) - new Date(`${today}T00:00:00`)) / 86400000)
      return { ...subscription, endDate, daysRemaining }
    })
    .filter(subscription => subscription.daysRemaining >= 0 && subscription.daysRemaining <= 3)
    .sort((a, b) => a.daysRemaining - b.daysRemaining || a.full_name.localeCompare(b.full_name)), [summary.subscriptions, today])
  const dateText = now.toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })
  const greeting = now.getHours() < 12 ? 'Good morning' : now.getHours() < 17 ? 'Good afternoon' : 'Good evening'
  const greetingEmoji = now.getHours() < 12 ? '☀️' : now.getHours() < 17 ? '👋' : '🌙'
  const cards = [
    { label: 'Active residents', value: loading ? '—' : summary.customers.filter(c => c.status === 'ACTIVE').length, icon: Users, tone: 'purple', to: '/customers' },
    { label: 'Active subscriptions', value: loading ? '—' : summary.subscriptions.filter(s => s.status === 'ACTIVE').length, icon: CalendarCheck, tone: 'green', to: '/subscriptions' },
    { label: 'Meals planned today', value: loading || !summary.meals ? '—' : summary.meals.total_count ?? mealsToday.length, icon: Soup, tone: 'orange', to: '/meals' },
    { label: 'Collected this month', value: loading ? '—' : formatMoney(collected), icon: Wallet, tone: 'blue', to: '/payments' },
  ]

  return <>
    <section className="welcome-row"><div><div className="eyebrow">{dateText.toUpperCase()} <span className="eyebrow-dot" /></div><h1>{greeting}<span className="wave"> {greetingEmoji}</span></h1><p className="page-subtitle">Live overview for Velicham Residency.</p></div><button className="icon-button dashboard-refresh" onClick={load} aria-label="Refresh dashboard" disabled={loading}><RefreshCw size={17} className={loading ? 'spinning' : ''} /></button></section>
    {error && <div className="delivery-message error-message" role="alert"><AlertCircle size={17} /><span>{error}</span><button onClick={load}>Refresh</button></div>}
    <section className="stats-grid" aria-label="Key metrics">{cards.map(({ label, value, icon: Icon, tone, to }) => <Link to={to} className="stat-card dashboard-stat-link" key={label}><div className={`stat-icon ${tone}`}><Icon size={19} /></div><div className="stat-label">{label}</div><div className="stat-value">{value}</div><div className="stat-foot">Open {label.toLowerCase()} <ArrowRight size={13} /></div></Link>)}</section>
    <section className="panel subscription-expiry-panel"><div className="panel-heading"><div><div className="section-kicker">SUBSCRIPTION REMINDERS</div><h2>Ending within 3 days</h2></div><Link className="text-action" to="/subscriptions">View subscriptions <ArrowRight size={15} /></Link></div>
      {loading ? <div className="dashboard-empty">Checking subscription end dates…</div> : endingSubscriptions.length === 0 ? <div className="dashboard-empty">No active subscriptions ending in the next 3 days.</div> : <div className="expiry-list">{endingSubscriptions.map(subscription => <div className="expiry-row" key={subscription.subscription_id}><span className="expiry-icon"><Clock3 size={16} /></span><div className="expiry-copy"><strong>{subscription.full_name}</strong><span>{subscription.customer_code || 'Resident'} · {subscription.plan_name || 'Meal plan'}</span></div><div className="expiry-meta"><strong>{subscription.daysRemaining === 0 ? 'Ends today' : `Ends in ${subscription.daysRemaining} day${subscription.daysRemaining === 1 ? '' : 's'}`}</strong><span>{formatDateLabel(subscription.endDate, { day: 'numeric', month: 'short', year: 'numeric' })}</span></div></div>)}</div>}
    </section>
    <section className="dashboard-grid">
      <article className="panel meals-panel"><div className="panel-heading"><div><div className="section-kicker">TODAY’S MEAL PLAN</div><h2>Meals by service</h2></div><Link className="text-action" to="/meals">View meal list <ArrowRight size={15} /></Link></div>
        {!summary.meals && !loading ? <div className="dashboard-empty">Meal data is unavailable. Check the backend connection.</div> : <><div className="meal-summary"><div><span className="meal-big">{loading ? '—' : mealsToday.length}</span><span className="meal-label"> planned meals</span></div><span className="meal-goal">Restaurant + delivery</span></div><div className="meal-list">{mealsByType.map(({ type, total }) => <div className="meal-row" key={type}><div className={`meal-type-icon ${type.toLowerCase()}`}>{type === 'BREAKFAST' ? '☕' : type === 'LUNCH' ? '🍛' : '🌙'}</div><div className="meal-name"><strong>{type.charAt(0) + type.slice(1).toLowerCase()}</strong><span>Planned for today</span></div><div className="meal-status"><strong>{loading ? '—' : total}</strong><span className="status-pill upcoming">Meals</span></div></div>)}</div></>}
      </article>
      <article className="panel payment-panel"><div className="panel-heading"><div><div className="section-kicker">{now.toLocaleDateString('en-IN', { month: 'long', year: 'numeric' }).toUpperCase()}</div><h2>Payment overview</h2></div><Link className="icon-button" to="/payments" aria-label="Open payments"><CreditCard size={18} /></Link></div>
        <div className="dashboard-payment-summary"><div><span>Collected</span><strong>{loading ? '—' : formatMoney(collected)}</strong></div><div><span>Pending</span><strong>{loading ? '—' : formatMoney(pending)}</strong></div></div><div className="payment-note">Based on payment records dated this month.</div><Link className="reminder-button dashboard-link-button" to="/payments">Open payment history <ArrowRight size={15} /></Link>
      </article>
    </section>
    <section className="panel dashboard-activity"><div className="panel-heading"><div><div className="section-kicker">LATEST ACTIVITY</div><h2>Recent payments</h2></div><Link className="text-action" to="/payments">All payments <ArrowRight size={15} /></Link></div>
      {loading ? <div className="dashboard-empty">Loading payment records…</div> : latestPayments.length === 0 ? <div className="dashboard-empty">No payment records yet. <Link to="/payments">Record a payment</Link></div> : <div className="activity-list">{latestPayments.map(payment => <div className="activity-row" key={payment.payment_id}><div className="activity-avatar lavender">{(payment.full_name || '?').split(/\s+/).slice(0, 2).map(part => part[0]).join('').toUpperCase()}</div><div className="activity-copy"><strong>{payment.full_name}</strong><span>{payment.customer_code || 'Resident'} · {(payment.payment_method || '').replaceAll('_', ' ')}</span></div><div className="activity-meta"><strong className={payment.payment_status === 'SUCCESS' ? 'activity-amount' : ''}>{formatMoney(payment.amount)}</strong><span>{formatDateLabel(payment.payment_date, { day: 'numeric', month: 'short' })} · {payment.payment_status}</span></div></div>)}</div>}
    </section>
    <footer className="page-footer"><span><Activity size={14} /> {error ? 'Connection needs attention' : 'Connected to live records'}</span><span>Last refreshed {now.toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' })}</span></footer>
  </>
}
