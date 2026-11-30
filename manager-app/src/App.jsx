import { useCallback, useEffect, useRef, useState } from 'react'
import { Bell, Boxes, ClipboardList, FileBarChart, Handshake, IndianRupee, LayoutDashboard, LogOut, Menu, Mic, RotateCcw, Scale, Truck, Users, X } from 'lucide-react'
import { Ctx, api, useFetch } from './lib/app.js'
import { Badge, Button, Demo } from './components/ui.jsx'
import { PAGE_LABEL, VoiceDock } from './components/Assistant.jsx'
import { useVoiceAgent } from './lib/voice.js'
import Voice from './pages/Voice.jsx'
import Overview from './pages/Overview.jsx'
import Collections from './pages/Collections.jsx'
import Farmers from './pages/Farmers.jsx'
import Inventory from './pages/Inventory.jsx'
import Orders from './pages/Orders.jsx'
import Dispatch from './pages/Dispatch.jsx'
import Payments from './pages/Payments.jsx'
import Requests from './pages/Requests.jsx'
import Reports from './pages/Reports.jsx'

const NAV = [
  ['voice', 'Voice desk', Mic], ['overview', 'Overview', LayoutDashboard], ['collections', 'Collections & quality', Scale], ['farmers', 'Farmers', Users],
  ['inventory', 'Inventory', Boxes], ['orders', 'Buyers & orders', Handshake], ['dispatch', 'Matching & dispatch', Truck],
  ['payments', 'Payments', IndianRupee], ['requests', 'Farmer requests', ClipboardList], ['reports', 'Daily report', FileBarChart],
]
const PAGES = { voice: Voice, overview: Overview, collections: Collections, farmers: Farmers, inventory: Inventory, orders: Orders, dispatch: Dispatch, payments: Payments, requests: Requests, reports: Reports }

export default function App() {
  const [me, setMe] = useState(null)
  const [booting, setBooting] = useState(api.hasToken())
  useEffect(() => {
    if (api.hasToken()) api.get('/auth/me').then((u) => (u.role === 'farmer' ? api.logout() : setMe(u))).catch(() => api.logout()).finally(() => setBooting(false))
    const out = () => setMe(null)
    window.addEventListener('agriflow:logout', out)
    return () => window.removeEventListener('agriflow:logout', out)
  }, [])
  if (booting) return null
  return me ? <Shell me={me} onLogout={() => { api.logout(); setMe(null) }} /> : <Login onLogin={setMe} />
}

function Login({ onLogin }) {
  const [users, setUsers] = useState([])
  const [err, setErr] = useState(null)
  useEffect(() => {
    Promise.all([api.get('/auth/demo-users?role=manager'), api.get('/auth/demo-users?role=staff')]).then(([a, b]) => setUsers([...a, ...b])).catch((e) => setErr(e.message))
  }, [])
  const pick = async (u) => { const r = await api.post('/auth/demo-login', { user_id: u.id }); api.setToken(r.token); onLogin(r.user) }
  return (
    <div className="grid min-h-full place-items-center bg-forest-950 p-4">
      <div className="w-full max-w-md rounded-xl bg-card p-6 shadow-2xl sm:p-8">
        <div className="mb-6 flex items-center gap-3">
          <img src="/icon.svg" alt="" className="h-11 w-11 rounded-lg" />
          <div><h1 className="text-xl font-bold">AgriFlow FPO Manager</h1><p className="text-ink-2">Sehore Kisan Producer Company <Demo /></p></div>
        </div>
        <p className="mb-2 text-[12px] font-semibold uppercase tracking-wide text-ink-3">Sign in (demo accounts)</p>
        {err && <p className="mb-2 rounded-lg bg-clay-100 p-3 text-clay-600">Backend not reachable: {err}</p>}
        <div className="grid gap-2">
          {users.map((u) => (
            <button key={u.id} onClick={() => pick(u)} className="flex items-center justify-between gap-3 rounded-lg border border-line p-4 text-left hover:border-forest-500 hover:bg-forest-50">
              <span><span className="block font-semibold">{u.name}</span><span className="text-[13px] text-ink-3">{u.role === 'manager' ? 'Manager: can approve dispatch and payments' : 'Staff: weighment, records, requests'}</span></span>
              <Badge tone={u.role === 'manager' ? 'dark' : 'muted'}>{u.role}</Badge>
            </button>
          ))}
        </div>
        <p className="mt-4 text-[12.5px] text-ink-3">Production will use Supabase Auth; demo login can be switched off with ALLOW_DEMO_LOGIN=false.</p>
      </div>
    </div>
  )
}

function Shell({ me, onLogout }) {
  const [page, setPage] = useState(() => { try { return localStorage.getItem('agriflow.manager.view') || 'voice' } catch { return 'voice' } })
  const [menu, setMenu] = useState(false)
  const [tick, setTick] = useState(0)
  const [toasts, setToasts] = useState([])
  const [crops, setCrops] = useState([])
  const [today, setToday] = useState(new Date().toLocaleDateString('en-CA'))
  const bump = useCallback(() => setTick((t) => t + 1), [])
  const toast = useCallback((text, kind = 'ok') => {
    const id = Math.random()
    setToasts((t) => [...t, { id, text, kind }])
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 5000)
  }, [])
  const go = useCallback((p) => { setPage(p); setMenu(false); try { localStorage.setItem('agriflow.manager.view', p) } catch { /* ignore */ } }, [])
  const agent = useVoiceAgent({ onNavigate: go, onChanged: bump })
  useEffect(() => { api.get('/crops').then(setCrops); api.get('/health').then((h) => setToday(h.today)) }, [])

  // live alert when a farmer submits produce (from the Farmer App) or requests something
  const { data: cols } = useFetch('/collections', 4000)
  const lastId = useRef(null)
  useEffect(() => {
    if (!cols?.length) return
    const maxId = Math.max(...cols.map((c) => c.id))
    if (lastId.current !== null && maxId > lastId.current) {
      cols.filter((c) => c.id > lastId.current).forEach((c) => toast(`New collection ${c.code}: ${c.farmer_name}, ${c.declared_qty_kg} kg ${c.crop}${c.source === 'voice' ? ' (voice)' : ''}`, 'new'))
      bump()
    }
    lastId.current = maxId
  }, [cols, toast, bump])
  const { data: o } = useFetch(`/dashboard/overview?t=${tick}`, 6000)
  const { data: req } = useFetch(`/requests/summary?t=${tick}`, 6000)
  const { data: notes } = useFetch(`/notifications?t=${tick}`, 8000)
  const [bellOpen, setBellOpen] = useState(false)
  const unread = notes?.filter((n) => !n.read).length || 0
  const badge = {
    collections: (o?.kpis.awaiting_weighment || 0) + (o?.kpis.awaiting_acceptance || 0) + (req?.pickups_requested || 0),
    dispatch: o?.kpis.dispatch_awaiting_approval, payments: o?.kpis.payments_pending_count,
    requests: req ? req.inputs_requested + req.bookings_requested + req.issues_open + req.messages_open : 0,
  }
  const Page = PAGES[page] || Voice
  const resetDemo = async () => {
    if (!window.confirm('Reset all demo data? Records created during this demo will be removed.')) return
    await api.post('/demo/reset'); agent.reset(); toast('Demo data reset', 'ok'); bump()
  }

  return (
    <Ctx.Provider value={{ me, go, tick, bump, toast, crops, today, agent }}>
      <div className="flex h-full">
        {menu && <button aria-label="Close menu" className="fixed inset-0 z-30 bg-forest-950/40 lg:hidden" onClick={() => setMenu(false)} />}
        <nav aria-label="Main" className={`fixed inset-y-0 left-0 z-40 w-60 shrink-0 flex-col bg-forest-950 text-white lg:static lg:flex ${menu ? 'flex' : 'hidden'}`}>
          <div className="flex items-center gap-2.5 px-5 py-5">
            <img src="/icon.svg" alt="" className="h-9 w-9 rounded-lg" />
            <div className="flex-1"><p className="text-base font-bold leading-tight">AgriFlow</p><p className="text-[11.5px] text-white/55">FPO operations</p></div>
            <button onClick={() => setMenu(false)} aria-label="Close menu" className="lg:hidden"><X size={20} /></button>
          </div>
          <ul className="flex-1 space-y-0.5 overflow-y-auto px-3">
            {NAV.map(([k, label, Icon]) => (
              <li key={k}>
                <button onClick={() => go(k)} aria-current={page === k ? 'page' : undefined}
                  className={`flex h-10 w-full items-center gap-3 rounded-md px-3 text-[13.5px] font-medium ${page === k ? 'bg-white/12 text-white' : 'text-white/70 hover:bg-white/6 hover:text-white'}`}>
                  <Icon size={17} /><span className="flex-1 text-left">{label}</span>
                  {!!badge[k] && <span className="num grid h-5 min-w-5 place-items-center rounded-md bg-wheat-500 px-1.5 text-[11px] font-bold text-forest-950">{badge[k]}</span>}
                </button>
              </li>
            ))}
          </ul>
          <div className="m-3 rounded-lg border border-white/10 p-3 text-[12px] text-white/60">
            <p className="font-semibold text-white/90">{me.name}</p>
            <p className="capitalize">{me.role}{me.role === 'staff' ? ' · cannot approve' : ''}</p>
            <div className="mt-2 flex gap-2">
              <button onClick={resetDemo} className="flex items-center gap-1 hover:text-white" title="Reset demo data"><RotateCcw size={13} />Reset demo</button>
              <button onClick={onLogout} className="ml-auto flex items-center gap-1 hover:text-white"><LogOut size={13} />Sign out</button>
            </div>
          </div>
        </nav>

        <div className="flex min-w-0 flex-1 flex-col">
          <header className="flex h-14 shrink-0 items-center gap-3 border-b border-line bg-card px-3 sm:px-6">
            <button onClick={() => setMenu(true)} aria-label="Open menu" className="grid h-9 w-9 place-items-center rounded-md hover:bg-forest-50 lg:hidden"><Menu size={20} /></button>
            <p className="font-semibold">{PAGE_LABEL[page] || 'Overview'}</p>
            <span className="hidden items-center gap-1.5 border-l border-line pl-3 text-[12.5px] text-ink-3 sm:flex"><span className="h-2 w-2 rounded-full bg-forest-500" />Live data shared with the Farmer App <Demo /></span>
            <div className="flex-1" />
            <div className="relative">
              <button onClick={() => { setBellOpen(!bellOpen); if (!bellOpen && unread) api.post('/notifications/read-all').then(bump) }} aria-label="Notifications"
                className="relative grid h-9 w-9 place-items-center rounded-md hover:bg-forest-50"><Bell size={19} />
                {!!unread && <span className="absolute -right-0.5 -top-0.5 grid h-4 min-w-4 place-items-center rounded-full bg-clay-600 px-1 text-[10px] font-bold text-white">{unread}</span>}</button>
              {bellOpen && (
                <div className="absolute right-0 top-11 z-30 max-h-96 w-[min(24rem,85vw)] overflow-y-auto rounded-xl border border-line bg-card p-2 shadow-xl">
                  {notes?.length === 0 && <p className="p-4 text-center text-ink-3">No notifications</p>}
                  {notes?.map((n) => <p key={n.id} className={`rounded-md px-3 py-2 text-[13px] ${n.read ? 'text-ink-2' : 'bg-wheat-100/60 font-semibold'}`}>{n.title}</p>)}
                </div>
              )}
            </div>
            {page !== 'voice' && <Button onClick={() => go('voice')}><Mic size={16} /><span className="hidden sm:inline">Voice desk</span></Button>}
          </header>
          <main className={`min-w-0 flex-1 overflow-y-auto px-3 py-5 sm:px-6 ${page === 'voice' ? '' : 'pb-36'}`}><Page /></main>
        </div>

        {page !== 'voice' && <VoiceDock agent={agent} page={page} />}

        <div className="pointer-events-none fixed left-1/2 top-16 z-50 grid w-[min(560px,92vw)] -translate-x-1/2 gap-2" aria-live="polite">
          {toasts.map((t) => (
            <div key={t.id} className={`flash pointer-events-auto flex items-center gap-2 rounded-lg px-4 py-3 text-[13.5px] font-semibold shadow-lg ${t.kind === 'err' ? 'bg-clay-600 text-white' : t.kind === 'new' ? 'bg-wheat-100 text-ink ring-1 ring-wheat-500' : 'bg-forest-900 text-white'}`}>
              {t.kind === 'new' && <Bell size={15} className="shrink-0" />}{t.text}
            </div>
          ))}
        </div>
      </div>
    </Ctx.Provider>
  )
}
