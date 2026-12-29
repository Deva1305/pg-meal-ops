import axios from 'axios'

// Set VITE_API_BASE_URL in frontend/.env when connecting the Flask API.
export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:5001/api',
  timeout: 10000,
  headers: { 'Content-Type': 'application/json' },
})

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('velicham_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401 && window.location.pathname !== '/login') {
      localStorage.removeItem('velicham_token')
      localStorage.removeItem('velicham_user')
      window.location.assign('/login')
    }
    return Promise.reject(error)
  }
)

export default api
