import { useEffect, useRef, useState } from 'react'
import { Camera, Phone, Send, Volume2, X } from 'lucide-react'
import { speak } from '@shared/speech.js'
import { addDays, api, makeTx, rupees, shortDate, useApp, useFetch } from '../lib/app.js'
import { CROP_ICON, cropLabel } from '../lib/i18n.js'
import { resizeImage } from '../lib/image.js'
import { BigButton, Card, Chip, DemoBadge, Empty, ErrorNote, Field, Pill, ScreenHeader, Stepper, Tabs, inputCls } from '../components/ui.jsx'

// ============================================================ 7. Market prices & opportunities
function Spark({ points }) {
  if (!points?.length) return null
  const vals = points.map((p) => p.modal)
  const min = Math.min(...vals), max = Math.max(...vals), span = max - min || 1
  const W = 120, H = 36
  const d = vals.map((v, i) => `${i ? 'L' : 'M'}${(i / (vals.length - 1)) * W},${H - ((v - min) / span) * (H - 4) - 2}`).join(' ')
  const up = vals.at(-1) >= vals[0]
  return (
    <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} aria-hidden className="shrink-0">
      <path d={d} fill="none" stroke={up ? '#237a43' : '#b4532a'} strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

export function Market({ back }) {
  const { lang, me } = useApp()
  const tx = makeTx(lang)
  const { data } = useFetch('/farmer/market', { interval: 60000 })
  const [open, setOpen] = useState(null)
  const mine = new Set(me.farmer.primary_crops)
  const prices = [...(data?.prices || [])].sort((a, b) => mine.has(b.crop_code) - mine.has(a.crop_code))
  return (
    <div className="pb-10">
      <ScreenHeader title={tx('Mandi prices', 'मंडी भाव', 'Mandi bhav')} onBack={back} />
      <div className="grid gap-3 p-4">
        <p className="flex items-center gap-2 rounded-2xl bg-turmeric-100 p-3 text-soil-700"><DemoBadge /> {tx('Indicative demo prices in Rs per quintal, not live mandi data.', 'अनुमानित डेमो भाव (₹/क्विंटल), लाइव मंडी डेटा नहीं।', 'Anumanit demo bhav (₹/quintal), live mandi data nahi.')}</p>
        {prices.map((p) => {
          const avg = Math.round(p.markets.reduce((a, m) => a + m.modal, 0) / p.markets.length)
          return (
            <Card key={p.crop_code} className="grid gap-2">
              <button onClick={() => setOpen(open === p.crop_code ? null : p.crop_code)} className="flex items-center gap-3 text-left">
                <span className="text-4xl" aria-hidden>{CROP_ICON[p.crop_code]}</span>
                <div className="min-w-0 flex-1">
                  <p className="text-xl font-bold">{cropLabel(p, lang)}</p>
                  <p className="text-2xl font-extrabold">₹{avg.toLocaleString('en-IN')}<span className="text-base font-semibold text-soil-500">/{tx('qtl', 'क्विंटल', 'qtl')}</span></p>
                  <p className={`font-bold ${p.change_7d >= 0 ? 'text-leaf-700' : 'text-clay-600'}`}>{p.change_7d >= 0 ? '▲' : '▼'} ₹{Math.abs(p.change_7d)} {tx('in 7 days', '7 दिन में', '7 din mein')}</p>
                </div>
                <Spark points={p.trend} />
              </button>
              {open === p.crop_code && (
                <div className="grid gap-2 rounded-2xl bg-soil-50 p-3">
                  {p.markets.map((m) => (
                    <div key={m.market} className="flex justify-between gap-2 text-lg"><span>📍 {m.market}</span><span className="font-bold">₹{m.modal.toLocaleString('en-IN')} <span className="text-sm font-normal text-soil-500">({m.min}-{m.max})</span></span></div>
                  ))}
                  <div className="mt-1 rounded-xl bg-leaf-50 p-2">
                    <p className="font-bold text-leaf-800">{tx('FPO buying rate', 'FPO खरीद भाव', 'FPO kharid bhav')}</p>
                    <p className="text-lg">A ₹{p.fpo_rates.A} · B ₹{p.fpo_rates.B} · C ₹{p.fpo_rates.C} /{tx('qtl', 'क्विंटल', 'qtl')}</p>
                  </div>
                </div>
              )}
            </Card>
          )
        })}
        <h2 className="px-1 pt-3 text-xl font-bold">💹 {tx('Selling opportunities & buyer updates', 'बेचने के मौके और खरीदार अपडेट', 'Bechne ke mauke aur buyer update')}</h2>
        {data?.opportunities.length === 0 && <Empty icon="💹" />}
        {data?.opportunities.map((a) => <AnnouncementCard key={a.id} a={a} />)}
      </div>
    </div>
  )
}

function AnnouncementCard({ a }) {
  const { lang } = useApp()
  const tx = makeTx(lang)
  const emoji = { meeting: '👥', opportunity: '💹', buyer_update: '🏪', advisory: '📢', announcement: '📣' }[a.kind] || '📣'
  const title = lang === 'hi' ? a.title_hi || a.title : a.title
  const body = lang === 'hi' ? a.body_hi || a.body : a.body
  return (
    <Card className="grid gap-1">
      <div className="flex items-start gap-3">
        <span className="text-3xl" aria-hidden>{emoji}</span>
        <div className="min-w-0 flex-1">
          <p className="text-lg font-bold leading-snug">{title}</p>
          {body && <p className="text-soil-700">{body}</p>}
          {a.event_date && <p className="mt-1 font-semibold text-leaf-800">📅 {shortDate(a.event_date, lang)}{a.location ? ` · 📍 ${a.location}` : ''}</p>}
        </div>
        <button onClick={() => speak(`${title}. ${body}`, lang)} aria-label={tx('Listen', 'सुनें', 'Sunein')} className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-leaf-50 text-leaf-700"><Volume2 size={22} /></button>
      </div>
    </Card>
  )
}

// ============================================================ 8. Agricultural support
export function Help({ back }) {
  const { lang } = useApp()
  const tx = makeTx(lang)
  const [tab, setTab] = useState('ask')
  const { data, reload } = useFetch('/farmer/support', { interval: 30000 })
  return (
    <div className="pb-10">
      <ScreenHeader title={tx('Crop help', 'फसल सहायता', 'Fasal sahayata')} onBack={back} />
      <Tabs value={tab} onChange={setTab} tabs={[['ask', tx('Ask', 'पूछें', 'Poochhein')], ['report', tx('Report', 'समस्या भेजें', 'Samasya bhejein')], ['advice', tx('Advisories', 'सलाह', 'Salah')]]} />
      {tab === 'ask' && <Ask topics={data?.topics || []} />}
      {tab === 'report' && <Report issues={data?.issues || []} onSaved={reload} />}
      {tab === 'advice' && <div className="grid gap-3 p-4">{data?.advisories.length === 0 && <Empty icon="📢" />}{data?.advisories.map((a) => <AnnouncementCard key={a.id} a={a} />)}</div>}
    </div>
  )
}

function Ask({ topics }) {
  const { lang } = useApp()
  const tx = makeTx(lang)
  const [q, setQ] = useState('')
  const [ans, setAns] = useState(null)
  const ask = async (question) => {
    setQ(question)
    const r = await api.post('/farmer/support/ask', { question, language: lang })
    setAns(r)
    speak(r.answer, lang)
  }
  return (
    <div className="grid gap-4 p-4">
      <div className="flex gap-2">
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder={tx('e.g. leaves turning yellow', 'जैसे: पत्ते पीले हो रहे हैं', 'Jaise: patte peele ho rahe hain')} className={inputCls}
          onKeyDown={(e) => e.key === 'Enter' && q.trim() && ask(q)} />
        <button onClick={() => q.trim() && ask(q)} aria-label={tx('Ask', 'पूछें', 'Poochhein')} className="grid h-14 w-14 shrink-0 place-items-center rounded-2xl bg-leaf-700 text-white"><Send /></button>
      </div>
      <div className="flex flex-wrap gap-2">
        {topics.map((tp) => <Chip key={tp.id} onClick={() => ask(tp.title[lang])}>{tp.crops[0] ? CROP_ICON[tp.crops[0]] + ' ' : ''}{tp.title[lang]}</Chip>)}
      </div>
      {ans && (
        <Card className="grid gap-2 ring-2 ring-leaf-600">
          {ans.title && <p className="text-xl font-bold">🩺 {ans.title}</p>}
          <p className="text-lg leading-relaxed">{ans.answer}</p>
          <p className="rounded-xl bg-turmeric-100 p-2 text-sm text-soil-700">⚠️ {ans.disclaimer}</p>
          <div className="flex items-center justify-between">
            <span className="text-xs text-soil-500">{ans.source}</span>
            <button onClick={() => speak(ans.answer, lang)} className="flex min-h-11 items-center gap-1 font-bold text-leaf-700"><Volume2 size={20} />{tx('Listen', 'सुनें', 'Sunein')}</button>
          </div>
        </Card>
      )}
    </div>
  )
}

function Report({ issues, onSaved }) {
  const { lang } = useApp()
  const tx = makeTx(lang)
  const [crops, setCrops] = useState([])
  const [cropId, setCropId] = useState(null)
  const [desc, setDesc] = useState('')
  const [photo, setPhoto] = useState(null)
  const [error, setError] = useState(null)
  const [done, setDone] = useState(null)
  const fileRef = useRef(null)
  useEffect(() => { api.get('/crops').then(setCrops) }, [])
  const pick = async (e) => {
    try { setPhoto(await resizeImage(e.target.files?.[0])) } catch (err) { setError(err.message) }
  }
  const send = async () => {
    setError(null)
    try {
      const r = await api.post('/farmer/issues', { description: desc, crop_id: cropId, photo })
      setDone(r.code); setDesc(''); setPhoto(null); setCropId(null); onSaved()
    } catch (e) { setError(e.message) }
  }
  return (
    <div className="grid gap-4 p-4">
      {done && <p className="rounded-2xl bg-leaf-100 p-4 text-lg font-bold text-leaf-800">✅ {tx('Sent to FPO agronomist', 'FPO विशेषज्ञ को भेजा', 'FPO visheshagya ko bheja')}: {done}</p>}
      <div className="flex flex-wrap gap-2">{crops.map((c) => <Chip key={c.id} active={cropId === c.id} onClick={() => setCropId(c.id)}>{CROP_ICON[c.code]} {cropLabel(c, lang)}</Chip>)}</div>
      <textarea value={desc} onChange={(e) => setDesc(e.target.value)} rows={3} maxLength={1000}
        placeholder={tx('Describe the problem', 'समस्या बताएं', 'Samasya batayein')} className="w-full rounded-2xl bg-white p-4 text-lg ring-2 ring-soil-200 focus:ring-leaf-600" />
      <input ref={fileRef} type="file" accept="image/*" capture="environment" className="hidden" onChange={pick} />
      {photo ? (
        <div className="relative">
          <img src={photo} alt={tx('Crop photo', 'फसल की फोटो', 'Fasal ki photo')} className="max-h-64 w-full rounded-2xl object-cover" />
          <button onClick={() => setPhoto(null)} aria-label="remove" className="absolute right-2 top-2 grid h-10 w-10 place-items-center rounded-full bg-white/90"><X /></button>
        </div>
      ) : (
        <BigButton variant="ghost" onClick={() => fileRef.current?.click()}><Camera size={26} />{tx('Add photo', 'फोटो जोड़ें', 'Photo jodein')}</BigButton>
      )}
      <ErrorNote error={error} />
      <BigButton disabled={desc.trim().length < 3} onClick={send}><Send size={24} />{tx('Send to FPO', 'FPO को भेजें', 'FPO ko bhejein')}</BigButton>
      <h2 className="px-1 pt-2 text-xl font-bold">{tx('My reports', 'मेरी शिकायतें', 'Meri reports')}</h2>
      {issues.length === 0 && <Empty icon="🩺" />}
      {issues.map((i) => (
        <Card key={i.id} className="grid gap-2">
          <div className="flex items-center justify-between gap-2">
            <p className="font-bold">{i.crop_code ? CROP_ICON[i.crop_code] + ' ' : ''}{i.code} · {shortDate(i.created_at.slice(0, 10), lang)}</p>
            <Pill tone={i.status === 'answered' ? 'good' : 'warn'}>{i.status === 'answered' ? tx('Answered', 'जवाब आया', 'Jawab aaya') : tx('Waiting', 'इंतज़ार', 'Intezaar')}</Pill>
          </div>
          <p className="text-soil-700">{i.description}</p>
          {i.photo && <img src={i.photo} alt="" className="max-h-40 rounded-xl object-cover" />}
          {i.response && <p className="rounded-xl bg-leaf-50 p-3"><b>{i.responded_by}:</b> {i.response}</p>}
        </Card>
      ))}
    </div>
  )
}

// ============================================================ 9. FPO communication
export function Fpo({ back }) {
  const { lang } = useApp()
  const tx = makeTx(lang)
  const [tab, setTab] = useState('news')
  const { data: news } = useFetch('/farmer/announcements', { interval: 30000 })
  const { data: notifs } = useFetch('/farmer/notifications', { interval: 15000 })
  const { data: msgs, reload } = useFetch('/farmer/messages', { interval: 30000 })
  useEffect(() => { api.post('/farmer/notifications/read-all').catch(() => {}) }, [])
  return (
    <div className="pb-10">
      <ScreenHeader title={tx('FPO', 'FPO', 'FPO')} onBack={back} />
      <Tabs value={tab} onChange={setTab} tabs={[['news', '📣 ' + tx('News', 'सूचना', 'Suchna')], ['alerts', '🔔 ' + tx('Alerts', 'अलर्ट', 'Alert')], ['contact', '✉️ ' + tx('Contact', 'संपर्क', 'Sampark')]]} />
      {tab === 'news' && <div className="grid gap-3 p-4">{news?.length === 0 && <Empty icon="📣" />}{news?.map((a) => <AnnouncementCard key={a.id} a={a} />)}</div>}
      {tab === 'alerts' && (
        <div className="grid gap-3 p-4">
          {notifs?.length === 0 && <Empty icon="🔔" />}
          {notifs?.map((n) => (
            <Card key={n.id} className={`flex gap-3 ${n.read ? '' : 'ring-2 ring-turmeric-400'}`}>
              <span className="text-3xl" aria-hidden>{{ payment: '💰', collection: '⚖️', welcome: '🙏' }[n.kind] || '🔔'}</span>
              <div><p className="text-lg font-semibold leading-snug">{lang === 'hi' ? n.title_hi || n.title : n.title}</p>
                <p className="text-sm text-soil-500">{new Date(n.created_at).toLocaleString(lang === 'hi' ? 'hi-IN' : 'en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })}</p></div>
            </Card>
          ))}
        </div>
      )}
      {tab === 'contact' && <Contact msgs={msgs || []} onSent={reload} />}
    </div>
  )
}

function Contact({ msgs, onSent }) {
  const { lang } = useApp()
  const tx = makeTx(lang)
  const [subject, setSubject] = useState('')
  const [body, setBody] = useState('')
  const [error, setError] = useState(null)
  const send = async () => {
    try { await api.post('/farmer/messages', { subject, body }); setSubject(''); setBody(''); setError(null); onSent() } catch (e) { setError(e.message) }
  }
  return (
    <div className="grid gap-4 p-4">
      <Card className="flex items-center gap-3 bg-leaf-800 text-white">
        <Phone size={30} />
        <div><p className="text-lg font-bold">{tx('FPO office (demo)', 'FPO दफ़्तर (डेमो)', 'FPO office (demo)')}</p><p className="text-2xl font-extrabold tracking-wide">9000000001</p>
          <p className="text-white/75">{tx('10 AM - 5 PM, Mon-Sat', 'सुबह 10 - शाम 5, सोम-शनि', 'Subah 10 - shaam 5, Som-Shani')}</p></div>
      </Card>
      <Field label={tx('Subject', 'विषय', 'Vishay')}><input className={inputCls} value={subject} onChange={(e) => setSubject(e.target.value)} /></Field>
      <textarea value={body} onChange={(e) => setBody(e.target.value)} rows={3} maxLength={1000} placeholder={tx('Your message', 'आपका संदेश', 'Aapka message')}
        className="w-full rounded-2xl bg-white p-4 text-lg ring-2 ring-soil-200 focus:ring-leaf-600" />
      <ErrorNote error={error} />
      <BigButton disabled={body.trim().length < 2} onClick={send}><Send size={24} />{tx('Send to FPO', 'FPO को भेजें', 'FPO ko bhejein')}</BigButton>
      {msgs.map((m) => (
        <Card key={m.id} className="grid gap-2">
          <div className="flex justify-between gap-2"><p className="font-bold">{m.subject}</p><Pill tone={m.status === 'replied' ? 'good' : 'warn'}>{m.status === 'replied' ? tx('Replied', 'जवाब आया', 'Jawab aaya') : tx('Sent', 'भेजा', 'Bheja')}</Pill></div>
          <p className="text-soil-700">{m.body}</p>
          {m.reply && <p className="rounded-xl bg-leaf-50 p-3"><b>{m.replied_by}:</b> {m.reply}</p>}
        </Card>
      ))}
    </div>
  )
}

// ============================================================ 10. Inputs & machinery
const CAT = { seed: ['🌱', 'Seeds', 'बीज', 'Beej'], fertilizer: ['🧪', 'Fertilizer', 'खाद', 'Khad'], pesticide: ['🧴', 'Crop protection', 'दवा', 'Dawa'], other: ['📦', 'Other', 'अन्य', 'Anya'] }
const ORDER_ST = { requested: ['warn', 'Requested', 'अनुरोध भेजा', 'Request bheji'], approved: ['info', 'Approved', 'मंज़ूर', 'Approved'], ready: ['good', 'Ready for pickup', 'लेने को तैयार', 'Lene ko taiyar'],
  delivered: ['default', 'Delivered', 'मिल गया', 'Mil gaya'], rejected: ['bad', 'Rejected', 'अस्वीकार', 'Reject'], confirmed: ['good', 'Confirmed', 'पक्का', 'Pakka'],
  completed: ['default', 'Completed', 'पूरा', 'Poora'], cancelled: ['bad', 'Cancelled', 'रद्द', 'Cancel'] }

export function Inputs({ back }) {
  const { lang } = useApp()
  const tx = makeTx(lang)
  const { data, reload } = useFetch('/farmer/inputs')
  const [ordering, setOrdering] = useState(null)
  const [qty, setQty] = useState(1)
  const [error, setError] = useState(null)
  const [ok, setOk] = useState(null)
  const order = async (p) => {
    setError(null)
    try { const o = await api.post('/farmer/input-orders', { product_id: p.id, quantity: parseFloat(qty) }); setOk(o.code); setOrdering(null); reload() } catch (e) { setError(e.message) }
  }
  return (
    <div className="pb-10">
      <ScreenHeader title={tx('Seeds & fertilizer', 'खाद-बीज', 'Khad-beej')} onBack={back} />
      <div className="grid gap-3 p-4">
        {ok && <p className="rounded-2xl bg-leaf-100 p-4 text-lg font-bold text-leaf-800">✅ {tx('Order placed', 'ऑर्डर हो गया', 'Order ho gaya')}: {ok}</p>}
        {data?.products.map((p) => (
          <Card key={p.id} className="grid gap-3">
            <div className="flex items-center gap-3">
              <span className="grid h-14 w-14 shrink-0 place-items-center rounded-2xl bg-leaf-50 text-3xl" aria-hidden>{CAT[p.category][0]}</span>
              <div className="min-w-0 flex-1">
                <p className="text-lg font-bold leading-tight">{lang === 'hi' ? p.name_hi : p.name}</p>
                <p className="text-soil-500">{tx(...CAT[p.category].slice(1))} · ₹{p.price.toLocaleString('en-IN')}/{p.unit}</p>
              </div>
              {p.in_stock ? (
                <button onClick={() => { setOrdering(ordering === p.id ? null : p.id); setQty(1); setError(null) }} className="min-h-12 rounded-2xl bg-leaf-700 px-4 text-lg font-bold text-white">{tx('Order', 'मंगाएं', 'Mangayein')}</button>
              ) : <Pill tone="bad">{tx('Out of stock', 'खत्म', 'Khatam')}</Pill>}
            </div>
            {ordering === p.id && (
              <div className="grid gap-2 rounded-2xl bg-soil-50 p-3">
                <Stepper value={qty} onChange={setQty} min={1} label="quantity" />
                <p className="text-center text-lg">{qty || 0} {p.unit} = <b>{rupees((parseFloat(qty) || 0) * p.price)}</b></p>
                <ErrorNote error={error} />
                <BigButton disabled={!(parseFloat(qty) > 0)} onClick={() => order(p)}>{tx('Confirm order', 'ऑर्डर पक्का करें', 'Order pakka karein')}</BigButton>
              </div>
            )}
          </Card>
        ))}
        <h2 className="px-1 pt-3 text-xl font-bold">{tx('My orders', 'मेरे ऑर्डर', 'Mere order')}</h2>
        {data?.orders.length === 0 && <Empty icon="🛒" />}
        {data?.orders.map((o) => {
          const [tone, ...lbl] = ORDER_ST[o.status] || ORDER_ST.requested
          return (
            <Card key={o.id} className="flex items-center gap-3 !py-3">
              <div className="min-w-0 flex-1"><p className="font-bold">{o.quantity} {o.unit} {lang === 'hi' ? o.product_hi : o.product}</p><p className="text-sm text-soil-500">{o.code} · {rupees(o.amount)}{o.note ? ` · ${o.note}` : ''}</p></div>
              <Pill tone={tone}>{tx(...lbl)}</Pill>
            </Card>
          )
        })}
      </div>
    </div>
  )
}

export function Machinery({ back }) {
  const { lang, today } = useApp()
  const tx = makeTx(lang)
  const [day, setDay] = useState(1)
  const date = addDays(today, day)
  const { data, reload } = useFetch(`/farmer/machinery?on=${date}`, { deps: [date] })
  const [booking, setBooking] = useState(null)
  const [dur, setDur] = useState(1)
  const [error, setError] = useState(null)
  const [ok, setOk] = useState(null)
  const book = async (e) => {
    setError(null)
    try { const b = await api.post('/farmer/machinery-bookings', { equipment_id: e.id, booking_date: date, duration: parseFloat(dur) }); setOk(b.code); setBooking(null); reload() } catch (err) { setError(err.message) }
  }
  const unit = (u) => ({ hour: tx('hour', 'घंटा', 'ghanta'), day: tx('day', 'दिन', 'din'), acre: tx('acre', 'एकड़', 'acre') })[u]
  return (
    <div className="pb-10">
      <ScreenHeader title={tx('Book machinery', 'मशीन बुकिंग', 'Machine booking')} onBack={back} />
      <div className="grid gap-3 p-4">
        <div className="flex gap-2 overflow-x-auto pb-1">
          {[0, 1, 2, 3, 4, 5, 6].map((n) => (
            <button key={n} onClick={() => setDay(n)} className={`min-h-16 min-w-16 shrink-0 rounded-2xl px-2 font-bold ${day === n ? 'bg-leaf-700 text-white' : 'bg-white shadow-sm'}`}>
              <span className="block text-sm font-semibold opacity-80">{n === 0 ? tx('Today', 'आज', 'Aaj') : n === 1 ? tx('Tmrw', 'कल', 'Kal') : ''}</span>{shortDate(addDays(today, n), lang)}
            </button>
          ))}
        </div>
        {ok && <p className="rounded-2xl bg-leaf-100 p-4 text-lg font-bold text-leaf-800">✅ {tx('Request sent', 'अनुरोध भेजा', 'Request bheji')}: {ok}. {tx('FPO will confirm.', 'FPO पुष्टि करेगा।', 'FPO confirm karega.')}</p>}
        {data?.equipment.map((e) => (
          <Card key={e.id} className="grid gap-3">
            <div className="flex items-center gap-3">
              <span className="grid h-14 w-14 shrink-0 place-items-center rounded-2xl bg-leaf-50 text-3xl" aria-hidden>🚜</span>
              <div className="min-w-0 flex-1">
                <p className="text-lg font-bold">{lang === 'hi' ? e.name_hi : e.name}</p>
                <p className="text-soil-500">₹{e.rate}/{unit(e.rate_unit)} · {e.free_units}/{e.units} {tx('free', 'खाली', 'khali')}</p>
              </div>
              {e.available ? (
                <button onClick={() => { setBooking(booking === e.id ? null : e.id); setDur(1); setError(null) }} className="min-h-12 rounded-2xl bg-leaf-700 px-4 text-lg font-bold text-white">{tx('Book', 'बुक', 'Book')}</button>
              ) : <Pill tone="bad">{tx('Booked', 'बुक है', 'Book hai')}</Pill>}
            </div>
            {booking === e.id && (
              <div className="grid gap-2 rounded-2xl bg-soil-50 p-3">
                <p className="font-semibold">{tx('How many', 'कितने', 'Kitne')} {unit(e.rate_unit)}?</p>
                <Stepper value={dur} onChange={setDur} min={1} label="duration" />
                <p className="text-center text-lg">≈ <b>{rupees((parseFloat(dur) || 0) * e.rate)}</b> · {shortDate(date, lang)}</p>
                <ErrorNote error={error} />
                <BigButton onClick={() => book(e)}>{tx('Send booking request', 'बुकिंग अनुरोध भेजें', 'Booking request bhejein')}</BigButton>
              </div>
            )}
          </Card>
        ))}
        <h2 className="px-1 pt-3 text-xl font-bold">{tx('My bookings', 'मेरी बुकिंग', 'Meri booking')}</h2>
        {data?.bookings.length === 0 && <Empty icon="🚜" />}
        {data?.bookings.map((b) => {
          const [tone, ...lbl] = ORDER_ST[b.status] || ORDER_ST.requested
          return (
            <Card key={b.id} className="flex items-center gap-3 !py-3">
              <div className="min-w-0 flex-1"><p className="font-bold">{lang === 'hi' ? b.equipment_hi : b.equipment}</p><p className="text-sm text-soil-500">{b.code} · {shortDate(b.booking_date, lang)} · {b.duration} {unit(b.rate_unit)} · ≈{rupees(b.estimated_cost)}</p></div>
              <Pill tone={tone}>{tx(...lbl)}</Pill>
            </Card>
          )
        })}
      </div>
    </div>
  )
}
