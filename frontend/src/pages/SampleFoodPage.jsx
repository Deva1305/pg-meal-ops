import { useCallback, useEffect, useState } from 'react'
import { AlertCircle, Check, FlaskConical, Plus, RefreshCw } from 'lucide-react'
import api from '../services/api.js'
import { formatDateLabel } from '../services/dates.js'

const today = () => {
  const date = new Date()
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
}
const initialForm = () => ({ full_name: '', phone: '', pg_name: '', room_number: '', delivery_address: '', start_date: today(), end_date: today(), food_type: 'VEG', meal_location: 'DELIVERY', meals: ['LUNCH'], notes: '' })
const mealName = value => value ? value.charAt(0) + value.slice(1).toLowerCase() : '—'

export default function SampleFoodPage() {
  const [samples, setSamples] = useState([])
  const [form, setForm] = useState(initialForm)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const { data } = await api.get('/samples')
      setSamples(data.samples || [])
    } catch (err) {
      setError(err.response?.data?.message || 'Could not load sample food requests.')
    } finally {
      setLoading(false)
    }
  }, [])
  useEffect(() => { load() }, [load])

  function toggleMeal(meal) {
    setForm(current => ({ ...current, meals: current.meals.includes(meal) ? current.meals.filter(item => item !== meal) : [...current.meals, meal] }))
  }

  async function save(event) {
    event.preventDefault()
    setSaving(true)
    setError('')
    setNotice('')
    try {
      const { data } = await api.post('/samples', form)
      setNotice(`${data.created_count} sample meal${data.created_count === 1 ? '' : 's'} added to deliveries.`)
      setForm(initialForm())
      await load()
    } catch (err) {
      setError(err.response?.data?.message || 'Could not save the sample food request.')
    } finally {
      setSaving(false)
    }
  }

  return <div className="resource-page">
    <div className="welcome-row resource-title-row"><div><div className="eyebrow"><span className="eyebrow-dot" /> ONE-OFF MEAL REQUESTS</div><h1>Sample food</h1><p className="page-subtitle">Add a sample request by person, location, dates, and meals. Each selected meal is added to the delivery route.</p></div></div>
    {error && <div className="delivery-message error-message" role="alert"><AlertCircle size={17} /><span>{error}</span><button onClick={load}>Try again</button></div>}
    {notice && <div className="delivery-message success-message" role="status"><Check size={16} /><span>{notice}</span><button onClick={() => setNotice('')}>×</button></div>}

    <section className="panel resource-board sample-form-panel"><div className="resource-board-head"><div><div className="section-kicker">NEW SAMPLE REQUEST</div><h2>Request details</h2></div><span className="delivery-stat-icon violet"><FlaskConical size={18} /></span></div>
      <form className="resource-form" onSubmit={save}>
        <label className="payment-form-field"><span>Name <b>*</b></span><input required maxLength="100" value={form.full_name} onChange={e => setForm({ ...form, full_name: e.target.value })} placeholder="Person’s name" /></label>
        <label className="payment-form-field"><span>Phone</span><input maxLength="15" value={form.phone} onChange={e => setForm({ ...form, phone: e.target.value })} placeholder="Optional contact number" /></label>
        <label className="payment-form-field"><span>Location / PG <b>*</b></span><input required maxLength="100" value={form.pg_name} onChange={e => setForm({ ...form, pg_name: e.target.value })} placeholder="Building or PG name" /></label>
        <label className="payment-form-field"><span>Room</span><input maxLength="20" value={form.room_number} onChange={e => setForm({ ...form, room_number: e.target.value })} placeholder="Room number" /></label>
        <label className="payment-form-field full-field"><span>Delivery address</span><input value={form.delivery_address} onChange={e => setForm({ ...form, delivery_address: e.target.value })} placeholder="Street, landmark, or drop-off instructions" /></label>
        <label className="payment-form-field"><span>First day <b>*</b></span><input type="date" required value={form.start_date} onChange={e => setForm({ ...form, start_date: e.target.value, end_date: form.end_date < e.target.value ? e.target.value : form.end_date })} /></label>
        <label className="payment-form-field"><span>Last day <b>*</b></span><input type="date" required min={form.start_date} value={form.end_date} onChange={e => setForm({ ...form, end_date: e.target.value })} /></label>
        <label className="payment-form-field"><span>Food type</span><select value={form.food_type} onChange={e => setForm({ ...form, food_type: e.target.value })}><option value="VEG">Veg</option><option value="NON_VEG">Non-veg</option></select></label>
        <label className="payment-form-field"><span>Meal location</span><select value={form.meal_location} onChange={e => setForm({ ...form, meal_location: e.target.value })}><option value="DELIVERY">Delivery</option><option value="RESTAURANT">Restaurant</option></select></label>
        <fieldset className="full-field absence-meal-choices"><legend>Meals <b>*</b></legend>{[['BREAKFAST', 'Breakfast'], ['LUNCH', 'Lunch'], ['DINNER', 'Dinner']].map(([value, label]) => <label key={value}><input type="checkbox" checked={form.meals.includes(value)} onChange={() => toggleMeal(value)} />{label}</label>)}</fieldset>
        <label className="payment-form-field full-field"><span>Notes</span><input maxLength="255" value={form.notes} onChange={e => setForm({ ...form, notes: e.target.value })} placeholder="Optional delivery note" /></label>
        <div className="payment-modal-actions full-field"><button className="primary-button" disabled={saving || !form.meals.length}><Plus size={16} />{saving ? 'Adding sample meals…' : 'Add to deliveries'}</button></div>
      </form>
    </section>

    <section className="panel resource-board"><div className="resource-board-head"><div><div className="section-kicker">SAMPLE FOOD REGISTER</div><h2>Scheduled sample meals</h2></div><button className="icon-button refresh-button" onClick={load} aria-label="Refresh sample food" disabled={loading}><RefreshCw size={17} className={loading ? 'spinning' : ''} /></button></div>
      {loading ? <div className="delivery-empty"><RefreshCw size={22} className="spinning" /><strong>Loading sample requests</strong></div> : samples.length === 0 ? <div className="delivery-empty"><span className="delivery-empty-icon"><FlaskConical size={22} /></span><strong>No sample food requests yet</strong><span>New sample meals marked for delivery will appear in Deliveries on their scheduled dates.</span></div> : <div className="resource-table-wrap"><table className="resource-table"><thead><tr><th>Name</th><th>Location</th><th>Date</th><th>Meal</th><th>Food</th><th>Service</th><th>Delivery status</th></tr></thead><tbody>{samples.map(sample => <tr key={sample.sample_meal_id}><td><div className="payment-customer"><span>{(sample.full_name || '?').split(/\s+/).slice(0, 2).map(part => part[0]).join('').toUpperCase()}</span><div><strong>{sample.full_name}</strong><small>{sample.phone || 'No phone provided'}</small></div></div></td><td>{[sample.pg_name, sample.room_number && `Room ${sample.room_number}`].filter(Boolean).join(' · ')}</td><td>{formatDateLabel(sample.sample_date)}</td><td>{mealName(sample.meal_type)}</td><td>{sample.food_type === 'NON_VEG' ? 'Non-veg' : 'Veg'}</td><td>{sample.meal_location === 'DELIVERY' ? 'Delivery' : 'Restaurant'}</td><td><span className={`resource-status ${sample.delivery_status === 'DELIVERED' ? 'active' : 'inactive'}`}>{sample.delivery_status ? sample.delivery_status.replaceAll('_', ' ') : sample.meal_location === 'DELIVERY' ? 'Not added' : '—'}</span></td></tr>)}</tbody></table></div>}
    </section>
  </div>
}
