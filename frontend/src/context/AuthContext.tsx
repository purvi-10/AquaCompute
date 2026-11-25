import React, { createContext, useContext, useState } from 'react'

interface User {
  name: string
  email: string
}

interface AuthContextType {
  isAuthenticated: boolean
  user: User | null
  login: (email: string, name?: string) => void
  logout: () => void
}

const AuthContext = createContext<AuthContextType>({
  isAuthenticated: false,
  user: null,
  login: () => {},
  logout: () => {},
})

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [isAuthenticated, setIsAuthenticated] = useState<boolean>(() => {
    return localStorage.getItem('aquacompute_auth') === 'true'
  })
  const [user, setUser] = useState<User | null>(() => {
    const saved = localStorage.getItem('aquacompute_user')
    return saved ? JSON.parse(saved) : null
  })

  const login = (email: string, name?: string) => {
    const newUser = { name: name || email.split('@')[0] || 'Aqua User', email }
    setIsAuthenticated(true)
    setUser(newUser)
    localStorage.setItem('aquacompute_auth', 'true')
    localStorage.setItem('aquacompute_user', JSON.stringify(newUser))
  }

  const logout = () => {
    setIsAuthenticated(false)
    setUser(null)
    localStorage.removeItem('aquacompute_auth')
    localStorage.removeItem('aquacompute_user')
  }

  return (
    <AuthContext.Provider value={{ isAuthenticated, user, login, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

export const useAuth = () => useContext(AuthContext)
