import { createContext, useContext, useEffect, useState, useCallback } from 'react'
import api, { setToken, getToken, onUnauthorized } from '../lib/api'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)

  const fetchMe = useCallback(async () => {
    if (!getToken()) {
      setUser(null)
      setLoading(false)
      return null
    }
    try {
      const { data } = await api.get('/auth/me')
      setUser(data)
      return data
    } catch {
      setUser(null)
      return null
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    fetchMe()
    onUnauthorized(() => setUser(null))
  }, [fetchMe])

  async function login(email, password) {
    const { data } = await api.post('/auth/login', { email, password })
    setToken(data.access_token)
    setUser(data.user)
    return data.user
  }

  async function register(email, password) {
    const { data } = await api.post('/auth/register', { email, password })
    setToken(data.access_token)
    setUser(data.user)
    return data.user
  }

  function logout() {
    setToken(null)
    setUser(null)
  }

  // Swap in a fresh token without touching the user session — used after
  // a password change, which rotates the token server-side.
  function updateToken(newToken) {
    setToken(newToken)
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout, fetchMe, updateToken }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
