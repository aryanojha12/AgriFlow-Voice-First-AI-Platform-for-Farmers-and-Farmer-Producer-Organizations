import { useEffect, useState } from 'react'
import { CheckCircle2, Plus, Truck } from 'lucide-react'
import { addDays, api, kg, makeTx, shortDate, useApp, useFetch } from '../lib/app.js'
import { CROP_ICON, cropLabel } from '../lib/i18n.js'
import { BigButton, Card, Empty, ErrorNote, Pill, ScreenHeader, Stepper, Tabs } from '../components/ui.jsx'

const STATUS = {
  available: ['warn', 'Available at home', 'घर पर उपलब्ध', 'Ghar par available'],
  collection_requested: ['info', 'Pickup requested', 'उठाने का अनुरोध', 'Pickup request'],
  scheduled: ['good', 'Pickup scheduled', 'गाड़ी तय', 'Gaadi tay'],
  collected: ['good', 'Collected', 'उठा लिया', 'Collected'],
  cancelled: ['bad', 'Cancelled', 'रद्द', 'Cancel'],
}

export default function Produce({ back, go }) {
  const { lang } = useApp()
  const tx = makeTx(lang)
  const [tab, setTab] = useState('list')
  const { data, reload } = useFetch('/farmer/harvests', { interval: 15000 })
  return (
    <div className="pb-10">
      <ScreenHeader title={tx('My produce', 'मेरी उपज', 'Meri upaj')} onBack={back} />
      <Tabs value={tab} onChange={setTab} tabs={[['list', tx('My harvest', 'मेरी फसल', 'Meri fasal')], ['add', tx('+ Add harvest', '+ कटाई जोड़ें', '+ Harvest jodein')]]} />
      {tab === 'list' ? (
        <div className="grid gap-3 p-4">
          {data?.length === 0 && <Empty icon="🌾" />}
          {data?.map((h) => <HarvestCard key={h.id} h={h} onChange={reload} />)}
          <button onClick={() => go('submit')} className="mt-2 rounded-2xl p-3 text-center text-lg font-semibold text-leaf-700 underline">
            {tx('Already gave produce at the FPO centre? Record it here', 'FPO केंद्र पर उपज दे दी? यहां दर्ज करें', 'FPO centre par upaj de di? Yahan darj karein')}
          </button>
        </div>
      ) : (
        <AddHarvest onDone={() => { reload(); setTab('list') }} />
      )}
    </div>
  )
}

function HarvestCard({ h, onChange }) {
  const { lang, today } = useApp()
  const tx = makeTx(lang)
  const [asking, setAsking] = useState(false)
  const [day, setDay] = useState(1)
  const [error, setError] = useState(null)
  const [tone, en, hi, hg] = STATUS[h.status] || STATUS.available
  const act = async (path, body) => {
    setError(null)
    try { await api.post(path, body); setAsking(false); onChange() } catch (e) { setError(e.message) }
  }
  return (
    <Card className="grid gap-3">
      <div className="flex items-center gap-3">
        <span className="text-4xl" aria-hidden>{CROP_ICON[h.crop_code] || '🌾'}</span>
        <div className="min-w-0 flex-1">
          <p className="text-2xl font-extrabold">{kg(h.quantity_kg)} kg</p>
          <p className="text-soil-500">{cropLabel(h, lang)} · <span className="whitespace-nowrap">{h.code}</span> · {shortDate(h.harvest_date, lang)}</p>
        </div>
        <Pill tone={tone}>{tx(en, hi, hg)}</Pill>
      </div>
      {h.schedule && (
        <div className="rounded-2xl bg-leaf-50 p-3 text-lg">
          <p className="font-bold text-leaf-800">🚚 {shortDate(h.schedule.date, lang)} · {h.schedule.time_window}</p>
          <p className="text-soil-700">📍 {h.schedule.location}</p>
        </div>
      )}
      {h.status === 'collection_requested' && (
        <p className="rounded-2xl bg-sky-100 p-3 text-sky-700">{tx('Requested for', 'अनुरोध की तारीख', 'Request ki tareekh')} {shortDate(h.preferred_date, lang)}. {tx('The FPO will share the pickup time.', 'FPO समय बताएगा।', 'FPO samay batayega.')}</p>
      )}
      <ErrorNote error={error} />
      {h.status === 'available' && !asking && (
        <BigButton onClick={() => setAsking(true)}><Truck size={26} />{tx('Request pickup', 'उठाने का अनुरोध', 'Pickup request')}</BigButton>
      )}
      {asking && (
        <div className="grid gap-2 rounded-2xl bg-soil-50 p-3">
          <p className="font-semibold">{tx('When should the FPO collect?', 'FPO कब उठाए?', 'FPO kab uthaye?')}</p>
          <div className="grid grid-cols-3 gap-2">
            {[1, 2, 3].map((n) => (
              <button key={n} onClick={() => setDay(n)} className={`min-h-14 rounded-2xl font-bold ${day === n ? 'bg-leaf-700 text-white' : 'bg-white'}`}>
                {shortDate(addDays(today, n), lang)}
              </button>
            ))}
          </div>
          <BigButton onClick={() => act(`/farmer/harvests/${h.id}/request-collection`, { preferred_date: addDays(today, day), needs_transport: true })}>
            <CheckCircle2 size={26} />{tx('Send request', 'अनुरोध भेजें', 'Request bhejein')}
          </BigButton>
        </div>
      )}
      {['collection_requested', 'scheduled'].includes(h.status) && (
        <button onClick={() => act(`/farmer/harvests/${h.id}/cancel-request`)} className="min-h-12 font-semibold text-clay-600">{tx('Cancel pickup request', 'अनुरोध रद्द करें', 'Request cancel karein')}</button>
      )}
    </Card>
  )
}

function AddHarvest({ onDone }) {
  const { lang, me, today } = useApp()
  const tx = makeTx(lang)
  const [crops, setCrops] = useState([])
  const [cropId, setCropId] = useState(null)
  const [qty, setQty] = useState('')
  const [unit, setUnit] = useState('kg')
  const [daysAgo, setDaysAgo] = useState(0)
  const [pickup, setPickup] = useState(true)
  const [error, setError] = useState(null)
  const [saved, setSaved] = useState(null)
  useEffect(() => {
    api.get('/crops').then((all) => {
      const mine = new Set(me.farmer.primary_crops)
      setCrops([...all].sort((a, b) => mine.has(b.code) - mine.has(a.code)))
    })
  }, [me])
  const qtyKg = (parseFloat(qty) || 0) * (unit === 'quintal' ? 100 : 1)
  const save = async () => {
    setError(null)
    try {
      setSaved(await api.post('/farmer/harvests', { crop_id: cropId, quantity_kg: qtyKg, harvest_date: addDays(today, -daysAgo),
        request_pickup: pickup, preferred_date: addDays(today, 1) }))
    } catch (e) { setError(e.message) }
  }
  if (saved) {
    return (
      <div className="grid gap-4 p-4 text-center">
        <CheckCircle2 size={80} className="mx-auto text-leaf-700" />
        <p className="text-3xl font-extrabold">{tx('Saved!', 'सेव हो गया!', 'Save ho gaya!')} {saved.code}</p>
        <p className="text-xl">{kg(saved.quantity_kg)} kg {cropLabel(saved, lang)}</p>
        {saved.schedule && <p className="rounded-2xl bg-leaf-50 p-3 text-lg">🚚 {shortDate(saved.schedule.date, lang)} · {saved.schedule.time_window}<br />📍 {saved.schedule.location}</p>}
        {saved.status === 'collection_requested' && <p className="rounded-2xl bg-sky-100 p-3 text-lg text-sky-700">{tx('Pickup request sent to the FPO.', 'FPO को अनुरोध भेजा।', 'FPO ko request bheji.')}</p>}
        <BigButton onClick={onDone}>{tx('Done', 'ठीक है', 'Theek hai')}</BigButton>
      </div>
    )
  }
  return (
    <div className="grid gap-5 p-4">
      <section>
        <h2 className="mb-3 text-2xl font-bold">1. {tx('Which crop?', 'कौन सी फसल?', 'Kaunsi fasal?')}</h2>
        <div className="grid grid-cols-3 gap-3">
          {crops.map((c) => (
            <button key={c.id} onClick={() => setCropId(c.id)} aria-pressed={cropId === c.id}
              className={`flex min-h-24 flex-col items-center justify-center rounded-3xl p-2 ${cropId === c.id ? 'bg-leaf-700 text-white ring-4 ring-turmeric-400' : 'bg-white shadow-sm'}`}>
              <span className="text-3xl" aria-hidden>{CROP_ICON[c.code]}</span>
              <span className="text-base font-bold leading-tight">{cropLabel(c, lang)}</span>
            </button>
          ))}
        </div>
      </section>
      <section className="grid gap-3">
        <h2 className="text-2xl font-bold">2. {tx('How much harvested?', 'कितनी उपज?', 'Kitni upaj?')}</h2>
        <Stepper value={qty} onChange={setQty} step={unit === 'kg' ? 10 : 1} label="quantity" />
        <div className="grid grid-cols-2 gap-2">
          {['kg', 'quintal'].map((u) => <button key={u} onClick={() => setUnit(u)} className={`min-h-14 rounded-2xl text-xl font-bold ${unit === u ? 'bg-leaf-700 text-white' : 'bg-white'}`}>{u === 'kg' ? tx('kg', 'किलो', 'kg') : tx('quintal', 'क्विंटल', 'quintal')}</button>)}
        </div>
        {unit === 'quintal' && qtyKg > 0 && <p className="text-center text-soil-500">= {kg(qtyKg)} kg</p>}
      </section>
      <section className="grid gap-3">
        <h2 className="text-2xl font-bold">3. {tx('When?', 'कब?', 'Kab?')}</h2>
        <div className="grid grid-cols-3 gap-2">
          {[0, 1, 2].map((n) => <button key={n} onClick={() => setDaysAgo(n)} className={`min-h-14 rounded-2xl font-bold ${daysAgo === n ? 'bg-leaf-700 text-white' : 'bg-white'}`}>{[tx('Today', 'आज', 'Aaj'), tx('Yesterday', 'कल', 'Kal'), tx('2 days ago', 'परसों', 'Parso')][n]}</button>)}
        </div>
      </section>
      <label className="flex min-h-16 items-center gap-3 rounded-2xl bg-white p-4 text-lg font-semibold shadow-sm">
        <input type="checkbox" checked={pickup} onChange={(e) => setPickup(e.target.checked)} className="h-7 w-7 accent-leaf-700" />
        🚚 {tx('Ask the FPO to collect it (tomorrow or next village pickup)', 'FPO से उठवाएं (कल या गांव की अगली गाड़ी)', 'FPO se uthwayein (kal ya gaon ki agli gaadi)')}
      </label>
      <ErrorNote error={error} />
      <BigButton disabled={!cropId || qtyKg <= 0} onClick={save}><Plus size={26} />{tx('Save harvest', 'उपज सेव करें', 'Upaj save karein')}</BigButton>
    </div>
  )
}
