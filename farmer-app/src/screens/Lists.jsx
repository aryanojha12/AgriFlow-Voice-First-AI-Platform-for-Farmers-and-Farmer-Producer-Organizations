import { useState } from 'react'
import { Check } from 'lucide-react'
import { kg, makeTx, rupees, shortDate, useApp, useFetch } from '../lib/app.js'
import { CROP_ICON, cropLabel } from '../lib/i18n.js'
import { Card, DemoBadge, Empty, GradeBadge, ScreenHeader, StatusPill, Tabs } from '../components/ui.jsx'

const STEPS = ['submitted', 'inspected', 'accepted']

function Tracker({ status }) {
  const { t } = useApp()
  if (status === 'rejected') return <StatusPill status="rejected" label={t('st_rejected')} />
  const idx = STEPS.indexOf(status)
  return (
    <ol className="flex items-center" aria-label={t('st_' + status)}>
      {STEPS.map((s, i) => (
        <li key={s} className="flex flex-1 items-center last:flex-none">
          <span className={`grid h-8 w-8 shrink-0 place-items-center rounded-full text-sm font-bold ${i <= idx ? 'bg-leaf-700 text-white' : 'bg-soil-200 text-soil-500'}`}>
            {i <= idx ? <Check size={18} strokeWidth={3} /> : i + 1}
          </span>
          <span className={`ml-1 text-sm font-semibold ${i <= idx ? 'text-leaf-800' : 'text-soil-500'}`}>{t('st_' + s)}</span>
          {i < STEPS.length - 1 && <span className={`mx-2 h-1 flex-1 rounded ${i < idx ? 'bg-leaf-700' : 'bg-soil-200'}`} />}
        </li>
      ))}
    </ol>
  )
}

export function Collections({ back, openReceipt }) {
  const { t, lang } = useApp()
  const tx = makeTx(lang)
  const { data } = useFetch('/farmer/collections', { interval: 10000 })
  const { data: schedules } = useFetch('/farmer/schedules', { interval: 30000 })
  return (
    <div className="pb-10">
      <ScreenHeader title={tx('Collection & weight', 'जमा और तौल', 'Jama aur taul')} onBack={back} />
      <div className="grid gap-3 p-4">
        <Card className="grid gap-2 bg-leaf-800 text-white">
          <p className="text-lg font-bold">🚚 {tx('FPO pickup schedule for your village', 'आपके गांव में FPO गाड़ी', 'Aapke gaon mein FPO gaadi')}</p>
          {schedules?.length === 0 && <p className="text-white/80">{tx('No pickup planned in the next 2 weeks.', 'अगले 2 हफ्ते कोई गाड़ी तय नहीं।', 'Agle 2 hafte koi gaadi tay nahi.')}</p>}
          {schedules?.map((s) => (
            <div key={s.id} className="rounded-2xl bg-white/10 p-3">
              <p className="text-xl font-extrabold">{shortDate(s.date, lang)} · {s.time_window}</p>
              <p className="text-white/85">📍 {s.location}</p>
              <p className="text-sm text-white/70">{s.crops.map((c) => CROP_ICON[c]).join(' ')} · {s.vehicle}</p>
            </div>
          ))}
        </Card>
        <h2 className="px-1 pt-2 text-xl font-bold">{t('collections')}</h2>
        {data?.length === 0 && <Empty icon="📦" />}
        {data?.map((c) => {
          const i = c.inspection
          return (
            <Card key={c.id} className="grid gap-3">
              <div className="flex items-center gap-3">
                <span className="text-4xl" aria-hidden>{CROP_ICON[c.crop_code] || '🌾'}</span>
                <div className="min-w-0 flex-1">
                  <p className="text-xl font-bold">{cropLabel(c, lang)}</p>
                  <p className="text-soil-500">{c.code} · {shortDate(c.collection_date, lang)}{c.source === 'voice' ? ' · 🎙️' : ''}</p>
                </div>
                {i && <GradeBadge grade={i.grade} />}
              </div>
              <Tracker status={c.status} />
              <div className="grid grid-cols-2 gap-2 rounded-2xl bg-soil-50 p-3 text-lg">
                <div><p className="text-sm text-soil-500">{t('declared')}</p><p className="font-bold">{kg(c.declared_qty_kg)} {t('kg')}</p></div>
                {i ? (
                  <>
                    <div><p className="text-sm text-soil-500">{t('weighed')}</p><p className="font-bold">{kg(i.weighed_qty_kg)} {t('kg')}</p></div>
                    <div><p className="text-sm text-soil-500">{t('moisture')} / {t('foreign')}</p><p className="font-bold">{i.moisture_pct}% / {i.foreign_matter_pct}%</p></div>
                    <div><p className="text-sm text-soil-500">{t('rate')} → {t('amount')}</p><p className="font-bold">₹{i.rate_per_kg}/kg → {rupees(i.amount)}</p></div>
                  </>
                ) : (
                  <p className="self-center text-base text-soil-700">⏳ {t('awaitingWeigh')}</p>
                )}
              </div>
              {c.status === 'rejected' && c.notes && <p className="text-clay-600">{c.notes}</p>}
              {i && (
                <button onClick={() => openReceipt(c.id)} className="flex min-h-12 items-center justify-center gap-2 rounded-2xl bg-soil-100 text-lg font-bold text-leaf-800">
                  🧾 {tx('View weighing receipt', 'तौल रसीद देखें', 'Taul receipt dekhein')}
                </button>
              )}
            </Card>
          )
        })}
      </div>
    </div>
  )
}

export function Payments({ back }) {
  const { t, lang } = useApp()
  const tx = makeTx(lang)
  const [tab, setTab] = useState('pay')
  const { data } = useFetch('/farmer/payments', { interval: 10000 })
  const { data: tx_ } = useFetch('/farmer/transactions', { interval: 30000 })
  const sum = (st) => (data || []).filter((p) => p.status === st).reduce((a, p) => a + p.amount, 0)
  return (
    <div className="pb-10">
      <ScreenHeader title={t('payments')} onBack={back} />
      <Tabs value={tab} onChange={setTab} tabs={[['pay', tx('Payments', 'भुगतान', 'Payment')], ['sales', tx('Sales history', 'बिक्री हिसाब', 'Bikri hisab')]]} />
      {tab === 'sales' ? (
        <div className="grid gap-3 p-4">
          <Card className="grid grid-cols-2 gap-2 bg-leaf-800 text-white">
            <div><p className="text-white/75">{tx('Total sold', 'कुल बेचा', 'Kul becha')}</p><p className="text-2xl font-extrabold">{kg(tx_?.total_kg)} kg</p></div>
            <div><p className="text-white/75">{tx('Total value', 'कुल रकम', 'Kul rakam')}</p><p className="text-2xl font-extrabold">{rupees(tx_?.total_amount)}</p></div>
          </Card>
          {tx_?.transactions.length === 0 && <Empty icon="📊" />}
          {tx_?.transactions.map((r) => (
            <Card key={r.collection_id} className="flex items-center gap-3 !py-3">
              <span className="text-3xl" aria-hidden>{CROP_ICON[r.crop_code]}</span>
              <div className="min-w-0 flex-1">
                <p className="text-lg font-bold">{kg(r.quantity_kg)} kg {cropLabel(r, lang)} · {tx('Grade', 'ग्रेड', 'Grade')} {r.grade}</p>
                <p className="text-sm text-soil-500">{shortDate(r.date, lang)} · ₹{r.rate_per_kg}/kg · <span className="whitespace-nowrap">{r.collection_code}</span></p>
              </div>
              <div className="text-right">
                <p className="text-lg font-extrabold">{rupees(r.amount)}</p>
                <StatusPill status={r.payment_status} label={t('pay_' + r.payment_status)} />
              </div>
            </Card>
          ))}
        </div>
      ) : (<>
      <div className="grid grid-cols-3 gap-2 p-4">
        {[['paid', 'bg-leaf-700 text-white'], ['approved', 'bg-sky-100 text-sky-700'], ['pending', 'bg-turmeric-100 text-soil-700']].map(([st, cls]) => (
          <div key={st} className={`rounded-3xl p-3 ${cls}`}>
            <p className="text-sm font-semibold opacity-90">{t('pay_' + st)}</p>
            <p className="text-xl font-extrabold">{rupees(sum(st))}</p>
          </div>
        ))}
      </div>
      <div className="grid gap-3 px-4">
        {data?.length === 0 && <Empty icon="💰" />}
        {data?.map((p) => (
          <Card key={p.id} className="flex items-center gap-3">
            <span className="text-3xl" aria-hidden>{CROP_ICON[p.crop_code] || '🌾'}</span>
            <div className="min-w-0 flex-1">
              <p className="text-2xl font-extrabold">{rupees(p.amount)}</p>
              <p className="text-soil-500">{kg(p.quantity_kg)} {t('kg')} {cropLabel(p, lang)} · <span className="whitespace-nowrap">{p.collection_code}</span></p>
              {p.reference && <p className="text-sm text-soil-500">{t('reference')}: {p.reference}</p>}
            </div>
            <StatusPill status={p.status} label={t('pay_' + p.status)} />
          </Card>
        ))}
      </div>
      </>)}
    </div>
  )
}

export function Receipt({ id, back }) {
  const { lang } = useApp()
  const tx = makeTx(lang)
  const { data: r, error } = useFetch(`/farmer/collections/${id}/receipt`)
  const row = (k, v) => (<div className="flex justify-between gap-4 border-b border-dashed border-soil-200 py-2 text-lg"><span className="text-soil-500">{k}</span><span className="text-right font-semibold">{v}</span></div>)
  return (
    <div className="pb-10">
      <ScreenHeader title={tx('Weighing receipt', 'तौल रसीद', 'Taul receipt')} onBack={back} />
      <div className="p-4">
        {error && <p className="rounded-2xl bg-clay-100 p-4 text-clay-600">{error}</p>}
        {r && (
          <Card className="grid gap-1 border-t-8 border-leaf-700">
            <p className="text-center text-xl font-extrabold">{r.fpo.name}</p>
            <p className="text-center text-soil-500">{r.fpo.district}, {r.fpo.state}</p>
            <p className="my-2 text-center text-lg font-bold tracking-wide">{r.receipt_no} {r.is_demo && <DemoBadge />}</p>
            {row(tx('Farmer', 'किसान', 'Kisan'), `${lang === 'hi' ? r.farmer.name_hi || r.farmer.name : r.farmer.name} (${r.farmer.code})`)}
            {row(tx('Village', 'गांव', 'Gaon'), r.farmer.village)}
            {row(tx('Date', 'तारीख', 'Tareekh'), shortDate(r.collection.date, lang))}
            {row(tx('Crop', 'फसल', 'Fasal'), `${CROP_ICON[r.collection.crop_code]} ${lang === 'hi' ? r.collection.crop_hi : r.collection.crop}`)}
            {row(tx('You declared', 'आपने बताया', 'Aapne bataya'), `${kg(r.collection.declared_kg)} kg`)}
            {row(tx('Weighed', 'तौल', 'Taul'), `${kg(r.weighment.weighed_kg)} kg`)}
            {row(tx('Moisture', 'नमी', 'Nami'), `${r.weighment.moisture_pct}%`)}
            {row(tx('Dirt / stones', 'कचरा', 'Kachra'), `${r.weighment.foreign_matter_pct}%`)}
            {row(tx('Grade', 'ग्रेड', 'Grade'), r.weighment.grade)}
            {row(tx('Rate', 'भाव', 'Bhav'), `₹${r.weighment.rate_per_kg}/kg`)}
            <div className="flex justify-between py-3 text-2xl font-extrabold"><span>{tx('Amount', 'रकम', 'Rakam')}</span><span>{rupees(r.weighment.gross_amount)}</span></div>
            {r.payment && row(tx('Payment', 'भुगतान', 'Payment'), `${r.payment.code} · ${r.payment.status}${r.payment.reference ? ' · ' + r.payment.reference : ''}`)}
            <p className="pt-2 text-center text-sm text-soil-500">{tx('Weighed by', 'तौलने वाले', 'Taulne wale')}: {r.weighment.inspected_by}</p>
          </Card>
        )}
      </div>
    </div>
  )
}

