import { AlarmClock, Bell, ChartLine, ChevronRight, ClipboardList, Megaphone, Mic, NotebookPen, Scale, ShoppingCart, Stethoscope, Tractor, Truck, Wallet, Wheat } from 'lucide-react'
import { makeTx, rupees, shortDate, useApp, useFetch } from '../lib/app.js'
import { Card, DemoBadge, LangSwitch, SectionTitle } from '../components/ui.jsx'
import { IconTile, STROKE } from '../components/icons.jsx'

export const TILES = [
  { key: 'produce', icon: Wheat, en: 'My produce', hi: 'मेरी उपज', hg: 'Meri upaj', sub: ['Harvest & pickup', 'कटाई और उठाना', 'Harvest aur pickup'] },
  { key: 'collections', icon: Scale, en: 'Collection & weight', hi: 'जमा और तौल', hg: 'Jama aur taul', sub: ['Weight, grade, receipt', 'तौल, ग्रेड, रसीद', 'Taul, grade, receipt'] },
  { key: 'payments', icon: Wallet, en: 'Payments', hi: 'भुगतान', hg: 'Payment', sub: ['Status & history', 'स्थिति और हिसाब', 'Status aur hisab'] },
  { key: 'market', icon: ChartLine, en: 'Mandi prices', hi: 'मंडी भाव', hg: 'Mandi bhav', sub: ['Rates & trends', 'भाव और रुझान', 'Bhav aur trend'] },
  { key: 'diary', icon: NotebookPen, en: 'Diary & reminders', hi: 'डायरी और याद', hg: 'Diary aur yaad', sub: ['Farm activities', 'खेती के काम', 'Kheti ke kaam'] },
  { key: 'help', icon: Stethoscope, en: 'Crop help', hi: 'फसल सहायता', hg: 'Fasal sahayata', sub: ['Advice & problems', 'सलाह और समस्या', 'Salah aur samasya'] },
  { key: 'inputs', icon: ShoppingCart, en: 'Seeds & fertilizer', hi: 'खाद-बीज', hg: 'Khad-beej', sub: ['Order from FPO', 'FPO से मंगाएं', 'FPO se mangayein'] },
  { key: 'machinery', icon: Tractor, en: 'Book machinery', hi: 'मशीन बुकिंग', hg: 'Machine booking', sub: ['Check availability', 'उपलब्धता देखें', 'Uplabdhta dekhein'] },
]

export default function Home({ go }) {
  const { lang, me } = useApp()
  const tx = makeTx(lang)
  const { data } = useFetch('/farmer/me', { interval: 10000 })
  const { data: reminders } = useFetch('/farmer/reminders', { interval: 30000 })
  const { data: schedules } = useFetch('/farmer/schedules', { interval: 30000 })
  const { data: news } = useFetch('/farmer/announcements', { interval: 30000 })
  const f = me.farmer
  const s = data?.stats
  const nextRem = reminders?.find((r) => !r.done)
  const nextPickup = schedules?.[0]
  const when = (d) => (d === 0 ? tx('Today', 'आज', 'Aaj') : d === 1 ? tx('Tomorrow', 'कल', 'Kal') : null)

  return (
    <div className="pb-28">
      {/* identity bar */}
      <section className="bg-leaf-800 px-4 pb-16 pt-[max(env(safe-area-inset-top),1rem)] text-white">
        <div className="flex items-center gap-3">
          <img src="/icon.svg" alt="" className="h-10 w-10 rounded-lg" />
          <div className="min-w-0 flex-1">
            <p className="text-[13px] text-white/70">{tx('AgriFlow Kisan', 'एग्रीफ्लो किसान', 'AgriFlow Kisan')} · Sehore Kisan Producer Co.</p>
            <p className="truncate text-xl font-semibold">{lang === 'hi' ? f.name_hi || f.name : f.name}</p>
          </div>
          <button onClick={() => go('fpo')} aria-label={tx('Notifications', 'सूचनाएं', 'Suchna')} className="relative grid h-11 w-11 place-items-center rounded-lg bg-white/10 ring-1 ring-white/15">
            <Bell size={20} strokeWidth={STROKE} />
            {!!s?.unread_notifications && <span className="num absolute -right-1 -top-1 grid h-5 min-w-5 place-items-center rounded-full bg-turmeric-500 px-1 text-[11px] font-bold text-white">{s.unread_notifications}</span>}
          </button>
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-2 text-[13px] text-white/75">
          <span>{tx('Member', 'सदस्य', 'Member')} {f.code}</span><span aria-hidden>·</span><span>{f.village}</span>
          {f.is_demo && <DemoBadge />}
          <span className="ml-auto"><LangSwitch dark /></span>
        </div>
      </section>

      <div className="-mt-12 grid gap-4 px-4">
        {/* voice control */}
        <button onClick={() => go('assistant')} className="flex items-center gap-4 rounded-xl border border-soil-200 bg-white p-4 text-left shadow-[0_6px_24px_-12px_rgba(14,35,24,.35)]">
          <span className="grid h-16 w-16 shrink-0 place-items-center rounded-full bg-turmeric-500 text-white shadow-md">
            <Mic size={30} strokeWidth={2} />
          </span>
          <span className="min-w-0">
            <span className="block text-lg font-semibold text-leaf-900">{tx('Speak to AgriFlow', 'बोलकर बताएं', 'Bolkar batayein')}</span>
            <span className="block text-[15px] leading-snug text-soil-500">{tx('“I harvested 120 kg soybean today”', '“आज 120 किलो सोयाबीन की कटाई हुई”', '“Maine aaj 120 kg soybean harvest kiya”')}</span>
          </span>
        </button>

        {/* today summary */}
        <section>
          <SectionTitle>{tx('Today', 'आज की जानकारी', 'Aaj ki jaankari')}</SectionTitle>
          <Card className="grid grid-cols-2 divide-x divide-soil-200 !p-0">
            <button onClick={() => go('payments')} className="p-4 text-left hover:bg-soil-50">
              <p className="flex items-center gap-1.5 text-sm text-soil-500"><Wallet size={16} strokeWidth={STROKE} />{tx('Payment due', 'बाकी भुगतान', 'Baaki payment')}</p>
              <p className="num mt-1 text-2xl font-bold text-leaf-900">{s ? rupees(s.pending_amount) : '—'}</p>
              <p className="num text-[13px] text-soil-500">{tx('Received', 'मिल चुका', 'Mil chuka')} {s ? rupees(s.paid_amount) : ''}</p>
            </button>
            <button onClick={() => go('collections')} className="p-4 text-left hover:bg-soil-50">
              <p className="flex items-center gap-1.5 text-sm text-soil-500"><Truck size={16} strokeWidth={STROKE} />{tx('Next pickup', 'अगली गाड़ी', 'Agli gaadi')}</p>
              {nextPickup ? (
                <>
                  <p className="mt-1 text-2xl font-bold text-leaf-900">{when(nextPickup.days_left) || shortDate(nextPickup.date, lang)}</p>
                  <p className="truncate text-[13px] text-soil-500">{shortDate(nextPickup.date, lang)} · {nextPickup.time_window}</p>
                </>
              ) : <p className="mt-1 text-soil-500">{tx('Not scheduled', 'तय नहीं', 'Tay nahi')}</p>}
            </button>
          </Card>
          {nextRem && (
            <button onClick={() => go('diary')} className="mt-2 flex w-full items-center gap-3 rounded-xl border border-turmeric-400/50 bg-turmeric-100/60 px-4 py-3 text-left">
              <AlarmClock size={22} strokeWidth={STROKE} className="shrink-0 text-turmeric-600" aria-hidden />
              <div className="min-w-0 flex-1">
                <p className="truncate font-semibold text-leaf-950">{nextRem.title}</p>
                <p className="text-sm text-soil-700">{tx('Reminder', 'याद', 'Reminder')} · {when(nextRem.days_left) || shortDate(nextRem.due_date, lang)}</p>
              </div>
              <ChevronRight size={20} className="text-soil-500" aria-hidden />
            </button>
          )}
        </section>

        {/* services */}
        <section>
          <SectionTitle>{tx('Services', 'सेवाएं', 'Sevayein')}</SectionTitle>
          <div className="grid grid-cols-2 gap-2.5">
            {TILES.map((tl, i) => (
              <button key={tl.key} onClick={() => go(tl.key)}
                className={`flex min-h-[104px] flex-col justify-between gap-3 rounded-xl border p-3.5 text-left transition hover:border-leaf-200 ${i === 0 ? 'border-leaf-800 bg-leaf-800 text-white' : 'border-soil-200 bg-white'}`}>
                <IconTile icon={tl.icon} size="sm" tone={i === 0 ? 'solid' : 'green'} className={i === 0 ? '!bg-white/15 !ring-white/20' : ''} />
                <span>
                  <span className="block text-[16px] font-semibold leading-tight">{tx(tl.en, tl.hi, tl.hg)}</span>
                  <span className={`block text-[13px] leading-snug ${i === 0 ? 'text-white/75' : 'text-soil-500'}`}>{tx(...tl.sub)}</span>
                </span>
              </button>
            ))}
          </div>
        </section>

        {/* FPO notices */}
        {!!news?.length && (
          <section>
            <SectionTitle action={<button onClick={() => go('fpo')} className="min-h-9 px-1 text-sm font-semibold text-leaf-700">{tx('View all', 'सभी देखें', 'Sab dekhein')}</button>}>
              {tx('FPO notices', 'FPO सूचनाएं', 'FPO suchna')}
            </SectionTitle>
            <Card className="divide-y divide-soil-200 !p-0">
              {news.slice(0, 3).map((a) => (
                <button key={a.id} onClick={() => go('fpo')} className="flex w-full items-start gap-3 px-4 py-3 text-left hover:bg-soil-50">
                  <IconTile icon={a.kind === 'meeting' ? ClipboardList : Megaphone} size="sm" tone={a.kind === 'advisory' ? 'saffron' : 'green'} />
                  <div className="min-w-0 flex-1">
                    <p className="font-medium leading-snug">{lang === 'hi' ? a.title_hi || a.title : a.title}</p>
                    <p className="text-[13px] text-soil-500">{a.event_date ? `${shortDate(a.event_date, lang)}${a.location ? ` · ${a.location}` : ''}` : shortDate(a.created_at.slice(0, 10), lang)}</p>
                  </div>
                </button>
              ))}
            </Card>
          </section>
        )}
      </div>
    </div>
  )
}
