import { dt, kg, useApp, useFetch } from '../lib/app.js'
import { Badge, Card, PageHeader, Stat, Table } from '../components/ui.jsx'
import { GRADE_COLORS, InventoryChart } from '../components/charts.jsx'

export default function Inventory() {
  const { tick } = useApp()
  const { data } = useFetch(`/inventory?t=${tick}`, 5000)
  const { data: moves } = useFetch(`/inventory/movements?limit=40&t=${tick}`, 5000)
  const byCrop = {}
  for (const i of data || []) {
    byCrop[i.crop] ??= { crop: i.crop, A: 0, B: 0, C: 0 }
    byCrop[i.crop][i.grade] += i.quantity_kg
  }
  const total = (data || []).reduce((a, i) => a + i.quantity_kg, 0)
  const held = (data || []).reduce((a, i) => a + i.held_kg, 0)
  return (
    <div>
      <PageHeader title="Inventory" sub="Stock grows only from accepted collections and shrinks only on approved dispatches." />
      <div className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="On hand" value={kg(total)} />
        <Stat label="Held by draft proposals" value={kg(held)} sub="not yet deducted" />
        <Stat label="Free to allocate" value={kg(total - held)} />
        <Stat label="Lots (crop × grade)" value={(data || []).filter((i) => i.quantity_kg > 0).length} />
      </div>
      <div className="grid gap-4 xl:grid-cols-5">
        <Card title="Stock by crop and grade" className="xl:col-span-3"><InventoryChart data={Object.values(byCrop).filter((r) => r.A + r.B + r.C > 0)} /></Card>
        <Card pad={false} title="Lots" className="xl:col-span-2">
          <Table rows={data?.filter((i) => i.quantity_kg > 0)} cols={[
            { key: 'crop', label: 'Crop' },
            { key: 'grade', label: 'Grade', render: (r) => <span className="inline-flex items-center gap-1.5"><span className="h-3 w-3 rounded-sm" style={{ background: GRADE_COLORS[r.grade] }} />{r.grade}</span> },
            { key: 'q', label: 'On hand', right: true, render: (r) => kg(r.quantity_kg) },
            { key: 'h', label: 'Held', right: true, render: (r) => (r.held_kg ? kg(r.held_kg) : '—') },
            { key: 'a', label: 'Free', right: true, render: (r) => <b>{kg(r.available_kg)}</b> },
          ]} />
        </Card>
      </div>
      <Card pad={false} title="Stock movements" className="mt-4">
        <Table rows={moves} cols={[
          { key: 'at', label: 'When', render: (r) => <span className="text-ink-3">{dt(r.created_at)}</span> },
          { key: 't', label: 'Type', render: (r) => <Badge tone={r.type === 'in' ? 'good' : 'info'}>{r.type === 'in' ? '▲ in' : '▼ out'}</Badge> },
          { key: 'crop', label: 'Crop', render: (r) => `${r.crop} · ${r.grade}` },
          { key: 'q', label: 'Qty', right: true, render: (r) => kg(r.quantity_kg) },
          { key: 'ref', label: 'Reference', render: (r) => `${r.ref_type} #${r.ref_id}` },
          { key: 'by', label: 'By', render: (r) => r.created_by },
        ]} />
      </Card>
    </div>
  )
}
