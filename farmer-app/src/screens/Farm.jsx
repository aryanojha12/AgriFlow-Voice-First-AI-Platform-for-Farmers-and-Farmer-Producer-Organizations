import { useEffect, useState } from 'react'
import { LogOut, Pencil, Plus } from 'lucide-react'
import { api, kg, makeTx, rupees, shortDate, useApp, useFetch } from '../lib/app.js'
import { ACTIVITIES, CROP_ICON, cropLabel } from '../lib/i18n.js'
import { BigButton, Card, Chip, DemoBadge, Empty, ErrorNote, Field, LangSwitch, Pill, ScreenHeader, Tabs, inputCls } from '../components/ui.jsx'

const IRR = { rainfed: ['Rainfed', 'बारानी', 'Barani'], borewell: ['Borewell', 'बोरवेल', 'Borewell'], canal: ['Canal', 'नहर', 'Nahar'], well: ['Well', 'कुआं', 'Kuan'] }
const SEASON = { kharif: ['Kharif', 'खरीफ', 'Kharif'], rabi: ['Rabi', 'रबी', 'Rabi'], zaid: ['Zaid', 'जायद', 'Zaid'] }

export default function Farm({ back, onLogout, refreshMe }) {
  const { lang } = useApp()
  const tx = makeTx(lang)
  const [tab, setTab] = useState('farm')
  return (
    <div className="pb-28">
      <ScreenHeader title={tx('My farm', 'मेरा खेत', 'Mera khet')} onBack={back} />
      <Tabs value={tab} onChange={setTab} tabs={[['farm', tx('Land & crops', 'ज़मीन-फसल', 'Zameen-fasal')], ['history', tx('History', 'इतिहास', 'Itihaas')], ['profile', tx('Profile', 'प्रोफ़ाइल', 'Profile')]]} />
      {tab === 'farm' && <LandAndCrops />}
      {tab === 'history' && <History />}
      {tab === 'profile' && <Profile onLogout={onLogout} refreshMe={refreshMe} />}
    </div>
  )
}

function LandAndCrops() {
  const { lang, today } = useApp()
  const tx = makeTx(lang)
  const { data, reload } = useFetch('/farmer/farm')
  const [adding, setAdding] = useState(null) // plot | crop
  const L = (o) => tx(...o)
  return (
    <div className="grid gap-5 p-4">
      <section className="grid gap-3">
        <div className="flex items-center justify-between px-1">
          <h2 className="text-xl font-bold">🟫 {tx('My land', 'मेरी ज़मीन', 'Meri zameen')} · {data?.total_acres ?? '—'} {tx('acres', 'एकड़', 'acre')}</h2>
          <button onClick={() => setAdding(adding === 'plot' ? null : 'plot')} className="flex min-h-11 items-center gap-1 rounded-full bg-white px-3 font-bold text-leaf-700 shadow-sm"><Plus size={18} />{tx('Add', 'जोड़ें', 'Jodein')}</button>
        </div>
        {adding === 'plot' && <AddPlot onDone={() => { setAdding(null); reload() }} />}
        {data?.plots.map((p) => (
          <Card key={p.id} className="flex items-center gap-3 !py-3">
            <span className="text-3xl" aria-hidden>🟩</span>
            <div className="flex-1"><p className="text-lg font-bold">{p.name}</p><p className="text-soil-500">{p.area_acres} {tx('acres', 'एकड़', 'acre')} · {L(IRR[p.irrigation] || IRR.rainfed)}{p.soil_type ? ` · ${p.soil_type}` : ''}</p></div>
          </Card>
        ))}
      </section>
      <section className="grid gap-3">
        <div className="flex items-center justify-between px-1">
          <h2 className="text-xl font-bold">🌱 {tx('Crop records', 'फसल रिकॉर्ड', 'Fasal record')}</h2>
          <button onClick={() => setAdding(adding === 'crop' ? null : 'crop')} className="flex min-h-11 items-center gap-1 rounded-full bg-white px-3 font-bold text-leaf-700 shadow-sm"><Plus size={18} />{tx('Add', 'जोड़ें', 'Jodein')}</button>
        </div>
        {adding === 'crop' && <AddCrop plots={data?.plots || []} today={today} onDone={() => { setAdding(null); reload() }} />}
        {data?.crop_records.length === 0 && <Empty icon="🌱" />}
        {data?.crop_records.map((r) => (
          <Card key={r.id} className="grid gap-2">
            <div className="flex items-center gap-3">
              <span className="text-4xl" aria-hidden>{CROP_ICON[r.crop_code]}</span>
              <div className="min-w-0 flex-1">
                <p className="text-xl font-bold">{cropLabel(r, lang)} · {r.area_acres} {tx('acres', 'एकड़', 'acre')}</p>
                <p className="text-soil-500">{L(SEASON[r.season])} {r.year}{r.plot ? ` · ${r.plot}` : ''}</p>
              </div>
              <Pill tone={r.status === 'growing' ? 'good' : 'default'}>{r.status === 'growing' ? tx('Growing', 'खड़ी फसल', 'Khadi fasal') : tx('Harvested', 'कटाई हो गई', 'Harvest ho gaya')}</Pill>
            </div>
            {r.status === 'growing' && r.sowing_date && (
              <div className="grid grid-cols-2 gap-2 rounded-2xl bg-soil-50 p-3">
                <div><p className="text-sm text-soil-500">{tx('Sown', 'बुवाई', 'Buvai')}</p><p className="font-bold">{shortDate(r.sowing_date, lang)} · {r.days_since_sowing} {tx('days', 'दिन', 'din')}</p></div>
                {r.expected_harvest_date && <div><p className="text-sm text-soil-500">{tx('Harvest in', 'कटाई में', 'Katai mein')}</p><p className="font-bold">~{r.days_to_harvest} {tx('days', 'दिन', 'din')}</p></div>}
              </div>
            )}
          </Card>
        ))}
      </section>
    </div>
  )
}

function AddPlot({ onDone }) {
  const { lang } = useApp()
  const tx = makeTx(lang)
  const [f, setF] = useState({ name: '', area_acres: '', irrigation: 'borewell', soil_type: '' })
  const [error, setError] = useState(null)
  const save = async () => {
    try { await api.post('/farmer/plots', { ...f, area_acres: parseFloat(f.area_acres) }); onDone() } catch (e) { setError(e.message) }
  }
  return (
    <Card className="grid gap-3 ring-2 ring-turmeric-400">
      <Field label={tx('Name (e.g. near river)', 'नाम (जैसे नदी वाला खेत)', 'Naam (jaise nadi wala khet)')}><input className={inputCls} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
      <Field label={tx('Area (acres)', 'रकबा (एकड़)', 'Rakba (acre)')}><input className={inputCls} inputMode="decimal" value={f.area_acres} onChange={(e) => setF({ ...f, area_acres: e.target.value.replace(/[^\d.]/g, '') })} /></Field>
      <div className="flex flex-wrap gap-2">{Object.entries(IRR).map(([k, v]) => <Chip key={k} active={f.irrigation === k} onClick={() => setF({ ...f, irrigation: k })}>{tx(...v)}</Chip>)}</div>
      <ErrorNote error={error} />
      <BigButton disabled={!f.name || !(parseFloat(f.area_acres) > 0)} onClick={save}>{tx('Save', 'सेव करें', 'Save karein')}</BigButton>
    </Card>
  )
}

function AddCrop({ plots, today, onDone }) {
  const { lang } = useApp()
  const tx = makeTx(lang)
  const [crops, setCrops] = useState([])
  const [f, setF] = useState({ crop_id: null, season: 'rabi', area_acres: '', plot_id: plots[0]?.id ?? null, sowing_date: today, expected_harvest_date: '' })
  const [error, setError] = useState(null)
  useEffect(() => { api.get('/crops').then(setCrops) }, [])
  const save = async () => {
    try {
      await api.post('/farmer/crop-records', { ...f, area_acres: parseFloat(f.area_acres), expected_harvest_date: f.expected_harvest_date || null })
      onDone()
    } catch (e) { setError(e.message) }
  }
  return (
    <Card className="grid gap-3 ring-2 ring-turmeric-400">
      <div className="flex flex-wrap gap-2">{crops.map((c) => <Chip key={c.id} active={f.crop_id === c.id} onClick={() => setF({ ...f, crop_id: c.id })}>{CROP_ICON[c.code]} {cropLabel(c, lang)}</Chip>)}</div>
      <div className="flex flex-wrap gap-2">{Object.entries(SEASON).map(([k, v]) => <Chip key={k} active={f.season === k} onClick={() => setF({ ...f, season: k })}>{tx(...v)}</Chip>)}</div>
      {plots.length > 0 && <div className="flex flex-wrap gap-2">{plots.map((p) => <Chip key={p.id} active={f.plot_id === p.id} onClick={() => setF({ ...f, plot_id: p.id })}>🟩 {p.name}</Chip>)}</div>}
      <Field label={tx('Area (acres)', 'रकबा (एकड़)', 'Rakba (acre)')}><input className={inputCls} inputMode="decimal" value={f.area_acres} onChange={(e) => setF({ ...f, area_acres: e.target.value.replace(/[^\d.]/g, '') })} /></Field>
      <Field label={tx('Sowing date', 'बुवाई की तारीख', 'Buvai ki tareekh')}><input type="date" className={inputCls} max={today} value={f.sowing_date} onChange={(e) => setF({ ...f, sowing_date: e.target.value })} /></Field>
      <Field label={tx('Expected harvest', 'अनुमानित कटाई', 'Anumanit katai')}><input type="date" className={inputCls} value={f.expected_harvest_date} onChange={(e) => setF({ ...f, expected_harvest_date: e.target.value })} /></Field>
      <ErrorNote error={error} />
      <BigButton disabled={!f.crop_id || !(parseFloat(f.area_acres) > 0)} onClick={save}>{tx('Save', 'सेव करें', 'Save karein')}</BigButton>
    </Card>
  )
}

const EVENT = {
  diary: '📒', harvest: '🌾', collection: '⚖️', payment: '💰', input: '🛒', machinery: '🚜', issue: '🩺',
}
function History() {
  const { lang } = useApp()
  const tx = makeTx(lang)
  const { data } = useFetch('/farmer/history')
  const label = (e) => {
    if (e.type === 'diary') return ACTIVITIES[e.key]?.[lang] || e.key
    if (e.type === 'harvest') return tx('Harvest', 'कटाई', 'Harvest') + ` ${kg(e.qty)} kg`
    if (e.type === 'collection') return tx('Given to FPO', 'FPO को दिया', 'FPO ko diya') + ` ${kg(e.qty)} kg`
    if (e.type === 'payment') return tx('Payment received', 'भुगतान मिला', 'Payment mila') + ` ${rupees(e.amount)}`
    if (e.type === 'input') return tx('Input order', 'खाद-बीज ऑर्डर', 'Khad-beej order') + `: ${e.text}`
    if (e.type === 'machinery') return tx('Machinery', 'मशीन', 'Machine') + `: ${e.text}`
    return tx('Crop problem', 'फसल समस्या', 'Fasal samasya')
  }
  return (
    <ol className="relative mx-4 mt-4 grid gap-3 border-l-4 border-soil-200 pl-5">
      {data?.length === 0 && <Empty icon="📜" />}
      {data?.map((e, i) => (
        <li key={i} className="relative">
          <span className="absolute -left-[38px] grid h-9 w-9 place-items-center rounded-full bg-white text-lg shadow" aria-hidden>{EVENT[e.type]}</span>
          <Card className="!py-3">
            <p className="text-lg font-bold">{e.crop_code ? CROP_ICON[e.crop_code] + ' ' : ''}{label(e)}</p>
            <p className="text-sm text-soil-500">{shortDate(e.date, lang)}{e.ref ? ` · ${e.ref}` : ''}{e.type === 'diary' && e.text ? ` · ${e.text}` : ''}</p>
          </Card>
        </li>
      ))}
    </ol>
  )
}

function Profile({ onLogout, refreshMe }) {
  const { lang, me } = useApp()
  const tx = makeTx(lang)
  const f = me.farmer
  const [editing, setEditing] = useState(false)
  const [form, setForm] = useState({ name: f.name, village: f.village, land_acres: f.land_acres })
  const [error, setError] = useState(null)
  const save = async () => {
    try { await api.post('/farmer/profile', { ...form, land_acres: parseFloat(form.land_acres) || 0 }); await refreshMe(); setEditing(false) } catch (e) { setError(e.message) }
  }
  const rows = [[tx('Member ID', 'सदस्य ID', 'Member ID'), f.code], [tx('Village', 'गांव', 'Gaon'), f.village], [tx('Phone', 'फ़ोन', 'Phone'), f.phone],
    [tx('Land', 'ज़मीन', 'Zameen'), `${f.land_acres} ${tx('acres', 'एकड़', 'acre')}`], [tx('Bank account', 'बैंक खाता', 'Bank khata'), f.bank_account_masked || '—'],
    [tx('Member since', 'सदस्य कब से', 'Member kab se'), shortDate(f.joined_on, lang)]]
  return (
    <div className="grid gap-4 p-4">
      <Card className="flex items-center gap-4">
        <span className="grid h-20 w-20 place-items-center rounded-3xl bg-leaf-100 text-4xl font-extrabold text-leaf-800">{(lang === 'hi' ? f.name_hi || f.name : f.name)[0]}</span>
        <div className="min-w-0 flex-1">
          <p className="truncate text-2xl font-extrabold">{lang === 'hi' ? f.name_hi || f.name : f.name}</p>
          <p className="text-2xl">{f.primary_crops.map((c) => CROP_ICON[c]).join(' ')}</p>
          {f.is_demo && <DemoBadge />}
        </div>
        <button onClick={() => setEditing(!editing)} aria-label="edit" className="grid h-12 w-12 place-items-center rounded-full bg-soil-100"><Pencil /></button>
      </Card>
      {editing ? (
        <Card className="grid gap-3">
          <Field label={tx('Name', 'नाम', 'Naam')}><input className={inputCls} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field>
          <Field label={tx('Village', 'गांव', 'Gaon')}><input className={inputCls} value={form.village} onChange={(e) => setForm({ ...form, village: e.target.value })} /></Field>
          <Field label={tx('Land (acres)', 'ज़मीन (एकड़)', 'Zameen (acre)')}><input className={inputCls} inputMode="decimal" value={form.land_acres} onChange={(e) => setForm({ ...form, land_acres: e.target.value })} /></Field>
          <ErrorNote error={error} />
          <BigButton onClick={save}>{tx('Save', 'सेव करें', 'Save karein')}</BigButton>
        </Card>
      ) : (
        <Card className="divide-y divide-soil-200 !py-1">
          {rows.map(([k, v]) => <div key={k} className="flex justify-between gap-4 py-3 text-lg"><span className="text-soil-500">{k}</span><span className="text-right font-semibold">{v}</span></div>)}
        </Card>
      )}
      <Card><p className="mb-2 font-semibold text-soil-500">{tx('Language', 'भाषा', 'Bhasha')}</p><LangSwitch /></Card>
      <BigButton variant="danger" onClick={onLogout}><LogOut size={24} />{tx('Log out', 'लॉग आउट', 'Log out')}</BigButton>
    </div>
  )
}
