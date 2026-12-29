import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import './App.css'
import DashboardLayout from './layouts/DashboardLayout.jsx'
import Dashboard from './pages/DashboardLive.jsx'
import DeliveriesPage from './pages/DeliveriesPage.jsx'
import PaymentsPage from './pages/PaymentsPage.jsx'
import CustomersPage from './pages/CustomersPage.jsx'
import SubscriptionsPage from './pages/SubscriptionsPage.jsx'
import MealsPage from './pages/MealsPage.jsx'
import KitchenPage from './pages/KitchenPage.jsx'
import AbsencesPage from './pages/AbsencesPage.jsx'
import MenuPage from './pages/MenuPage.jsx'
import ReportsPage from './pages/ReportsPage.jsx'
import SampleFoodPage from './pages/SampleFoodPage.jsx'
import LoginPage from './pages/LoginPage.jsx'

function ProtectedRoute({ children }) {
  const location = useLocation()
  const token = localStorage.getItem('velicham_token')
  if (!token) return <Navigate to="/login" replace state={{ from: location }} />
  return children
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route element={<ProtectedRoute><DashboardLayout /></ProtectedRoute>}>
          <Route index element={<Dashboard />} />
          <Route path="deliveries" element={<DeliveriesPage />} />
          <Route path="sample-food" element={<SampleFoodPage />} />
          <Route path="payments" element={<PaymentsPage />} />
          <Route path="customers" element={<CustomersPage />} />
          <Route path="subscriptions" element={<SubscriptionsPage />} />
          <Route path="meals" element={<MealsPage />} />
          <Route path="kitchen" element={<KitchenPage />} />
          <Route path="absences" element={<AbsencesPage />} />
          <Route path="menu" element={<MenuPage />} />
          <Route path="reports" element={<ReportsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
