// Shared API client for both AgriFlow apps. Framework-free on purpose.
// Local development and Docker leave VITE_API_URL empty, so requests go to same-origin /api (proxied
// to the FastAPI backend). When the apps and the API are hosted separately, set VITE_API_URL at build
// time to the API's public address. It is a public URL; no secret is ever embedded in frontend code.

const raw = (import.meta.env.VITE_API_URL || '').trim().replace(/\/+$/, '').replace(/\/api$/, '')
const API_BASE = raw && !/^https?:\/\//.test(raw) ? `https://${raw}` : raw

export function createApi(storageKey) {
  const read = () => { try { return localStorage.getItem(storageKey) } catch { return null } }
  const write = (v) => { try { v ? localStorage.setItem(storageKey, v) : localStorage.removeItem(storageKey) } catch { /* storage unavailable */ } }
  let token = read()

  async function request(method, path, body) {
    const res = await fetch(`${API_BASE}/api${path}`, {
      method,
      headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
    if (res.status === 401 && token) {
      token = null
      write(null)
      window.dispatchEvent(new Event('agriflow:logout'))
    }
    const data = res.status === 204 ? null : await res.json().catch(() => null)
    if (!res.ok) {
      const detail = data?.detail
      const msg = Array.isArray(detail) ? detail.map((d) => d.msg).join(', ') : detail || `Request failed (${res.status})`
      throw new Error(msg)
    }
    return data
  }

  return {
    get: (p) => request('GET', p),
    post: (p, b = {}) => request('POST', p, b),
    setToken: (t) => { token = t; write(t) },
    hasToken: () => !!token,
    logout: () => { token = null; write(null) },
  }
}
