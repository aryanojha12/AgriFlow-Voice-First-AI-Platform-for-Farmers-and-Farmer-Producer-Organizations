import { useEffect, useState } from 'react'
import { CheckCircle2, Minus, Pencil, Plus } from 'lucide-react'
import { api, kg, shortDate, useApp } from '../lib/app.js'
import { CROP_ICON, cropLabel } from '../lib/i18n.js'
import { BigButton, Card, ScreenHeader } from '../components/ui.jsx'

const isoDaysAgo = (n, today) => {
  const d = new Date(today + 'T00:00:00')
  d.setDate(d.getDate() - n)
  return d.toLocaleDateString('en-CA')
}

export default function Submit({ back }) {
  const { t, lang, me, today } = useApp()
  const [crops, setCrops] = useState([])
  const [cropId, setCropId] = useState(null)
  const [qty, setQty] = useState('')
  const [unit, setUnit] = useState('kg')
  const [daysAgo, setDaysAgo] = useState(0)
  const [note, setNote] = useState('')
  const [step, setStep] = useState('form') // form | review | done
  const [saved, setSaved] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    api.get('/crops').then((all) => {
      const mine = new Set(me.farmer.primary_crops)
      setCrops([...all].sort((a, b) => mine.has(b.code) - mine.has(a.code)))
    })
  }, [me])

  const crop = crops.find((c) => c.id === cropId)
  const qtyKg = (parseFloat(qty) || 0) * (unit === 'quintal' ? 100 : 1)
  const date = isoDaysAgo(daysAgo, today)
  const valid = crop && qtyKg > 0 && qtyKg <= 50000

  const bump = (d) => setQty((q) => String(Math.max(0, (parseFloat(q) || 0) + d)))

  const save = async () => {
    setBusy(true)
    setError(null)
    try {
      setSaved(await api.post('/farmer/collections', { crop_id: cropId, quantity_kg: qtyKg, collection_date: date, notes: note }))
      setStep('done')
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  if (step === 'done' && saved) {
    return (
      <div className="grid min-h-full place-items-center bg-leaf-800 px-6 text-center text-white">
        <div>
          <CheckCircle2 size={96} className="mx-auto text-turmeric-400" />
          <h1 className="mt-4 text-4xl font-extrabold">{t('saved')}</h1>
          <p className="mt-2 text-xl text-white/80">{t('savedSub')}</p>
          <div className="mx-auto mt-6 rounded-3xl bg-white/10 p-5 ring-1 ring-white/20">
            <p className="text-white/70">{t('collectionNo')}</p>
            <p className="text-4xl font-extrabold tracking-wide">{saved.code}</p>
            <p className="mt-1 text-lg">{kg(saved.declared_qty_kg)} {t('kg')} {cropLabel(saved, lang)} · {shortDate(saved.collection_date, lang)}</p>
          </div>
          <BigButton variant="accent" className="mt-8" onClick={back}>{t('done')}</BigButton>
        </div>
      </div>
    )
  }

  return (
    <div className="pb-10">
      <ScreenHeader title={step === 'review' ? t('confirmTitle') : t('submit')} onBack={step === 'review' ? () => setStep('form') : back} />

      {step === 'form' && (
        <div className="grid gap-6 p-4">
          <section>
            <h2 className="mb-3 text-2xl font-bold">1. {t('whichCrop')}</h2>
            <div className="grid grid-cols-3 gap-3">
              {crops.map((c) => (
                <button key={c.id} onClick={() => setCropId(c.id)} aria-pressed={cropId === c.id}
                  className={`flex min-h-28 flex-col items-center justify-center gap-1 rounded-3xl p-2 text-center transition ${cropId === c.id
                    ? 'bg-leaf-700 text-white ring-4 ring-turmeric-400' : 'bg-white shadow-sm'}`}>
                  <span className="text-4xl" aria-hidden>{CROP_ICON[c.code] || '🌾'}</span>
                  <span className="text-lg font-bold leading-tight">{cropLabel(c, lang)}</span>
                </button>
              ))}
            </div>
          </section>

          <section>
            <h2 className="mb-3 text-2xl font-bold">2. {t('howMuch')}</h2>
            <Card className="grid gap-3">
              <div className="flex items-center gap-2">
                <button onClick={() => bump(unit === 'kg' ? -10 : -1)} aria-label="-" className="grid h-16 w-16 shrink-0 place-items-center rounded-2xl bg-soil-100 active:bg-soil-200"><Minus size={30} /></button>
                <input inputMode="decimal" value={qty} onChange={(e) => setQty(e.target.value.replace(/[^\d.]/g, ''))} placeholder="0"
                  aria-label={t('howMuch')} className="h-16 w-0 min-w-0 flex-1 rounded-2xl bg-soil-50 text-center text-4xl font-extrabold ring-2 ring-soil-200 focus:ring-leaf-600" />
                <button onClick={() => bump(unit === 'kg' ? 10 : 1)} aria-label="+" className="grid h-16 w-16 shrink-0 place-items-center rounded-2xl bg-soil-100 active:bg-soil-200"><Plus size={30} /></button>
              </div>
              <div className="grid grid-cols-2 gap-2">
                {['kg', 'quintal'].map((u) => (
                  <button key={u} onClick={() => setUnit(u)} aria-pressed={unit === u}
                    className={`min-h-14 rounded-2xl text-xl font-bold ${unit === u ? 'bg-leaf-700 text-white' : 'bg-soil-100 text-soil-700'}`}>{t(u)}</button>
                ))}
              </div>
              {unit === 'quintal' && qtyKg > 0 && <p className="text-center text-lg text-soil-500">= {kg(qtyKg)} {t('kg')}</p>}
            </Card>
          </section>

          <section>
            <h2 className="mb-3 text-2xl font-bold">3. {t('when')}</h2>
            <div className="grid grid-cols-3 gap-2">
              {[['today', 0], ['yesterday', 1], ['dayBefore', 2]].map(([k, n]) => (
                <button key={k} onClick={() => setDaysAgo(n)} aria-pressed={daysAgo === n}
                  className={`min-h-16 rounded-2xl text-lg font-bold ${daysAgo === n ? 'bg-leaf-700 text-white' : 'bg-white shadow-sm'}`}>
                  {t(k)}<span className="block text-sm font-normal opacity-80">{shortDate(isoDaysAgo(n, today), lang)}</span>
                </button>
              ))}
            </div>
          </section>

          <section>
            <label className="mb-2 block text-lg font-semibold text-soil-700" htmlFor="note">{t('note')}</label>
            <input id="note" value={note} onChange={(e) => setNote(e.target.value)} maxLength={200}
              className="h-14 w-full rounded-2xl bg-white px-4 text-lg ring-2 ring-soil-200 focus:ring-leaf-600" />
          </section>

          <BigButton disabled={!valid} onClick={() => setStep('review')}>{t('review')}</BigButton>
        </div>
      )}

      {step === 'review' && crop && (
        <div className="grid gap-4 p-4">
          <Card className="grid gap-4 text-center">
            <span className="text-6xl" aria-hidden>{CROP_ICON[crop.code] || '🌾'}</span>
            <p className="text-4xl font-extrabold">{kg(qtyKg)} {t('kg')}</p>
            <p className="text-2xl font-bold">{cropLabel(crop, lang)}</p>
            <p className="text-xl text-soil-500">{shortDate(date, lang)} · {lang === 'hi' ? me.farmer.name_hi : me.farmer.name}</p>
            {note && <p className="text-soil-500">“{note}”</p>}
          </Card>
          {error && <p className="rounded-2xl bg-clay-100 p-4 text-lg text-clay-600">{error}</p>}
          <BigButton onClick={save} disabled={busy}><CheckCircle2 size={28} />{t('confirmSave')}</BigButton>
          <BigButton variant="ghost" onClick={() => setStep('form')}><Pencil size={24} />{t('edit')}</BigButton>
        </div>
      )}
    </div>
  )
}
