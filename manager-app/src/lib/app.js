import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'
import { createApi } from '@shared/api.js'

export const api = createApi('agriflow.manager.token')
export const Ctx = createContext(null)
export const useApp = () => useContext(Ctx)

export const kg = (n) => `${Number(n || 0).toLocaleString('en-IN', { maximumFractionDigits: 1 })} kg`
export const inr = (n) => '₹' + Math.round(n || 0).toLocaleString('en-IN')
export const dmy = (iso) => (iso ? new Date(iso.length === 10 ? iso + 'T00:00:00' : iso).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' }) : '—')
export const dt = (iso) => new Date(iso).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })

// Polling fetch: every screen stays in sync with the shared backend (farmer actions appear within seconds).
export function useFetch(path, interval = 5000) {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const alive = useRef(true)
  const load = useCallback(async () => {
    if (!path) return
    try { const d = await api.get(path); if (alive.current) { setData(d); setError(null) } } catch (e) { if (alive.current) setError(e.message) }
  }, [path])
  useEffect(() => {
    alive.current = true
    load()
    const id = interval ? setInterval(load, interval) : null
    return () => { alive.current = false; if (id) clearInterval(id) }
  }, [load, interval])
  return { data, error, reload: load }
}

// Run an action, toast the result, refresh dependents.
export function useAction() {
  const { toast, bump } = useApp()
  return async (fn, okMsg) => {
    try {
      const r = await fn()
      if (okMsg) toast(typeof okMsg === 'function' ? okMsg(r) : okMsg, 'ok')
      bump()
      return r
    } catch (e) {
      toast(e.message, 'err')
      return null
    }
  }
}
