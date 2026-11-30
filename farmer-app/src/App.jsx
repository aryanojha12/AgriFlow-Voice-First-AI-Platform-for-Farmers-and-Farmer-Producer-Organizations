import { useEffect, useMemo, useState } from 'react'
import { House, Megaphone, Mic, Sprout, TrendingUp } from 'lucide-react'
import { AppCtx, api, makeTx, useApp } from './lib/app.js'
import { makeT } from './lib/i18n.js'
import Login from './screens/Login.jsx'
import Home from './screens/Home.jsx'
import Submit from './screens/Submit.jsx'
import Produce from './screens/Produce.jsx'
import { Collections, Payments, Receipt } from './screens/Lists.jsx'
import Diary from './screens/Diary.jsx'
import Farm from './screens/Farm.jsx'
import Assistant from './screens/Assistant.jsx'
import { Fpo, Help, Inputs, Machinery, Market } from './screens/Services.jsx'

const readLang = () => { try { return localStorage.getItem('agriflow.farmer.lang') || 'hinglish' } catch { return 'hinglish' } }
const NAV = ['home', 'farm', 'assistant', 'market', 'fpo']

export default function App() {
  const [lang, setLangState] = useState(readLang)
  const [me, setMe] = useState(null)
  const [booting, setBooting] = useState(api.hasToken())
  const [today, setToday] = useState(new Date().toLocaleDateString('en-CA'))
  const [screen, setScreen] = useState('home')
  const [receiptId, setReceiptId] = useState(null)

  const setLang = (l) => { setLangState(l); try { localStorage.setItem('agriflow.farmer.lang', l) } catch { /* ignore */ } }
  const t = useMemo(() => makeT(lang), [lang])

  useEffect(() => { document.documentElement.lang = lang === 'en' ? 'en' : 'hi' }, [lang])

  const refreshMe = () => api.get('/auth/me').then((u) => (u.role === 'farmer' ? setMe(u) : api.logout()))

  useEffect(() => {
    api.get('/health').then((h) => setToday(h.today)).catch(() => {})
    if (api.hasToken()) refreshMe().catch(() => api.logout()).finally(() => setBooting(false))
    const onLogout = () => setMe(null)
    window.addEventListener('agriflow:logout', onLogout)
    return () => window.removeEventListener('agriflow:logout', onLogout)
  }, [])

  const logout = () => { api.logout(); setMe(null); setScreen('home') }
  const go = (s) => { setScreen(s); window.scrollTo(0, 0) }
  const back = () => go('home')

  if (booting) return <div className="grid h-dvh place-items-center bg-leaf-900"><img src="/icon.svg" alt="AgriFlow" className="h-20 w-20 animate-pulse rounded-3xl" /></div>

  const screens = {
    home: <Home go={go} />,
    produce: <Produce back={back} go={go} />,
    submit: <Submit back={() => go('produce')} />,
    collections: <Collections back={back} openReceipt={(id) => { setReceiptId(id); go('receipt') }} />,
    receipt: <Receipt id={receiptId} back={() => go('collections')} />,
    payments: <Payments back={back} />,
    diary: <Diary back={back} />,
    farm: <Farm back={back} onLogout={logout} refreshMe={refreshMe} />,
    market: <Market back={back} />,
    help: <Help back={back} />,
    fpo: <Fpo back={back} />,
    inputs: <Inputs back={back} />,
    machinery: <Machinery back={back} />,
    assistant: <Assistant back={back} />,
  }

  return (
    <AppCtx.Provider value={{ lang, setLang, t, me, today }}>
      <div className="mx-auto min-h-dvh max-w-md bg-soil-100 shadow-2xl">
        {!me ? (
          <Login onLogin={(u) => { setMe(u); setScreen('home') }} />
        ) : (
          <>
            {screens[screen] || screens.home}
            {NAV.includes(screen) && screen !== 'assistant' && <BottomNav screen={screen} go={go} />}
          </>
        )}
      </div>
    </AppCtx.Provider>
  )
}

function BottomNav({ screen, go }) {
  const { lang } = useApp()
  const tx = makeTx(lang)
  const items = [
    ['home', House, tx('Home', 'होम', 'Home')], ['farm', Sprout, tx('My farm', 'मेरा खेत', 'Mera khet')],
    ['assistant', Mic, tx('Speak', 'बोलें', 'Bolein')], ['market', TrendingUp, tx('Mandi', 'मंडी', 'Mandi')],
    ['fpo', Megaphone, 'FPO'],
  ]
  return (
    <nav className="safe-bottom fixed inset-x-0 bottom-0 z-20 mx-auto max-w-md border-t border-soil-200 bg-white/95 px-1 pt-2 backdrop-blur">
      <ul className="grid grid-cols-5">
        {items.map(([k, Icon, label]) => (
          <li key={k}>
            <button onClick={() => go(k)} aria-current={screen === k ? 'page' : undefined}
              className={`flex min-h-14 w-full flex-col items-center justify-center rounded-2xl text-sm font-semibold ${screen === k ? 'text-leaf-800' : 'text-soil-500'}`}>
              {k === 'assistant'
                ? <span className="-mt-7 grid h-16 w-16 place-items-center rounded-full bg-clay-600 text-white shadow-lg ring-4 ring-white"><Icon size={30} /></span>
                : <Icon size={26} />}
              <span className="truncate">{label}</span>
            </button>
          </li>
        ))}
      </ul>
    </nav>
  )
}
