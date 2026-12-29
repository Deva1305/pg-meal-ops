import { useEffect, useState } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router-dom'
import { AlertCircle, LockKeyhole, Soup } from 'lucide-react'
import api from '../services/api.js'

export default function LoginPage() {
  const navigate = useNavigate()
  const location = useLocation()
  const [form, setForm] = useState({ username: '', password: '' })
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const token = localStorage.getItem('velicham_token')

  useEffect(() => {
    setError('')
  }, [])

  if (token) return <Navigate to={location.state?.from?.pathname || '/'} replace />

  async function submit(event) {
    event.preventDefault()
    setSaving(true)
    setError('')
    try {
      const { data } = await api.post('/auth/login', form)
      localStorage.setItem('velicham_token', data.token)
      localStorage.setItem('velicham_user', JSON.stringify(data.user))
      navigate(location.state?.from?.pathname || '/', { replace: true })
    } catch (err) {
      setError(err.response?.data?.message || 'Could not sign in. Please try again.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <main className="login-page">
      <section className="login-card" aria-labelledby="login-title">
        <div className="login-brand"><div className="brand-mark"><Soup size={23} /></div><div><strong>velicham</strong><span>PG MANAGEMENT</span></div></div>
        <div className="login-heading"><span className="section-kicker">PRIVATE WORKSPACE</span><h1 id="login-title">Sign in</h1><p>Customer and operational data is restricted to authorized staff.</p></div>
        <form onSubmit={submit} className="login-form">
          <label><span>Username</span><input autoComplete="username" required value={form.username} onChange={e => setForm({ ...form, username: e.target.value })} /></label>
          <label><span>Password</span><div className="login-password"><LockKeyhole size={16} /><input type="password" autoComplete="current-password" required value={form.password} onChange={e => setForm({ ...form, password: e.target.value })} /></div></label>
          {error && <div className="payment-form-error login-error"><AlertCircle size={15} />{error}</div>}
          <button className="primary-button login-button" type="submit" disabled={saving}>{saving ? 'Signing in…' : 'Sign in securely'}</button>
        </form>
      </section>
    </main>
  )
}
