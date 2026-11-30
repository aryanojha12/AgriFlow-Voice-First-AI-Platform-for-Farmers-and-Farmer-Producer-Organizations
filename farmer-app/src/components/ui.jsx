import { ArrowLeft, ChevronRight, Inbox } from 'lucide-react'
import { useApp } from '../lib/app.js'
import { STROKE } from './icons.jsx'

/** App bar: flat deep-green bar with back action and title. */
export function ScreenHeader({ title, sub, onBack, right }) {
  const { t } = useApp()
  return (
    <header className="sticky top-0 z-10 bg-leaf-800 text-white">
      <div className="flex min-h-16 items-center gap-1 px-2 pt-[env(safe-area-inset-top)]">
        {onBack && (
          <button onClick={onBack} aria-label={t('back')} className="grid h-12 w-12 place-items-center rounded-lg hover:bg-white/10 active:bg-white/15">
            <ArrowLeft size={24} strokeWidth={2} />
          </button>
        )}
        <div className={`min-w-0 flex-1 ${onBack ? '' : 'pl-3'}`}>
          <h1 className="truncate text-xl font-semibold leading-tight">{title}</h1>
          {sub && <p className="truncate text-sm text-white/70">{sub}</p>}
        </div>
        {right}
      </div>
    </header>
  )
}

export function Card({ className = '', children, ...p }) {
  return <div className={`rounded-xl border border-soil-200 bg-white p-4 ${className}`} {...p}>{children}</div>
}

/** Section heading inside a screen. */
export function SectionTitle({ children, action }) {
  return (
    <div className="flex items-center justify-between px-1 pb-2 pt-1">
      <h2 className="text-sm font-semibold uppercase tracking-wide text-soil-500">{children}</h2>
      {action}
    </div>
  )
}

const PILL = {
  submitted: 'warn', inspected: 'info', accepted: 'good', rejected: 'bad', pending: 'warn', approved: 'info', paid: 'good',
}
export function StatusPill({ status, label }) {
  return <Pill tone={PILL[status] || 'default'}>{label}</Pill>
}

export function GradeBadge({ grade }) {
  const c = { A: 'bg-leaf-800 text-white', B: 'bg-leaf-600 text-white', C: 'bg-leaf-200 text-leaf-900' }[grade]
  return <span className={`grid h-8 min-w-12 place-items-center rounded-md px-2 text-sm font-bold ${c}`} aria-label={`Grade ${grade}`}>{`Gr ${grade}`}</span>
}

export function Empty() {
  const { t } = useApp()
  return (
    <div className="grid place-items-center gap-2 rounded-xl border border-dashed border-soil-300 bg-white/60 py-12 text-soil-500">
      <Inbox size={28} strokeWidth={STROKE} aria-hidden />
      <p>{t('nothingYet')}</p>
    </div>
  )
}

export function LangSwitch({ dark = false }) {
  const { lang, setLang } = useApp()
  const opts = [['hi', 'हिंदी'], ['hinglish', 'Hinglish'], ['en', 'English']]
  return (
    <div role="radiogroup" aria-label="Language" className={`inline-flex rounded-lg p-0.5 ${dark ? 'bg-white/10 ring-1 ring-white/15' : 'bg-soil-100 ring-1 ring-soil-200'}`}>
      {opts.map(([k, label]) => (
        <button key={k} role="radio" aria-checked={lang === k} onClick={() => setLang(k)}
          className={`min-h-10 rounded-md px-3.5 text-[15px] font-medium transition ${lang === k
            ? (dark ? 'bg-white text-leaf-900' : 'bg-white text-leaf-900 shadow-sm') : dark ? 'text-white/85' : 'text-soil-700'}`}>
          {label}
        </button>
      ))}
    </div>
  )
}

export function BigButton({ children, variant = 'primary', className = '', ...p }) {
  const v = {
    primary: 'bg-leaf-800 text-white hover:bg-leaf-900 disabled:bg-soil-200 disabled:text-soil-500',
    accent: 'bg-turmeric-500 text-white hover:bg-turmeric-600 disabled:bg-soil-200 disabled:text-soil-500',
    ghost: 'bg-white text-leaf-800 border border-soil-300 hover:bg-soil-50',
    danger: 'bg-white text-clay-600 border border-clay-100 hover:bg-clay-100',
  }[variant]
  return (
    <button className={`flex min-h-14 w-full items-center justify-center gap-2.5 rounded-lg px-5 text-[17px] font-semibold transition ${v} ${className}`} {...p}>
      {children}
    </button>
  )
}

export function Tabs({ tabs, value, onChange }) {
  return (
    <div role="tablist" className="sticky top-16 z-[5] flex border-b border-soil-200 bg-white px-2">
      {tabs.map(([k, label]) => (
        <button key={k} role="tab" aria-selected={value === k} onClick={() => onChange(k)}
          className={`relative min-h-12 flex-1 px-2 text-[15px] font-semibold ${value === k ? 'text-leaf-800' : 'text-soil-500'}`}>
          {label}
          {value === k && <span className="absolute inset-x-3 bottom-0 h-[3px] rounded-t bg-leaf-800" />}
        </button>
      ))}
    </div>
  )
}

export function Section({ title, action, children }) {
  return (
    <section className="grid gap-2">
      <SectionTitle action={action}>{title}</SectionTitle>
      {children}
    </section>
  )
}

export function Chip({ active, children, className = '', ...p }) {
  return (
    <button aria-pressed={active} className={`inline-flex min-h-11 items-center gap-1.5 rounded-lg border px-3.5 text-[15px] font-medium transition ${active
      ? 'border-leaf-800 bg-leaf-800 text-white' : 'border-soil-300 bg-white text-leaf-950 hover:bg-soil-50'} ${className}`} {...p}>
      {children}
    </button>
  )
}

/** Large selectable option (crop, activity, day) with icon + label. */
export function OptionTile({ active, icon: Icon, label, sub, onClick }) {
  return (
    <button onClick={onClick} aria-pressed={active}
      className={`flex min-h-20 flex-col items-center justify-center gap-1 rounded-lg border p-2 text-center transition ${active
        ? 'border-leaf-800 bg-leaf-800 text-white' : 'border-soil-200 bg-white text-leaf-950 hover:border-leaf-200'}`}>
      {Icon && <Icon size={24} strokeWidth={STROKE} aria-hidden />}
      <span className="text-[15px] font-semibold leading-tight">{label}</span>
      {sub && <span className={`text-xs ${active ? 'text-white/75' : 'text-soil-500'}`}>{sub}</span>}
    </button>
  )
}

export function Field({ label, children }) {
  return (
    <label className="grid gap-1.5">
      <span className="px-0.5 text-[15px] font-medium text-soil-700">{label}</span>
      {children}
    </label>
  )
}

export const inputCls = 'h-13 min-h-12 w-full min-w-0 rounded-lg border border-soil-300 bg-white px-3.5 text-[17px] outline-none focus:border-leaf-700 focus:ring-2 focus:ring-leaf-100'

export function Stepper({ value, onChange, step = 1, min = 0, label }) {
  const btn = 'grid h-14 w-14 shrink-0 place-items-center rounded-lg border border-soil-300 bg-white text-2xl font-semibold text-leaf-800 hover:bg-soil-50'
  return (
    <div className="flex items-center gap-2">
      <button type="button" aria-label="-" onClick={() => onChange(Math.max(min, +(value || 0) - step))} className={btn}>−</button>
      <input inputMode="decimal" aria-label={label} value={value} onChange={(e) => onChange(e.target.value.replace(/[^\d.]/g, ''))}
        className="num h-14 w-0 min-w-0 flex-1 rounded-lg border border-soil-300 bg-white text-center text-3xl font-semibold outline-none focus:border-leaf-700 focus:ring-2 focus:ring-leaf-100" />
      <button type="button" aria-label="+" onClick={() => onChange(+(value || 0) + step)} className={btn}>+</button>
    </div>
  )
}

const TONE = {
  good: 'bg-leaf-50 text-leaf-700 ring-leaf-200', info: 'bg-sky-100 text-sky-700 ring-sky-100',
  warn: 'bg-turmeric-100 text-turmeric-600 ring-turmeric-100', bad: 'bg-clay-100 text-clay-600 ring-clay-100',
  default: 'bg-soil-100 text-soil-700 ring-soil-200',
}
/** Status indicator: dot + text, never colour alone. */
export function Pill({ tone = 'default', children }) {
  const dot = { good: 'bg-leaf-600', info: 'bg-sky-700', warn: 'bg-turmeric-500', bad: 'bg-clay-600', default: 'bg-soil-500' }[tone]
  return (
    <span className={`inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-md px-2 py-1 text-[13px] font-semibold ring-1 ring-inset ${TONE[tone]}`}>
      <span className={`h-1.5 w-1.5 rounded-full ${dot}`} aria-hidden />{children}
    </span>
  )
}

export function ErrorNote({ error }) {
  return error ? <p role="alert" className="rounded-lg border border-clay-100 bg-clay-100 p-3.5 text-clay-600">{error}</p> : null
}

/** Tappable list row: leading icon, title/sub, trailing value, chevron. */
export function ListRow({ lead, title, sub, trail, onClick, className = '' }) {
  const Tag = onClick ? 'button' : 'div'
  return (
    <Tag onClick={onClick} className={`flex w-full items-center gap-3 px-4 py-3.5 text-left ${onClick ? 'hover:bg-soil-50 active:bg-soil-100' : ''} ${className}`}>
      {lead}
      <div className="min-w-0 flex-1">
        <p className="truncate text-[16px] font-semibold leading-snug">{title}</p>
        {sub && <p className="truncate text-sm text-soil-500">{sub}</p>}
      </div>
      {trail}
      {onClick && <ChevronRight size={20} className="shrink-0 text-soil-300" aria-hidden />}
    </Tag>
  )
}

/** Key/value line used in receipts and details. */
export function KV({ k, v, strong }) {
  return (
    <div className="flex items-baseline justify-between gap-4 py-2.5">
      <span className="text-soil-500">{k}</span>
      <span className={`num text-right ${strong ? 'text-lg font-bold' : 'font-medium'}`}>{v}</span>
    </div>
  )
}

export function DemoBadge() {
  const { t } = useApp()
  return <span className="inline-flex items-center rounded border border-turmeric-400/60 bg-turmeric-100 px-1.5 py-px text-[11px] font-bold tracking-wider text-turmeric-600">{t('demo')}</span>
}
