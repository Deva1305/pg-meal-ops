import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { AlertCircle, ArrowDown, Check, CheckCheck, ChevronDown, Clock3, MapPin, PackageCheck, Phone, Printer, RefreshCw, Search, Truck } from 'lucide-react'
import api from '../services/api.js'

const statuses = ['PENDING', 'PACKED', 'OUT_FOR_DELIVERY', 'DELIVERED', 'FAILED', 'CANCELLED']
const statusLabels = { PENDING: 'Pending', PACKED: 'Packed', OUT_FOR_DELIVERY: 'Out for delivery', DELIVERED: 'Delivered', FAILED: 'Failed', CANCELLED: 'Cancelled' }
const meals = ['BREAKFAST', 'LUNCH', 'DINNER']
const mealLabels = { BREAKFAST: 'Breakfast', LUNCH: 'Lunch', DINNER: 'Dinner' }
const today = () => {
  const date = new Date()
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
}
const formatDate = value => value ? new Date(`${value}T00:00:00`).toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }) : ''
const formatTime = value => value ? new Date(value).toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' }) : ''

export default function DeliveriesPage() {
  const [date, setDate] = useState(today)
  const [deliveries, setDeliveries] = useState([])
  const [filter, setFilter] = useState('ALL')
  const [query, setQuery] = useState('')
  const [loading, setLoading] = useState(true)
  const [generating, setGenerating] = useState(false)
  const [bulkUpdating, setBulkUpdating] = useState(false)
  const [busyId, setBusyId] = useState(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const routeGenerations = useRef(new Map())

  const ensureRouteForDate = useCallback(async () => {
    if (date < today()) return

    let request = routeGenerations.current.get(date)
    if (!request) {
      request = (async () => {
        await api.post('/daily-meals/generate', { meal_date: date })
        await api.post('/deliveries/generate', { delivery_date: date })
      })()
      routeGenerations.current.set(date, request)
    }

    try {
      await request
    } finally {
      if (routeGenerations.current.get(date) === request) routeGenerations.current.delete(date)
    }
  }, [date])

  const loadDeliveries = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      await ensureRouteForDate()
      const { data } = await api.get('/deliveries', { params: { date } })
      setDeliveries(data.deliveries || [])
    } catch (err) {
      setError(err.response?.data?.message || 'Could not load deliveries. Check that the server is running, then try again.')
      setDeliveries([])
    } finally {
      setLoading(false)
    }
  }, [date, ensureRouteForDate])

  useEffect(() => { loadDeliveries() }, [loadDeliveries])

  useEffect(() => {
    const refreshVisibleRoute = () => {
      if (document.visibilityState === 'visible') loadDeliveries()
    }
    window.addEventListener('focus', refreshVisibleRoute)
    document.addEventListener('visibilitychange', refreshVisibleRoute)
    return () => {
      window.removeEventListener('focus', refreshVisibleRoute)
      document.removeEventListener('visibilitychange', refreshVisibleRoute)
    }
  }, [loadDeliveries])

  const counts = useMemo(() => deliveries.reduce((acc, item) => {
    if (item.delivery_status !== 'CANCELLED') acc.total += 1
    acc[item.delivery_status] = (acc[item.delivery_status] || 0) + 1
    return acc
  }, { total: 0 }), [deliveries])

  const shown = useMemo(() => deliveries.filter(item => {
    const matchesStatus = filter === 'ALL' ? item.delivery_status !== 'CANCELLED' : item.delivery_status === filter
    const text = `${item.full_name || ''} ${item.customer_code || ''} ${item.phone || ''} ${item.pg_name || ''} ${item.room_number || ''} ${item.delivery_address || ''}`.toLowerCase()
    return matchesStatus && text.includes(query.trim().toLowerCase())
  }), [deliveries, filter, query])

  const grouped = meals.map(meal => {
    const items = shown.filter(item => item.meal_type === meal)
    return { meal, items, veg: items.filter(item => item.food_type === 'VEG'), nonVeg: items.filter(item => item.food_type === 'NON_VEG') }
  }).filter(group => group.items.length)
  const printGroups = meals.map(meal => {
    const items = deliveries.filter(item => item.meal_type === meal && item.delivery_status !== 'CANCELLED')
    return { meal, veg: items.filter(item => item.food_type === 'VEG'), nonVeg: items.filter(item => item.food_type === 'NON_VEG'), items }
  })
  const locationBreakdown = useMemo(() => {
    const locations = new Map()
    deliveries.forEach(item => {
      if (item.delivery_status === 'CANCELLED') return
      const location = item.pg_name || item.delivery_address || 'Location not provided'
      const meal = item.meal_type || 'OTHER'
      const key = `${location}::${meal}`
      if (!locations.has(key)) locations.set(key, { location, meal, veg: 0, nonVeg: 0, total: 0 })
      const row = locations.get(key)
      const type = String(item.food_type || '').toUpperCase().replace('-', '_')
      if (type === 'VEG') row.veg += 1
      else if (type === 'NON_VEG') row.nonVeg += 1
      row.total += 1
    })
    return [...locations.values()].sort((a, b) => a.location.localeCompare(b.location) || meals.indexOf(a.meal) - meals.indexOf(b.meal))
  }, [deliveries])
  const locationTotals = useMemo(() => locationBreakdown.reduce((totals, row) => {
    totals.veg += row.veg
    totals.nonVeg += row.nonVeg
    totals.total += row.total
    return totals
  }, { veg: 0, nonVeg: 0, total: 0 }), [locationBreakdown])

  async function generateDeliveries() {
    setGenerating(true)
    setError('')
    setNotice('')
    try {
      await ensureRouteForDate()
      const { data } = await api.post('/deliveries/generate', { delivery_date: date })
      setNotice(`${data.generated_count} delivery record${data.generated_count === 1 ? '' : 's'} added${data.skipped_count ? ` · ${data.skipped_count} already existed` : ''}.`)
      await loadDeliveries()
    } catch (err) {
      setError(err.response?.data?.message || 'Could not generate deliveries. Please try again.')
    } finally {
      setGenerating(false)
    }
  }

  async function updateStatus(item, delivery_status) {
    setBusyId(item.delivery_id)
    setError('')
    setNotice('')
    try {
      const { data } = await api.put(`/deliveries/${item.delivery_id}/status`, {
        delivery_status,
        delivery_person: item.delivery_person || null,
        notes: item.notes || null,
      })
      setDeliveries(current => current.map(row => row.delivery_id === item.delivery_id ? data.delivery : row))
      setNotice(`Delivery for ${item.full_name} marked ${statusLabels[delivery_status].toLowerCase()}.`)
    } catch (err) {
      setError(err.response?.data?.message || 'Could not update delivery status. Please try again.')
    } finally {
      setBusyId(null)
    }
  }

  async function markMealDelivered(meal_type) {
    setBulkUpdating(true)
    setError('')
    setNotice('')
    try {
      const { data } = await api.put('/deliveries/status/bulk', { delivery_date: date, meal_type, delivery_status: 'DELIVERED' })
      setNotice(`${data.updated_count} ${mealLabels[meal_type].toLowerCase()} ${data.updated_count === 1 ? 'delivery' : 'deliveries'} marked delivered.`)
      await loadDeliveries()
    } catch (err) {
      setError(err.response?.data?.message || 'Could not mark the route delivered. Please try again.')
    } finally {
      setBulkUpdating(false)
    }
  }
  const remainingForMeal = meal => deliveries.filter(item => item.meal_type === meal && ['PENDING', 'PACKED', 'OUT_FOR_DELIVERY'].includes(item.delivery_status)).length
  const renderDeliveryCard = item => <article className="delivery-card" key={item.delivery_id}>
    <div className="delivery-customer"><div className="delivery-customer-avatar">{(item.full_name || '?').split(/\s+/).slice(0, 2).map(part => part[0]).join('').toUpperCase()}</div><div className="delivery-customer-copy"><strong>{item.full_name || 'Customer'}</strong><span>{item.customer_code || (item.sample_meal_id ? 'Sample food' : `Delivery #${item.delivery_id}`)} · {item.food_type === 'NON_VEG' ? 'Non-veg' : 'Veg'}</span></div></div>
    <div className="delivery-destination"><MapPin size={15} /><span><strong>{[item.pg_name, item.room_number && `Room ${item.room_number}`].filter(Boolean).join(' · ') || 'Delivery address'}</strong><small>{item.delivery_address || 'Address not provided'}</small></span></div>
    {item.phone ? <a className="delivery-phone" href={`tel:${item.phone}`} aria-label={`Call ${item.full_name}`}><Phone size={15} />{item.phone}</a> : <span className="delivery-phone unavailable">No phone</span>}
    <div className="delivery-status-cell"><span className={`delivery-status status-${(item.delivery_status || 'PENDING').toLowerCase()}`}><i />{statusLabels[item.delivery_status] || item.delivery_status}</span>{item.delivery_status === 'DELIVERED' && item.delivered_at && <small>At {formatTime(item.delivered_at)}</small>}</div>
    <label className="delivery-status-select"><span className="sr-only">Update status for {item.full_name}</span><select value={item.delivery_status} onChange={e => updateStatus(item, e.target.value)} disabled={busyId === item.delivery_id}><option value={item.delivery_status}>{busyId === item.delivery_id ? 'Saving…' : 'Update status'}</option>{statuses.filter(status => status !== item.delivery_status).map(status => <option key={status} value={status}>{statusLabels[status]}</option>)}</select><ChevronDown size={14} /></label>
  </article>

  return (
    <div className="deliveries-page">
      <div className="welcome-row deliveries-title-row">
        <div>
          <div className="eyebrow"><span className="eyebrow-dot" /> DELIVERY OPERATIONS</div>
          <h1>Deliveries</h1>
          <p className="page-subtitle">Organize meal drop-offs and keep every order moving.</p>
        </div>
        <div className="delivery-toolbar">
          <label className="date-control"><span className="sr-only">Delivery date</span><input type="date" value={date} onChange={e => setDate(e.target.value)} /></label>
          <button className="secondary-button print-delivery-button" onClick={() => window.print()} disabled={loading || !deliveries.some(item => item.delivery_status !== 'CANCELLED')}><Printer size={16} />Print daily lists</button>
          <button className="primary-button" onClick={generateDeliveries} disabled={generating || !date}><PackageCheck size={16} />{generating ? 'Generating…' : 'Generate deliveries'}</button>
        </div>
      </div>

      {error && <div className="delivery-message error-message" role="alert"><AlertCircle size={17} /><span>{error}</span><button onClick={loadDeliveries}>Try again</button></div>}
      {notice && <div className="delivery-message success-message" role="status"><Check size={16} /><span>{notice}</span><button aria-label="Dismiss message" onClick={() => setNotice('')}>×</button></div>}

      <section className="delivery-stats" aria-label="Delivery totals">
        <article className="delivery-stat"><span className="delivery-stat-icon violet"><Truck size={18} /></span><div><span>Total deliveries</span><strong>{loading ? '—' : counts.total}</strong></div></article>
        <article className="delivery-stat"><span className="delivery-stat-icon amber"><Clock3 size={18} /></span><div><span>To be delivered</span><strong>{loading ? '—' : (counts.PENDING || 0) + (counts.PACKED || 0) + (counts.OUT_FOR_DELIVERY || 0)}</strong></div></article>
        <article className="delivery-stat"><span className="delivery-stat-icon green"><CheckCheck size={18} /></span><div><span>Completed</span><strong>{loading ? '—' : counts.DELIVERED || 0}</strong></div></article>
        <article className="delivery-stat delivery-progress-stat"><div className="delivery-progress-copy"><span>Completion</span><strong>{loading || !counts.total ? '0%' : `${Math.round(((counts.DELIVERED || 0) / counts.total) * 100)}%`}</strong></div><div className="delivery-progress"><span style={{ width: `${loading || !counts.total ? 0 : ((counts.DELIVERED || 0) / counts.total) * 100}%` }} /></div><small>{loading ? 'Loading today’s route' : `${counts.DELIVERED || 0} of ${counts.total} completed`}</small></article>
      </section>

      <section className="panel delivery-breakdown">
        <div className="delivery-board-heading breakdown-heading"><div><div className="section-kicker">MEAL AND LOCATION SUMMARY</div><h2>Veg &amp; non-veg delivery counts</h2></div><span className="breakdown-date">{date === today() ? 'Today' : formatDate(date)}</span></div>
        {loading ? <div className="breakdown-loading">Loading meal counts…</div> : locationBreakdown.length === 0 ? <div className="breakdown-loading">No delivery counts available for this date.</div> : <div className="breakdown-table-wrap"><table className="breakdown-table"><thead><tr><th>Delivery location</th><th>Meal</th><th>Veg</th><th>Non-veg</th><th>Total</th></tr></thead><tbody>{locationBreakdown.map(row => <tr key={`${row.location}::${row.meal}`}><td className="breakdown-location">{row.location}</td><td>{mealLabels[row.meal] || row.meal}</td><td><span className="food-count veg-count">{row.veg}</span></td><td><span className="food-count nonveg-count">{row.nonVeg}</span></td><td className="breakdown-total">{row.total}</td></tr>)}</tbody><tfoot><tr><th colSpan="2">All locations</th><td><span className="food-count veg-count">{locationTotals.veg}</span></td><td><span className="food-count nonveg-count">{locationTotals.nonVeg}</span></td><td>{locationTotals.total}</td></tr></tfoot></table></div>}
      </section>

      <section className="panel delivery-board">
        <div className="delivery-board-heading">
          <div><div className="section-kicker">{date === today() ? 'TODAY’S ROUTE' : 'DELIVERY ROUTE'}</div><h2>{formatDate(date)}</h2></div>
          <button className="icon-button refresh-button" onClick={loadDeliveries} aria-label="Refresh deliveries" disabled={loading}><RefreshCw size={17} className={loading ? 'spinning' : ''} /></button>
        </div>
        <div className="delivery-controls">
          <div className="delivery-filters" role="group" aria-label="Filter deliveries by status">
            {[['ALL', 'All', counts.total], ['PENDING', 'Pending', counts.PENDING || 0], ['OUT_FOR_DELIVERY', 'On the way', counts.OUT_FOR_DELIVERY || 0], ['DELIVERED', 'Delivered', counts.DELIVERED || 0], ['CANCELLED', 'Cancelled', counts.CANCELLED || 0]].map(([key, label, count]) => <button key={key} className={`delivery-filter ${filter === key ? 'selected' : ''}`} onClick={() => setFilter(key)}>{label}<span>{loading ? '—' : count}</span></button>)}
          </div>
          <label className="delivery-search"><Search size={16} /><input value={query} onChange={e => setQuery(e.target.value)} placeholder="Search customer, room…" /><span className="sr-only">Search deliveries</span></label>
        </div>

        {loading ? <div className="delivery-empty"><RefreshCw size={22} className="spinning" /><strong>Loading deliveries</strong><span>Fetching the route for this date.</span></div> : shown.length === 0 ? <div className="delivery-empty"><span className="delivery-empty-icon"><Truck size={22} /></span><strong>{deliveries.length ? 'No matching deliveries' : 'No deliveries for this date'}</strong><span>{deliveries.length ? 'Try a different search or status filter.' : 'Generate the route from planned delivery meals to get started.'}</span>{!deliveries.length && <button className="text-action" onClick={generateDeliveries} disabled={generating}>{generating ? 'Generating…' : 'Generate today’s deliveries'} <ArrowDown size={14} /></button>}</div> : <div className="delivery-groups">
          {grouped.map(({ meal, items, veg, nonVeg }) => <section className="delivery-meal-group" key={meal}>
            <div className="delivery-meal-heading"><div className={`meal-type-icon ${meal.toLowerCase()}`}>{meal === 'BREAKFAST' ? '☕' : meal === 'LUNCH' ? '🍛' : '🌙'}</div><div><h3>{mealLabels[meal]}</h3><span>{items.length} {items.length === 1 ? 'drop-off' : 'drop-offs'}</span></div><i />{remainingForMeal(meal) > 0 && <button className="secondary-button compact-action meal-delivery-action" onClick={() => markMealDelivered(meal)} disabled={bulkUpdating || loading}><CheckCheck size={14} />{bulkUpdating ? 'Saving…' : `Mark ${remainingForMeal(meal)} delivered`}</button>}</div>
            {[['VEG', 'Veg', veg], ['NON_VEG', 'Non-veg', nonVeg]].filter(([, , list]) => list.length).map(([food, label, list]) => <section className={`delivery-food-group ${food === 'VEG' ? 'veg' : 'non-veg'}`} key={`${meal}-${food}`}>
              <div className="delivery-food-heading"><span>{label}</span><small>{list.length} {list.length === 1 ? 'name' : 'names'}</small></div>
              <div className="delivery-list">{list.map(renderDeliveryCard)}</div>
            </section>)}
          </section>)}
        </div>}
      </section>
      <footer className="delivery-footer"><span><span className="eyebrow-dot" /> Route updates are saved as you make them</span><span>{shown.length} {shown.length === 1 ? 'delivery' : 'deliveries'} shown</span></footer>
      <div className="delivery-print-sheet" aria-hidden="true">
        <header className="delivery-print-header"><div><div className="delivery-print-brand">VELICHAM CATERING</div><h1>Daily delivery list</h1></div><div className="delivery-print-date">{formatDate(date)}</div></header>
        {printGroups.map(({ meal, veg, nonVeg, items }) => <section className="delivery-print-meal" key={`print-${meal}`}>
          <h2>{mealLabels[meal]} <span>{items.length} {items.length === 1 ? 'delivery' : 'deliveries'}</span></h2>
          {[["VEG", "Veg", veg], ["NON_VEG", "Non-veg", nonVeg]].map(([food, label, list]) => <div className="delivery-print-food" key={`print-${meal}-${food}`}>
            <h3>{label} <span>{list.length}</span></h3>
            {list.length ? <table><thead><tr><th className="print-check-col">Done</th><th>Name</th><th>Location</th></tr></thead><tbody>{list.map(item => <tr key={`print-row-${item.delivery_id}`}><td className="print-check-col"><span className="print-checkbox" /></td><td>{item.full_name || 'Customer'}</td><td>{[item.pg_name, item.room_number && `Room ${item.room_number}`].filter(Boolean).join(' · ') || item.delivery_address || '—'}</td></tr>)}</tbody></table> : <p className="delivery-print-empty">No {label.toLowerCase()} deliveries</p>}
          </div>)}
        </section>)}
        <footer className="delivery-print-footer">Total: {deliveries.filter(item => item.delivery_status !== 'CANCELLED').length} deliveries · Prepared from the delivery list</footer>
      </div>
    </div>
  )
}
