/**
 * Centralized API base URL configuration for AquaCompute.
 *
 * In production (e.g. deployed on Vercel), VITE_API_BASE_URL points to the
 * backend hosting service (e.g. https://<render-backend-service>.onrender.com).
 * In development, VITE_API_BASE_URL defaults to empty string (''), using relative paths
 * so that Vite's development proxy handles requests seamlessly.
 */

const rawBaseUrl = import.meta.env.VITE_API_BASE_URL || ''
export const API_BASE_URL: string = typeof rawBaseUrl === 'string' ? rawBaseUrl.replace(/\/+$/, '') : ''

/**
 * Resolves an API path against the configured API_BASE_URL.
 *
 * Examples:
 * - apiUrl('/api/auth/login') -> 'https://api.render.com/api/auth/login' (production)
 * - apiUrl('/api/auth/login') -> '/api/auth/login' (development proxy)
 * - apiUrl('/chat')           -> 'https://api.render.com/chat' (production)
 * - apiUrl('/chat')           -> '/chat' (development proxy)
 */
export function apiUrl(path: string): string {
  const normalizedPath = path.startsWith('/') ? path : `/${path}`
  return `${API_BASE_URL}${normalizedPath}`
}
