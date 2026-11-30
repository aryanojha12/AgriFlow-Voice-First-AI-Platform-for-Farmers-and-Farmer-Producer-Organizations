import { useState } from 'react'
import { Check, ClipboardList, Mic, ShieldCheck, Truck, X } from 'lucide-react'
import { api, dmy, inr, kg, useAction, useApp, useFetch } from '../lib/app.js'
import { Badge, Button, Card, PageHeader, Status, Table, Tabs, inputCls } from '../components/ui.jsx'

const FILL = { full: ['good', 'Fully covered'], partial: ['warn', 'Partial'], none: ['bad', 'No suitable stock'], covered: ['info', 'Already covered'] }

export default function Dispatch() {
  const { tick, crops } = useApp()
  const act = useAction()
  const [crop, setCrop] = useState('')
  const [tab, setTab] = useState('match')
  const { data: m } = useFetch(`/matching?${crop ? `crop_id=${crop}&` : ''}t=${tick}`, 8000)
  const { data: props } = useFetch(`/dispatches?t=${tick}`, 5000)
  const { data: vehicles } = useFetch(`/vehicles?t=${tick}`, 8000)
  const proposed = props?.filter((p) => p.status === 'proposed') || []
  const active = props?.filter((p) => ['approved', 'in_transit'].includes(p.status)) || []
  return (
    <div>
      <PageHeader title="Matching & dispatch" sub="Stock is matched to orders by deadline, crop and grade. Proposals never move stock until you approve them.">
        <select value={crop} onChange={(e) => setCrop(e.target.value)} className={`${inputCls} w-auto!`} aria-label="Crop filter">
          <option value="">All crops</option>{crops?.map((c) => <option key={c.id} value={c.id}>{c.name_en}</option>)}
        </select>
        <Button variant="accent" onClick={() => act(() => api.post('/dispatches/propose-from-matches', { crop_id: crop ? +crop : null }),
          (r) => (r.length ? `${r.length} draft proposal(s) created. Review and approve below.` : 'Nothing new to propose')).then(() => setTab('approve'))}>
          <ClipboardList size={16} />Create dispatch proposals
        </Button>
      </PageHeader>
      <Tabs value={tab} onChange={setTab} tabs={[['match', 'Stock ↔ order matches'], ['approve', 'Awaiting approval', proposed.length], ['active', 'Active dispatches', active.length], ['vehicles', 'Vehicles']]} />

      {tab === 'match' && m && (
        <div className="grid gap-4">
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
            {[['Orders considered', m.summary.orders_considered], ['Fully covered', m.summary.full], ['Partial', m.summary.partial], ['No suitable stock', m.summary.unmatched], ['Allocatable', kg(m.summary.allocatable_kg)]].map(([l, v]) => (
              <div key={l} className="rounded-2xl border border-line bg-card p-3"><p className="text-[12.5px] font-semibold text-ink-2">{l}</p><p className="num text-2xl font-bold">{v}</p></div>
            ))}
          </div>
          <div className="grid gap-3 xl:grid-cols-2">
            {m.matches.map((r) => (
              <Card key={r.order_id} className="grid gap-3">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <p className="text-lg font-bold">{r.order_code} · {r.buyer}</p>
                    <p className="text-ink-2">{r.crop} · grade ≥ {r.min_grade} · {kg(r.remaining_kg)} needed by {dmy(r.required_by)} ({r.days_left} d) · ₹{r.price_per_kg}/kg</p>
                  </div>
                  <Badge tone={FILL[r.fulfilment][0]}>{FILL[r.fulfilment][1]}</Badge>
                </div>
                {r.remaining_kg > 0 && (
                  <div className="h-3 w-full overflow-hidden rounded-full bg-[#e9ece7]" role="img" aria-label={`${r.allocated_kg} of ${r.remaining_kg} kg allocated`}>
                    <div className="flex h-full gap-[2px]">
                      {r.allocations.map((a, i) => <div key={i} style={{ width: `${(a.quantity_kg / r.remaining_kg) * 100}%`, background: { A: '#1f4f36', B: '#478568', C: '#a6c7b4' }[a.grade] }} title={`${kg(a.quantity_kg)} grade ${a.grade}`} />)}
                    </div>
                  </div>
                )}
                {r.allocations.length > 0 && <p className="text-[13px] text-ink-2">Allocation: {r.allocations.map((a) => `${kg(a.quantity_kg)} grade ${a.grade}`).join(' + ')} · value <b>{inr(r.value)}</b></p>}
                <details className="rounded-xl bg-forest-50/70 p-3 text-[13px]" open={r.fulfilment !== 'full'}>
                  <summary className="cursor-pointer font-bold text-forest-800">Why this match</summary>
                  <ul className="mt-1.5 list-disc space-y-0.5 pl-5 text-ink-2">{r.reasons.map((x, i) => <li key={i}>{x}</li>)}</ul>
                </details>
              </Card>
            ))}
          </div>
        </div>
      )}

      {tab === 'approve' && (
        <div className="grid gap-3">
          {proposed.length === 0 && <Card><p className="py-6 text-center text-ink-3">No proposals waiting. Use “Create dispatch proposals”, or say “prepare dispatch proposals”.</p></Card>}
          {proposed.map((p) => <ProposalCard key={p.id} p={p} vehicles={vehicles || []} />)}
        </div>
      )}

      {tab === 'active' && (
        <Card pad={false}>
          <Table rows={active} empty="No active dispatches" cols={[
            { key: 'code', label: 'Dispatch', render: (r) => <span className="font-semibold">{r.code}</span> },
            { key: 'o', label: 'Order', render: (r) => `${r.order_code} · ${r.buyer}` },
            { key: 'c', label: 'Load', render: (r) => `${kg(r.quantity_kg)} ${r.crop} ${r.grade}` },
            { key: 'v', label: 'Vehicle', render: (r) => r.vehicle?.registration },
            { key: 'd', label: 'Planned', render: (r) => dmy(r.planned_date) },
            { key: 'by', label: 'Approved by', render: (r) => r.decided_by },
            { key: 's', label: 'Status', render: (r) => <Status s={r.status} /> },
            { key: 'x', label: '', render: (r) => <Button size="sm" variant="subtle" onClick={() => act(() => api.post(`/dispatches/${r.id}/status`, { status: r.status === 'approved' ? 'in_transit' : 'delivered' }), 'Dispatch updated')}>{r.status === 'approved' ? 'Mark in transit' : 'Mark delivered'}</Button> },
          ]} />
        </Card>
      )}

      {tab === 'vehicles' && (
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
          {vehicles?.map((v) => (
            <Card key={v.id} className="grid gap-2">
              <div className="flex items-center justify-between"><p className="text-lg font-bold">{v.registration}</p><Status s={v.status} /></div>
              <p className="text-ink-2">{v.vehicle_type} · {kg(v.capacity_kg)}</p>
              <p className="text-[13px] text-ink-3">{v.driver_name} · {v.driver_phone}</p>
              {['available', 'maintenance'].includes(v.status) && (
                <Button size="sm" variant="ghost" onClick={() => act(() => api.post(`/vehicles/${v.id}/status`, { status: v.status === 'available' ? 'maintenance' : 'available' }), 'Vehicle updated')}>
                  {v.status === 'available' ? 'Send to maintenance' : 'Mark available'}
                </Button>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  )
}

export function ProposalCard({ p, vehicles, compact = false }) {
  const act = useAction()
  const [vehicle, setVehicle] = useState(p.vehicle?.id || '')
  const free = vehicles.filter((v) => v.status === 'available')
  return (
    <Card className={`grid gap-3 border-l-4 border-l-wheat-500 ${compact ? '!p-3' : ''}`}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="text-lg font-bold">{p.code} · {p.order_code} · {p.buyer}</p>
          <p className="text-ink-2">{kg(p.quantity_kg)} {p.crop} grade {p.grade} → {p.delivery_location} · planned {dmy(p.planned_date)} · value <b>{inr(p.value)}</b></p>
        </div>
        <div className="flex gap-1.5">
          <Badge tone="warn">awaiting approval</Badge>
          {p.proposed_via?.startsWith('ai_') && <Badge tone="info"><Mic size={12} />voice draft</Badge>}
        </div>
      </div>
      {!compact && <p className="rounded-xl bg-forest-50/70 p-3 text-[13px] text-ink-2"><b className="text-forest-800">Reasoning: </b>{p.reasoning}</p>}
      <div className="flex flex-wrap items-center gap-2">
        <Truck size={18} className="text-ink-3" />
        <select value={vehicle} onChange={(e) => setVehicle(e.target.value ? +e.target.value : '')} className={`${inputCls} h-9 w-auto!`} aria-label="Vehicle">
          <option value="">Choose vehicle…</option>
          {p.vehicle && !free.some((v) => v.id === p.vehicle.id) && <option value={p.vehicle.id}>{p.vehicle.registration} (suggested)</option>}
          {free.map((v) => <option key={v.id} value={v.id}>{v.registration} · {v.vehicle_type} · {kg(v.capacity_kg)}</option>)}
        </select>
        <div className="flex-1" />
        <Button variant="danger" size="sm" onClick={() => act(() => api.post(`/dispatches/${p.id}/reject`, { reason: 'Rejected by manager' }), `${p.code} rejected`)}><X size={15} />Reject</Button>
        <Button size="sm" disabled={!vehicle} onClick={() => act(() => api.post(`/dispatches/${p.id}/approve`, { vehicle_id: vehicle || null }), `${p.code} approved: ${kg(p.quantity_kg)} deducted from stock`)}>
          <ShieldCheck size={15} />Approve dispatch
        </Button>
      </div>
      <p className="flex items-center gap-1 text-[12px] text-ink-3"><Check size={13} />Approval deducts stock, assigns the vehicle and updates the buyer order. Only managers can approve.</p>
    </Card>
  )
}
