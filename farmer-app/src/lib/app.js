import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { createApi } from '@shared/api.js'

export const api = createApi('agriflow.farmer.token')

export const AppCtx = createContext(null)
export const useApp = () => useContext(AppCtx)

// Inline translation for one-off strings: tx('English', 'हिंदी', 'Hinglish')
export const makeTx = (lang) => (en, hi, hg) => (lang === 'hi' ? hi : lang === 'hinglish' ? (hg ?? en) : en)

export const addDays = (iso, n) => {
  const d = new Date(iso + 'T00:00:00')
  d.setDate(d.getDate() + n)
  return d.toLocaleDateString('en-CA')
}

export const rupees =(n) => '₹' + Math.round(n || 0).toLocaleString('en-IN')
export const kg = (n) => `${Number(n || 0).toLocaleString('en-IN', { maximumFractionDigits: 1 })}`
export const shortDate = (iso, lang) =>
  new Date(iso + (iso.length === 10 ? 'T00:00:00' : '')).toLocaleDateString(lang === 'hi' ? 'hi-IN' : 'en-IN', {
    day: 'numeric', month: 'short',
  })

// Fetch helper with polling so the screen stays in sync with the shared backend.
export function useFetch(path, { interval = 0, deps = [] } = {}) {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const load = useCallback(async () => {
    try {
      setData(await api.get(path))
      setError(null)
    } catch (e) {
      setError(e.message)
    }
  }, [path])
  useEffect(() => {
    load()
    if (!interval) return
    const id = setInterval(load, interval)
    const onFocus = () => load()
    window.addEventListener('focus', onFocus)
    return () => { clearInterval(id); window.removeEventListener('focus', onFocus) }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [load, interval, ...deps])
  return { data, error, reload: load }
}
