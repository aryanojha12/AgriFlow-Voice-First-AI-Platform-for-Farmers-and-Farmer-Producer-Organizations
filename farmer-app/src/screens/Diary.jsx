import { useEffect, useState } from 'react'
import { Check, Plus } from 'lucide-react'
import { addDays, api, makeTx, shortDate, useApp, useFetch } from '../lib/app.js'
import { ACTIVITIES, CROP_ICON, cropLabel } from '../lib/i18n.js'
import { BigButton, Card, Chip, Empty, ErrorNote, ScreenHeader, Tabs } from '../components/ui.jsx'

const REMINDER_KINDS = { ...ACTIVITIES, meeting: { en: 'FPO meeting', hi: 'FPO बैठक', hinglish: 'FPO meeting', icon: '👥' }, collection: { en: 'Collection', hi: 'गाड़ी', hinglish: 'Collection', icon: '🚚' } }

export default function Diary({ back }) {
  const { lang } = useApp()
  const tx = makeTx(lang)
  const [tab, setTab] = useState('diary')
  return (
    <div className="pb-10">
      <ScreenHeader title={tx('Diary & reminders', 'डायरी और याद', 'Diary aur yaad')} onBack={back} />
      <Tabs value={tab} onChange={setTab} tabs={[['diary', '📒 ' + tx('Diary', 'डायरी', 'Diary')], ['rem', '⏰ ' + tx('Reminders', 'याद दिलाएं', 'Reminder')]]} />
      {tab === 'diary' ? <DiaryTab /> : <Reminders />}
    </div>
  )
}

function useCrops() {
  const [crops, setCrops] = useState([])
  useEffect(() => { api.get('/crops').then(setCrops) }, [])
  return crops
}

function DiaryTab() {
  const { lang } = useApp()
  const tx = makeTx(lang)
  const { data, reload } = useFetch('/farmer/diary')
  const crops = useCrops()
  const [adding, setAdding] = useState(false)
  const [activity, setActivity] = useState(null)
  const [cropId, setCropId] = useState(null)
  const [note, setNote] = useState('')
  const [error, setError] = useState(null)
  const save = async () => {
    try {
      await api.post('/farmer/diary', { activity, crop_id: cropId, note })
      setAdding(false); setActivity(null); setCropId(null); setNote(''); setError(null); reload()
    } catch (e) { setError(e.message) }
  }
  if (adding) {
    return (
      <div className="grid gap-5 p-4">
        <h2 className="text-2xl font-bold">{tx('What did you do?', 'क्या काम किया?', 'Kya kaam kiya?')}</h2>
        <div className="grid grid-cols-3 gap-2">
          {Object.entries(ACTIVITIES).map(([k, a]) => (
            <button key={k} onClick={() => setActivity(k)} aria-pressed={activity === k}
              className={`flex min-h-24 flex-col items-center justify-center rounded-3xl p-2 ${activity === k ? 'bg-leaf-700 text-white ring-4 ring-turmeric-400' : 'bg-white shadow-sm'}`}>
              <span className="text-3xl" aria-hidden>{a.icon}</span><span className="text-lg font-bold">{a[lang]}</span>
            </button>
          ))}
        </div>
        <div className="flex flex-wrap gap-2">
          <Chip active={cropId === null} onClick={() => setCropId(null)}>{tx('No crop', 'कोई फसल नहीं', 'Koi fasal nahi')}</Chip>
          {crops.map((c) => <Chip key={c.id} active={cropId === c.id} onClick={() => setCropId(c.id)}>{CROP_ICON[c.code]} {cropLabel(c, lang)}</Chip>)}
        </div>
        <textarea value={note} onChange={(e) => setNote(e.target.value)} rows={3} placeholder={tx('Note (optional)', 'नोट (ज़रूरी नहीं)', 'Note (zaruri nahi)')} maxLength={300}
          className="w-full rounded-2xl bg-white p-4 text-lg ring-2 ring-soil-200 focus:ring-leaf-600" />
        <ErrorNote error={error} />
        <BigButton disabled={!activity} onClick={save}>{tx('Save', 'सेव करें', 'Save karein')}</BigButton>
        <BigButton variant="ghost" onClick={() => setAdding(false)}>{tx('Cancel', 'रद्द करें', 'Cancel')}</BigButton>
      </div>
    )
  }
  return (
    <div className="grid gap-3 p-4">
      <BigButton variant="accent" onClick={() => setAdding(true)}><Plus size={28} />{tx('Add entry', 'जोड़ें', 'Jodein')}</BigButton>
      {data?.length === 0 && <Empty icon="📒" />}
      {data?.map((e) => (
        <Card key={e.id} className="flex items-start gap-3">
          <span className="grid h-14 w-14 shrink-0 place-items-center rounded-2xl bg-leaf-50 text-3xl" aria-hidden>{ACTIVITIES[e.activity]?.icon}</span>
          <div className="min-w-0 flex-1">
            <p className="text-xl font-bold">{ACTIVITIES[e.activity]?.[lang]}{e.crop ? ` · ${cropLabel(e, lang)}` : ''}</p>
            <p className="text-soil-500">{shortDate(e.entry_date, lang)}{e.source === 'voice' ? ' · 🎙️' : ''}</p>
            {e.note && <p className="mt-1 text-soil-700">{e.note}</p>}
          </div>
        </Card>
      ))}
    </div>
  )
}

function Reminders() {
  const { lang, today } = useApp()
  const tx = makeTx(lang)
  const { data, reload } = useFetch('/farmer/reminders')
  const crops = useCrops()
  const [adding, setAdding] = useState(false)
  const [kind, setKind] = useState('irrigation')
  const [cropId, setCropId] = useState(null)
  const [days, setDays] = useState(1)
  const [error, setError] = useState(null)
  const save = async () => {
    try {
      const c = crops.find((x) => x.id === cropId)
      await api.post('/farmer/reminders', { kind, crop_id: cropId, due_date: addDays(today, days), title: REMINDER_KINDS[kind].en + (c ? ` - ${c.name_en}` : '') })
      setAdding(false); setError(null); reload()
    } catch (e) { setError(e.message) }
  }
  const toggle = async (r) => { await api.post(`/farmer/reminders/${r.id}/done`, { done: !r.done }); reload() }
  return (
    <div className="grid gap-3 p-4">
      {!adding ? (
        <BigButton variant="accent" onClick={() => setAdding(true)}><Plus size={28} />{tx('New reminder', 'नया याद', 'Naya reminder')}</BigButton>
      ) : (
        <Card className="grid gap-3 ring-2 ring-turmeric-400">
          <div className="grid grid-cols-3 gap-2">
            {Object.entries(REMINDER_KINDS).map(([k, a]) => (
              <button key={k} onClick={() => setKind(k)} className={`flex min-h-20 flex-col items-center justify-center rounded-2xl ${kind === k ? 'bg-leaf-700 text-white' : 'bg-soil-50'}`}>
                <span className="text-2xl" aria-hidden>{a.icon}</span><span className="text-sm font-bold">{a[lang]}</span>
              </button>
            ))}
          </div>
          <div className="flex flex-wrap gap-2">{crops.map((c) => <Chip key={c.id} active={cropId === c.id} onClick={() => setCropId(cropId === c.id ? null : c.id)}>{CROP_ICON[c.code]} {cropLabel(c, lang)}</Chip>)}</div>
          <div className="grid grid-cols-4 gap-2">
            {[0, 1, 3, 7].map((n) => <button key={n} onClick={() => setDays(n)} className={`min-h-14 rounded-2xl text-base font-bold ${days === n ? 'bg-leaf-700 text-white' : 'bg-soil-50'}`}>{n === 0 ? tx('Today', 'आज', 'Aaj') : n === 1 ? tx('Tomorrow', 'कल', 'Kal') : `+${n} ${tx('days', 'दिन', 'din')}`}</button>)}
          </div>
          <ErrorNote error={error} />
          <BigButton onClick={save}>{tx('Save', 'सेव करें', 'Save karein')}</BigButton>
        </Card>
      )}
      {data?.length === 0 && <Empty icon="⏰" />}
      {data?.map((r) => (
        <Card key={r.id} className={`flex items-center gap-3 ${r.done ? 'opacity-60' : ''}`}>
          <span className="text-3xl" aria-hidden>{REMINDER_KINDS[r.kind]?.icon || '⏰'}</span>
          <div className="min-w-0 flex-1">
            <p className={`text-lg font-bold ${r.done ? 'line-through' : ''}`}>{REMINDER_KINDS[r.kind]?.[lang] || r.title}{r.crop ? ` · ${cropLabel(r, lang)}` : ''}</p>
            <p className="text-soil-500">{r.days_left === 0 ? tx('Today', 'आज', 'Aaj') : r.days_left === 1 ? tx('Tomorrow', 'कल', 'Kal') : shortDate(r.due_date, lang)}{r.source === 'voice' ? ' · 🎙️' : ''}</p>
          </div>
          <button onClick={() => toggle(r)} aria-label="done" className={`grid h-12 w-12 place-items-center rounded-full ${r.done ? 'bg-leaf-700 text-white' : 'bg-soil-100 text-soil-500'}`}><Check size={26} /></button>
        </Card>
      ))}
    </div>
  )
}
