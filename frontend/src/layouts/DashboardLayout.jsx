import { useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import {
  CalendarDays, ChefHat, CreditCard, LayoutDashboard, Menu,
  Soup, Truck, Users, Utensils, X, ClipboardList, CalendarCheck, BarChart3, FlaskConical, LogOut,
} from 'lucide-react'

const navigation = [
  { label: 'Dashboard', icon: LayoutDashboard, to: '/' },
  { label: 'Customers', icon: Users, to: '/customers' },
  { label: 'Subscriptions', icon: ClipboardList, to: '/subscriptions' },
  { label: "Today's meals", icon: Soup, to: '/meals' },
  { label: 'Kitchen', icon: ChefHat, to: '/kitchen' },
  { label: 'Deliveries', icon: Truck, to: '/deliveries' },
  { label: 'Sample food', icon: FlaskConical, to: '/sample-food' },
  { label: 'Payments', icon: CreditCard, to: '/payments' },
  { label: 'Absences', icon: CalendarDays, to: '/absences' },
  { label: 'Menu', icon: Utensils, to: '/menu' },
  { label: 'Reports', icon: BarChart3, to: '/reports' },
]

export default function DashboardLayout() {
  const [menuOpen, setMenuOpen] = useState(false)
  const { pathname } = useLocation()
  const sectionName = navigation.find(item => item.to === pathname)?.label || (pathname === '/settings' ? 'Settings' : 'Dashboard')
  const [currentDate] = useState(() => new Intl.DateTimeFormat('en-IN', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }).format(new Date()))
  const user = (() => { try { return JSON.parse(localStorage.getItem('velicham_user') || '{}') } catch { return {} } })()
  function logout() {
    localStorage.removeItem('velicham_token')
    localStorage.removeItem('velicham_user')
    window.location.assign('/login')
  }
  return (
    <div className="app-shell">
      {menuOpen && <button className="sidebar-scrim" aria-label="Close navigation" onClick={() => setMenuOpen(false)} />}
      <aside className={`sidebar ${menuOpen ? 'sidebar-open' : ''}`}>
        <div className="brand-row">
          <div className="brand-mark"><Soup size={23} strokeWidth={2.3} /></div>
          <div className="brand-copy"><strong>velicham</strong><span>PG MANAGEMENT</span></div>
          <button className="icon-button close-menu" aria-label="Close menu" onClick={() => setMenuOpen(false)}><X size={19} /></button>
        </div>
        <div className="property-switch"><div className="property-avatar">V</div><div className="property-copy"><span>PROPERTY</span><strong>Velicham Residency</strong></div></div>
        <div className="nav-caption">WORKSPACE</div>
        <nav className="main-nav" aria-label="Main navigation">
          {navigation.map(({ label, icon: Icon, to }) => (
            <NavLink key={label} to={to} end={to === '/'} onClick={() => setMenuOpen(false)} className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
              <Icon size={18} strokeWidth={1.9} /><span>{label}</span>
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="workspace-note"><CalendarCheck size={15} /><span>{user.full_name || 'Authorized staff'}</span></div>
          <button className="sidebar-logout" type="button" onClick={logout}><LogOut size={16} /><span>Sign out</span></button>
        </div>
      </aside>

      <div className="main-column">
        <header className="topbar">
          <button className="icon-button mobile-menu" aria-label="Open navigation" onClick={() => setMenuOpen(true)}><Menu size={21} /></button>
          <div className="breadcrumb"><span>Workspace</span><i>/</i><strong>{sectionName}</strong></div>
          <div className="topbar-actions"><div className="today-date"><CalendarDays size={16} /><span>{currentDate}</span></div></div>
        </header>
        <main className="page-content"><Outlet /></main>
      </div>
    </div>
  )
}
