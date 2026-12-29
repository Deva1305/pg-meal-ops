import { useCallback, useEffect, useMemo, useState } from 'react'
import { AlertCircle, Check, Edit2, Plus, RefreshCw, Search, Users, X, Trash2, UserRoundCheck, UserRoundX } from 'lucide-react'
import api from '../services/api.js'

const blank = { full_name: '', phone: '', email: '', pg_name: '', room_number: '', address: '', food_type: 'VEG', meal_location: 'RESTAURANT', status: 'ACTIVE' }

export default function CustomersPage() {
  const [customers, setCustomers] = useState([])
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [busyCustomerId, setBusyCustomerId] = useState(null)
  const [search, setSearch] = useState('')
  const [editing, setEditing] = useState(null)
  const [modalOpen, setModalOpen] = useState(false)
  const [form, setForm] = useState(blank)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const load = useCallback(async () => {
    setLoading(true); setError('')
    try { const { data } = await api.get('/customers'); setCustomers(data.customers || []) }
    catch (err) { setError(err.response?.data?.message || 'Could not load residents. Check the backend and refresh.') }
    finally { setLoading(false) }
  }, [])
  useEffect(() => { load() }, [load])
  const shown = useMemo(() => customers.filter(customer => `${customer.full_name} ${customer.customer_code} ${customer.phone} ${customer.pg_name} ${customer.room_number}`.toLowerCase().includes(search.trim().toLowerCase())), [customers, search])
  function startCreate() { setEditing(null); setForm(blank); setError(''); setNotice(''); setModalOpen(true) }
  function startEdit(customer) { setEditing(customer); setForm({ ...blank, ...customer }); setError(''); setNotice(''); setModalOpen(true) }
  async function save(event) {
    event.preventDefault(); setSaving(true); setError('')
    try {
      if (editing) {
        await api.put(`/customers/${editing.customer_id}`, form)
        setNotice(`${form.full_name}’s resident record was updated.`)
      } else {
        await api.post('/customers', { ...form, customer_code: `VC-${Date.now()}` })
        setNotice(`${form.full_name} was added.`)
      }
      setModalOpen(false); setEditing(null); await load()
    } catch (err) { setError(err.response?.data?.message || 'Could not save this resident. Check the details and try again.') }
    finally { setSaving(false) }
  }
  async function toggleStatus(customer) {
    const status = customer.status === 'ACTIVE' ? 'INACTIVE' : 'ACTIVE'
    setBusyCustomerId(customer.customer_id); setError(''); setNotice('')
    try { await api.put(`/customers/${customer.customer_id}`, { ...customer, status }); setCustomers(current => current.map(item => item.customer_id === customer.customer_id ? { ...item, status } : item)); setNotice(`${customer.full_name} is now ${status === 'ACTIVE' ? 'active' : 'inactive'}.`) }
    catch (err) { setError(err.response?.data?.message || 'Could not update resident status.') }
    finally { setBusyCustomerId(null) }
  }
  async function deleteCustomer(customer) {
    const confirmed = window.confirm(`Permanently delete ${customer.full_name}? This cannot be undone. Customers with payment, meal, or delivery records must be deactivated instead.`)
    if (!confirmed) return
    setBusyCustomerId(customer.customer_id); setError(''); setNotice('')
    try {
      await api.delete(`/customers/${customer.customer_id}`)
      setCustomers(current => current.filter(item => item.customer_id !== customer.customer_id))
      setNotice(`${customer.full_name} was deleted.`)
    } catch (err) {
      setError(err.response?.data?.message || 'Could not delete this customer. If they have records, deactivate them instead.')
    } finally { setBusyCustomerId(null) }
  }

  return <div className="resource-page">
    <div className="welcome-row resource-title-row"><div><div className="eyebrow"><span className="eyebrow-dot" /> RESIDENT DIRECTORY</div><h1>Customers</h1><p className="page-subtitle">Manage resident details and meal preferences.</p></div><button className="primary-button" onClick={startCreate}><Plus size={16} /> Add resident</button></div>
    {error && <div className="delivery-message error-message" role="alert"><AlertCircle size={17} /><span>{error}</span><button onClick={load}>Try again</button></div>}{notice && <div className="delivery-message success-message" role="status"><Check size={16} /><span>{notice}</span><button onClick={() => setNotice('')}>×</button></div>}
    <section className="resource-summary"><div className="resource-summary-icon"><Users size={18} /></div><div><span>Residents</span><strong>{loading ? '—' : customers.length}</strong></div><div className="resource-summary-divider" /><div><span>Active</span><strong>{loading ? '—' : customers.filter(c => c.status === 'ACTIVE').length}</strong></div><div className="resource-summary-divider" /><div><span>Inactive</span><strong>{loading ? '—' : customers.filter(c => c.status !== 'ACTIVE').length}</strong></div></section>
    <section className="panel resource-board"><div className="resource-board-head"><div><div className="section-kicker">RESIDENT RECORDS</div><h2>All residents</h2></div><button className="icon-button refresh-button" onClick={load} aria-label="Refresh residents" disabled={loading}><RefreshCw size={17} className={loading ? 'spinning' : ''} /></button></div><div className="resource-tools"><label className="delivery-search"><Search size={16} /><input value={search} onChange={event => setSearch(event.target.value)} placeholder="Search name, room, phone…" /><span className="sr-only">Search residents</span></label></div>
      {loading ? <div className="delivery-empty"><RefreshCw size={22} className="spinning" /><strong>Loading residents</strong></div> : shown.length === 0 ? <div className="delivery-empty"><span className="delivery-empty-icon"><Users size={22} /></span><strong>{customers.length ? 'No residents match' : 'No residents yet'}</strong><span>{customers.length ? 'Try a different search.' : 'Add a resident to start managing meal services.'}</span>{!customers.length && <button className="text-action" onClick={startCreate}>Add first resident <Plus size={14} /></button>}</div> : <div className="resource-table-wrap"><table className="resource-table"><thead><tr><th>Resident</th><th>Contact</th><th>Room / PG</th><th>Food</th><th>Meal service</th><th>Status</th><th>Actions</th></tr></thead><tbody>{shown.map(customer => <tr key={customer.customer_id}><td><div className="payment-customer"><span>{(customer.full_name || '?').split(/\s+/).slice(0, 2).map(x => x[0]).join('').toUpperCase()}</span><div><strong>{customer.full_name}</strong><small>{customer.customer_code}</small></div></div></td><td><span className="cell-primary">{customer.phone}</span><small className="cell-secondary">{customer.email || '—'}</small></td><td><span className="cell-primary">{[customer.pg_name, customer.room_number && `Room ${customer.room_number}`].filter(Boolean).join(' · ') || '—'}</span></td><td>{customer.food_type === 'NON_VEG' ? 'Non-veg' : 'Veg'}</td><td>{customer.meal_location === 'DELIVERY' ? 'Delivery' : 'Restaurant'}</td><td><span className={`resource-status ${customer.status === 'ACTIVE' ? 'active' : 'inactive'}`}>{customer.status === 'ACTIVE' ? 'Active' : 'Inactive'}</span></td><td><div className="customer-row-actions"><button className="secondary-button customer-action-button" onClick={() => toggleStatus(customer)} disabled={busyCustomerId === customer.customer_id} title={customer.status === 'ACTIVE' ? 'Deactivate resident' : 'Activate resident'}>{customer.status === 'ACTIVE' ? <><UserRoundX size={13} /> Deactivate</> : <><UserRoundCheck size={13} /> Activate</>}</button><button className="icon-button" onClick={() => startEdit(customer)} aria-label={`Edit ${customer.full_name}`} title="Edit"><Edit2 size={15} /></button><button className="customer-delete-button" onClick={() => deleteCustomer(customer)} disabled={busyCustomerId === customer.customer_id} title={`Delete ${customer.full_name}`}><Trash2 size={14} /><span>Delete</span></button></div></td></tr>)}</tbody></table></div>}
    </section>
    {modalOpen && <div className="payment-modal-scrim" onMouseDown={event => { if (event.target === event.currentTarget && !saving) { setModalOpen(false); setEditing(null) } }}><section className="payment-modal" role="dialog" aria-modal="true" aria-labelledby="customer-modal-title"><div className="payment-modal-heading"><div><div className="section-kicker">RESIDENT PROFILE</div><h2 id="customer-modal-title">{editing ? 'Edit resident' : 'Add resident'}</h2></div><button className="icon-button" onClick={() => { setModalOpen(false); setEditing(null) }} aria-label="Close"><X size={18} /></button></div><CustomerForm form={form} setForm={setForm} editing={editing} save={save} saving={saving} error={error} close={() => { setModalOpen(false); setEditing(null) }} /></section></div>}
  </div>
}

function CustomerForm({ form, setForm, editing, save, saving, error, close }) {
  return <form className="resource-form" onSubmit={save}>
    <label className="payment-form-field"><span>Full name <b>*</b></span><input required value={form.full_name || ''} onChange={e => setForm({ ...form, full_name: e.target.value })} /></label>
    <label className="payment-form-field"><span>Phone <b>*</b></span><input required value={form.phone || ''} onChange={e => setForm({ ...form, phone: e.target.value })} /></label>
    <label className="payment-form-field"><span>Email</span><input type="email" value={form.email || ''} onChange={e => setForm({ ...form, email: e.target.value })} /></label>
    <label className="payment-form-field"><span>PG / location</span><input value={form.pg_name || ''} onChange={e => setForm({ ...form, pg_name: e.target.value })} /></label>
    <label className="payment-form-field"><span>Room number</span><input value={form.room_number || ''} onChange={e => setForm({ ...form, room_number: e.target.value })} /></label>
    <label className="payment-form-field"><span>Food preference <b>*</b></span><select value={form.food_type || 'VEG'} onChange={e => setForm({ ...form, food_type: e.target.value })}><option value="VEG">Veg</option><option value="NON_VEG">Non-veg</option></select></label>
    <label className="payment-form-field"><span>Meal service</span><select value={form.meal_location || 'RESTAURANT'} onChange={e => setForm({ ...form, meal_location: e.target.value })}><option value="RESTAURANT">Restaurant</option><option value="DELIVERY">Delivery</option></select></label>
    {editing && <label className="payment-form-field"><span>Status</span><select value={form.status || 'ACTIVE'} onChange={e => setForm({ ...form, status: e.target.value })}><option value="ACTIVE">Active</option><option value="INACTIVE">Inactive</option></select></label>}
    <label className="payment-form-field full-field"><span>Address</span><textarea rows="2" value={form.address || ''} onChange={e => setForm({ ...form, address: e.target.value })} /></label>
    {error && <div className="payment-form-error"><AlertCircle size={15} />{error}</div>}<div className="payment-modal-actions"><button type="button" className="secondary-button" onClick={close} disabled={saving}>Cancel</button><button type="submit" className="primary-button" disabled={saving}>{saving ? 'Saving…' : 'Save resident'}</button></div>
  </form>
}
