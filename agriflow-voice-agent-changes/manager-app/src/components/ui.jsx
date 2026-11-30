import { X } from 'lucide-react'

export function PageHeader({ title, sub, children }) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-forest-950">{title}</h1>
        {sub && <p className="mt-0.5 text-ink-2">{sub}</p>}
      </div>
      <div className="flex flex-wrap items-center gap-2">{children}</div>
    </div>
  )
}

export function Card({ className = '', children, title, action, pad = true }) {
  return (
    <section className={`min-w-0 rounded-2xl border border-line bg-card shadow-[0_1px_0_rgba(19,38,27,.04)] ${pad ? 'p-5' : ''} ${className}`}>
      {(title || action) && (
        <div className={`flex items-center justify-between gap-2 ${pad ? 'mb-3' : 'px-5 pb-3 pt-4'}`}>
          {title && <h2 className="min-w-0 text-[15px] font-bold text-forest-950">{title}</h2>}
          {action}
        </div>
      )}
      {children}
    </section>
  )
}

const TONES = {
  good: 'bg-forest-100 text-forest-800', info: 'bg-river-100 text-river-700', warn: 'bg-wheat-100 text-[#7a5300]',
  bad: 'bg-clay-100 text-clay-600', muted: 'bg-[#e9ece7] text-ink-2', dark: 'bg-forest-900 text-white',
}
export function Badge({ tone = 'muted', children, className = '' }) {
  return <span className={`inline-flex items-center gap-1 whitespace-nowrap rounded-md px-2 py-0.5 text-xs font-semibold ${TONES[tone]} ${className}`}>{children}</span>
}

export const STATUS_TONE = {
  submitted: 'warn', inspected: 'info', accepted: 'good', rejected: 'bad', pending: 'warn', approved: 'info', paid: 'good',
  proposed: 'warn', in_transit: 'info', delivered: 'good', partially_allocated: 'info', allocated: 'good', dispatched: 'info',
  cancelled: 'bad', available: 'good', assigned: 'info', on_trip: 'info', maintenance: 'bad', collection_requested: 'warn',
  scheduled: 'info', collected: 'good', requested: 'warn', ready: 'good', confirmed: 'good', completed: 'muted', open: 'warn',
  answered: 'good', replied: 'good',
}
export const Status = ({ s }) => <Badge tone={STATUS_TONE[s] || 'muted'}>{String(s).replaceAll('_', ' ')}</Badge>

export function Button({ variant = 'primary', size = 'md', className = '', children, ...p }) {
  const v = {
    primary: 'bg-forest-800 text-white hover:bg-forest-900 disabled:bg-[#c8d0ca]',
    accent: 'bg-wheat-500 text-forest-950 hover:bg-wheat-400',
    ghost: 'bg-transparent text-forest-800 hover:bg-forest-50 ring-1 ring-line',
    danger: 'bg-transparent text-clay-600 hover:bg-clay-100 ring-1 ring-clay-100',
    subtle: 'bg-forest-50 text-forest-800 hover:bg-forest-100',
  }[variant]
  const s = { sm: 'h-8 px-3 text-[13px]', md: 'h-10 px-4', lg: 'h-12 px-5 text-base' }[size]
  return <button className={`inline-flex items-center justify-center gap-1.5 rounded-xl font-semibold transition disabled:opacity-60 ${v} ${s} ${className}`} {...p}>{children}</button>
}

export function Stat({ label, value, sub, tone = 'default', icon: Icon, onClick }) {
  const ring = { default: '', warn: 'ring-2 ring-wheat-400/60', bad: 'ring-2 ring-clay-100' }[tone]
  const Tag = onClick ? 'button' : 'div'
  return (
    <Tag onClick={onClick} className={`rounded-2xl border border-line bg-card p-4 text-left ${ring} ${onClick ? 'hover:border-forest-300' : ''}`}>
      <div className="flex items-center justify-between text-ink-2">
        <span className="text-[13px] font-semibold">{label}</span>
        {Icon && <Icon size={18} className="text-ink-3" />}
      </div>
      <p className="num mt-1 text-[24px] font-bold leading-tight text-forest-950">{value}</p>
      {sub && <p className="mt-0.5 text-[12.5px] text-ink-3">{sub}</p>}
    </Tag>
  )
}

export function Table({ cols, rows, empty = 'Nothing here yet', rowKey = (r) => r.id, onRow, rowClass }) {
  return (
    <div className="scroll-x">
      <table className="w-full border-collapse text-left">
        <thead>
          <tr className="border-b border-line text-[12px] uppercase tracking-wide text-ink-3">
            {cols.map((c) => <th key={c.key} className={`px-3 py-2.5 font-bold ${c.right ? 'text-right' : ''}`}>{c.label}</th>)}
          </tr>
        </thead>
        <tbody>
          {rows?.length === 0 && <tr><td colSpan={cols.length} className="px-3 py-10 text-center text-ink-3">{empty}</td></tr>}
          {rows?.map((r) => (
            <tr key={rowKey(r)} onClick={onRow ? () => onRow(r) : undefined}
              className={`border-b border-line/70 last:border-0 ${onRow ? 'cursor-pointer hover:bg-forest-50/60' : ''} ${rowClass?.(r) || ''}`}>
              {cols.map((c) => <td key={c.key} className={`px-3 py-2.5 align-middle ${c.right ? 'num text-right' : ''} ${c.wrap ? 'min-w-40' : 'whitespace-nowrap'}`}>{c.render ? c.render(r) : r[c.key]}</td>)}
            </tr>
          ))}
          {!rows && <tr><td colSpan={cols.length} className="px-3 py-10 text-center text-ink-3">Loading…</td></tr>}
        </tbody>
      </table>
    </div>
  )
}

export function Tabs({ tabs, value, onChange }) {
  return (
    <div role="tablist" className="mb-4 inline-flex flex-wrap gap-1 rounded-xl bg-[#e6e9e4] p-1">
      {tabs.map(([k, label, count]) => (
        <button key={k} role="tab" aria-selected={value === k} onClick={() => onChange(k)}
          className={`flex h-9 items-center gap-1.5 rounded-lg px-3.5 text-[13.5px] font-bold ${value === k ? 'bg-card text-forest-950 shadow-sm' : 'text-ink-2 hover:text-ink'}`}>
          {label}{count ? <span className="grid h-5 min-w-5 place-items-center rounded-md bg-wheat-100 px-1 text-[11px] text-[#7a5300]">{count}</span> : null}
        </button>
      ))}
    </div>
  )
}

export function Drawer({ open, onClose, title, children, width = 'max-w-lg' }) {
  if (!open) return null
  return (
    <div className="fixed inset-0 z-40 flex justify-end" role="dialog" aria-modal="true" aria-label={title}>
      <button aria-label="Close" className="absolute inset-0 bg-forest-950/30" onClick={onClose} />
      <div className={`relative flex h-full w-full ${width} flex-col bg-card shadow-2xl`}>
        <div className="flex items-center justify-between border-b border-line px-5 py-4">
          <h2 className="min-w-0 text-lg font-bold">{title}</h2>
          <button onClick={onClose} aria-label="Close" className="grid h-9 w-9 place-items-center rounded-lg hover:bg-forest-50"><X size={20} /></button>
        </div>
        <div className="flex-1 overflow-y-auto p-5">{children}</div>
      </div>
    </div>
  )
}

export const inputCls = 'h-10 w-full rounded-xl border border-line bg-white px-3 text-[14px] outline-none focus:border-forest-500 focus:ring-2 focus:ring-forest-100'
export function Field({ label, hint, children }) {
  return (
    <label className="grid gap-1">
      <span className="text-[12.5px] font-bold text-ink-2">{label}</span>
      {children}
      {hint && <span className="text-[12px] text-ink-3">{hint}</span>}
    </label>
  )
}

export const Demo = () => <Badge tone="warn" className="!text-[10px] tracking-wider">DEMO</Badge>
export const Empty = ({ children = 'Nothing here yet' }) => <p className="py-8 text-center text-ink-3">{children}</p>
