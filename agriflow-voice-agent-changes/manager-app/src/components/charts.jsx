import { Area, AreaChart, Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

// Grades are ordered quality, so they use ONE hue light->dark (sequential), not categorical colors.
export const GRADE_COLORS = { A: '#1f4f36', B: '#478568', C: '#a6c7b4' }
const AXIS = { fontSize: 12, fill: '#66716a' }
const GRID = '#e5e8e3'
const fmtKg = (v) => (v >= 1000 ? `${(v / 1000).toFixed(1)}t` : `${Math.round(v)}`)

function Tip({ active, payload, label, unit = 'kg', labelFmt }) {
  if (!active || !payload?.length) return null
  return (
    <div className="rounded-xl border border-line bg-card px-3 py-2 text-[13px] shadow-lg">
      <p className="mb-1 font-bold text-ink">{labelFmt ? labelFmt(label) : label}</p>
      {payload.map((p) => (
        <p key={p.dataKey} className="num flex items-center gap-2 text-ink-2">
          <span className="inline-block h-2.5 w-2.5 rounded-sm" style={{ background: p.color }} />
          {p.name}: <b className="text-ink">{Number(p.value).toLocaleString('en-IN')} {unit}</b>
        </p>
      ))}
    </div>
  )
}

const day = (iso) => new Date(iso + 'T00:00:00').toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })

export function TrendChart({ data }) {
  return (
    <ResponsiveContainer width="100%" height={220}>
      <AreaChart data={data} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
        <defs>
          <linearGradient id="trendFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#286446" stopOpacity={0.25} />
            <stop offset="100%" stopColor="#286446" stopOpacity={0.02} />
          </linearGradient>
        </defs>
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis dataKey="date" tickFormatter={day} tick={AXIS} axisLine={false} tickLine={false} interval={1} />
        <YAxis tickFormatter={fmtKg} tick={AXIS} axisLine={false} tickLine={false} width={48} />
        <Tooltip content={<Tip labelFmt={day} />} cursor={{ stroke: '#478568', strokeDasharray: '3 3' }} />
        <Area type="monotone" dataKey="kg" name="Collected" stroke="#1f4f36" strokeWidth={2} fill="url(#trendFill)"
          dot={false} activeDot={{ r: 5, stroke: '#ffffff', strokeWidth: 2 }} />
      </AreaChart>
    </ResponsiveContainer>
  )
}

export function InventoryChart({ data }) {
  const h = Math.max(160, data.length * 44 + 50)
  return (
    <ResponsiveContainer width="100%" height={h}>
      <BarChart data={data} layout="vertical" margin={{ top: 0, right: 12, left: 8, bottom: 0 }} barCategoryGap={10}>
        <CartesianGrid stroke={GRID} horizontal={false} />
        <XAxis type="number" tickFormatter={fmtKg} tick={AXIS} axisLine={false} tickLine={false} />
        <YAxis type="category" dataKey="crop" tick={{ ...AXIS, fill: '#445047', fontWeight: 600 }} axisLine={false} tickLine={false} width={96} />
        <Tooltip content={<Tip />} cursor={{ fill: '#f0f6f2' }} />
        <Legend iconType="square" iconSize={10} wrapperStyle={{ fontSize: 12, color: '#445047' }} formatter={(v) => <span className="text-ink-2">{v}</span>} />
        {['A', 'B', 'C'].map((g, i) => (
          <Bar key={g} dataKey={g} name={`Grade ${g}`} stackId="s" fill={GRADE_COLORS[g]} stroke="#ffffff" strokeWidth={2}
            radius={i === 2 ? [0, 4, 4, 0] : 0} maxBarSize={26} />
        ))}
      </BarChart>
    </ResponsiveContainer>
  )
}

export function SimpleBars({ data, x, y, name, height = 200 }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis dataKey={x} tick={AXIS} axisLine={false} tickLine={false} />
        <YAxis tickFormatter={fmtKg} tick={AXIS} axisLine={false} tickLine={false} width={48} />
        <Tooltip content={<Tip />} cursor={{ fill: '#f0f6f2' }} />
        <Bar dataKey={y} name={name} fill="#286446" radius={[4, 4, 0, 0]} maxBarSize={36} />
      </BarChart>
    </ResponsiveContainer>
  )
}
