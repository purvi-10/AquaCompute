import React, { createContext, useContext, useEffect, useState, useCallback } from 'react'
import { apiUrl } from '../config/api'

export interface User {
  id?: number
  name: string
  email: string
  provider?: string
  avatar_url?: string
  created_at?: string
}

export interface OAuthConfig {
  google: {
    enabled: boolean
    client_id: string
  }
  github: {
    enabled: boolean
    client_id: string
  }
}

interface AuthContextType {
  isAuthenticated: boolean
  user: User | null
  token: string | null
  oauthConfig: OAuthConfig | null
  login: (email: string, password: string) => Promise<void>
  register: (name: string, email: string, password: string) => Promise<void>
  loginWithGoogleCode: (code: string, redirectUri: string) => Promise<void>
  loginWithGitHubCode: (code: string, redirectUri: string) => Promise<void>
  loginWithGoogleCredential: (credential: string) => Promise<void>
  socialLoginDirect: (provider: 'Google' | 'GitHub', profile?: { name?: string; email?: string; avatar_url?: string }) => Promise<void>
  saveOAuthConfig: (config: {
    google_client_id?: string
    google_client_secret?: string
    github_client_id?: string
    github_client_secret?: string
  }) => Promise<void>
  refreshOAuthConfig: () => Promise<OAuthConfig | null>
  logout: () => Promise<void>
}

const AuthContext = createContext<AuthContextType>({
  isAuthenticated: false,
  user: null,
  token: null,
  oauthConfig: null,
  login: async () => {},
  register: async () => {},
  loginWithGoogleCode: async () => {},
  loginWithGitHubCode: async () => {},
  loginWithGoogleCredential: async () => {},
  socialLoginDirect: async () => {},
  saveOAuthConfig: async () => {},
  refreshOAuthConfig: async () => null,
  logout: async () => {},
})

const TOKEN_KEY = 'aquacompute_token'
const USER_KEY = 'aquacompute_user'

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem(TOKEN_KEY))
  const [oauthConfig, setOAuthConfig] = useState<OAuthConfig | null>(null)
  const [user, setUser] = useState<User | null>(() => {
    const saved = localStorage.getItem(USER_KEY)
    try {
      return saved ? JSON.parse(saved) : null
    } catch {
      return null
    }
  })

  const isAuthenticated = Boolean(token && user)

  const persistSession = (newToken: string, newUser: User) => {
    setToken(newToken)
    setUser(newUser)
    localStorage.setItem(TOKEN_KEY, newToken)
    localStorage.setItem(USER_KEY, JSON.stringify(newUser))
    localStorage.setItem('aquacompute_auth', 'true')
  }

  const clearSession = () => {
    setToken(null)
    setUser(null)
    localStorage.removeItem(TOKEN_KEY)
    localStorage.removeItem(USER_KEY)
    localStorage.removeItem('aquacompute_auth')
  }

  const refreshOAuthConfig = useCallback(async (): Promise<OAuthConfig | null> => {
    try {
      const res = await fetch(apiUrl('/api/auth/oauth/config'))
      if (res.ok) {
        const data = await res.json()
        setOAuthConfig(data)
        return data
      }
    } catch {
      // Backend may be starting or offline
    }
    return null
  }, [])

  useEffect(() => {
    refreshOAuthConfig()
  }, [refreshOAuthConfig])

  useEffect(() => {
    if (!token) return
    fetch(apiUrl('/api/auth/me'), {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then(async res => {
        if (!res.ok) {
          clearSession()
          return
        }
        const data = await res.json()
        if (data?.user) {
          setUser(data.user)
          localStorage.setItem(USER_KEY, JSON.stringify(data.user))
        }
      })
      .catch(() => {
        // Keep cached session if backend is temporarily unreachable
      })
  }, [token])

  const extractErrorMessage = (data: any, res: Response, fallback: string): string => {
    if (typeof data?.detail === 'string' && data.detail.trim()) {
      return data.detail
    }
    if (Array.isArray(data?.detail)) {
      return data.detail.map((e: any) => e.msg || JSON.stringify(e)).join('; ')
    }
    if (res.status === 404) {
      return 'Backend service endpoint not found (HTTP 404). Please verify VITE_API_BASE_URL.'
    }
    if (res.status === 409) {
      return 'An account with this email already exists.'
    }
    if (res.status === 429) {
      return 'Too many attempts. Please wait a few moments and try again.'
    }
    if (res.status === 502 || res.status === 503 || res.status === 504) {
      return 'Backend server is starting up or unavailable. Please retry in a few seconds.'
    }
    return fallback
  }

  const login = async (email: string, password: string) => {
    const res = await fetch(apiUrl('/api/auth/login'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password }),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      throw new Error(extractErrorMessage(data, res, 'Invalid email or password.'))
    }
    persistSession(data.token, data.user)
  }

  const register = async (name: string, email: string, password: string) => {
    const res = await fetch(apiUrl('/api/auth/register'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, email, password }),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      throw new Error(extractErrorMessage(data, res, 'Could not create account.'))
    }
    persistSession(data.token, data.user)
  }

  const loginWithGoogleCode = async (code: string, redirectUri: string) => {
    const res = await fetch(apiUrl('/api/auth/oauth/google'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ code, redirect_uri: redirectUri }),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      throw new Error(extractErrorMessage(data, res, 'Google authentication failed.'))
    }
    persistSession(data.token, data.user)
  }

  const loginWithGitHubCode = async (code: string, redirectUri: string) => {
    const res = await fetch(apiUrl('/api/auth/oauth/github'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ code, redirect_uri: redirectUri }),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      throw new Error(extractErrorMessage(data, res, 'GitHub authentication failed.'))
    }
    persistSession(data.token, data.user)
  }

  const loginWithGoogleCredential = async (credential: string) => {
    const res = await fetch(apiUrl('/api/auth/oauth/google'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ credential }),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      throw new Error(extractErrorMessage(data, res, 'Google ID verification failed.'))
    }
    persistSession(data.token, data.user)
  }

  const socialLoginDirect = async (
    provider: 'Google' | 'GitHub',
    profile?: { name?: string; email?: string; avatar_url?: string }
  ) => {
    const endpoint = provider === 'Google' ? apiUrl('/api/auth/oauth/google') : apiUrl('/api/auth/oauth/github')
    const email = profile?.email || `${provider.toLowerCase()}user@aquacompute.dev`
    const name = profile?.name || `${provider} User`
    const avatar_url = profile?.avatar_url || ''

    const res = await fetch(endpoint, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ provider, email, name, avatar_url }),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      throw new Error(data.detail || `${provider} sign-in failed.`)
    }
    persistSession(data.token, data.user)
  }

  const saveOAuthConfig = async (config: {
    google_client_id?: string
    google_client_secret?: string
    github_client_id?: string
    github_client_secret?: string
  }) => {
    const res = await fetch(apiUrl('/api/auth/oauth/setup'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(config),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      throw new Error(data.detail || 'Failed to update OAuth credentials.')
    }
    if (data.config) {
      setOAuthConfig(data.config)
    }
  }

  const logout = async () => {
    const currentToken = token
    clearSession()
    if (currentToken) {
      fetch(apiUrl('/api/auth/logout'), {
        method: 'POST',
        headers: { Authorization: `Bearer ${currentToken}` },
      }).catch(() => {})
    }
  }

  return (
    <AuthContext.Provider
      value={{
        isAuthenticated,
        user,
        token,
        oauthConfig,
        login,
        register,
        loginWithGoogleCode,
        loginWithGitHubCode,
        loginWithGoogleCredential,
        socialLoginDirect,
        saveOAuthConfig,
        refreshOAuthConfig,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export const useAuth = () => useContext(AuthContext)
