import { useEffect, useMemo, useState } from 'react'
import { Plus, Search } from 'lucide-react'
import { api, dmy, inr, kg, useAction, useApp, useFetch } from '../lib/app.js'
import { Badge, Button, Card, Drawer, Field, PageHeader, Status, Table, Tabs, inputCls } from '../components/ui.jsx'
import { SimpleBars } from '../components/charts.jsx'

const GRADE_RATE = { A: 1, B: 0.92, C: 0.8 }
const suggestGrade = (m, f) => (m <= 10 && f <= 1 ? 'A' : m <= 12 && f <= 2 ? 'B' : 'C')
const GradeChip = ({ g }) => <span className={`inline-grid h-6 w-6 place-items-center rounded-md text-xs font-extrabold ${{ A: 'bg-forest-800 text-white', B: 'bg-forest-500 text-white', C: 'bg-forest-300 text-forest-950' }[g]}`}>{g}</span>

export default function Collections() {
  const { tick } = useApp()
  const [tab, setTab] = useState('collections')
  const { data: req } = useFetch(`/requests/summary?t=${tick}`, 5000)
  const { data: cols } = useFetch(`/collections?t=${tick}`, 5000)
  const awaiting = cols?.filter((c) => c.status === 'submitted' || c.status === 'inspected').length
  return (
    <div>
      <PageHeader title="Collections & quality" sub="Farmer submissions, weighment, grading and pickups. Stock only changes when you accept a weighed collection." />
      <Tabs value={tab} onChange={setTab} tabs={[
        ['collections', 'Collections', awaiting], ['pickups', 'Pickup requests', req?.pickups_requested], ['schedules', 'Village schedules'], ['quality', 'Quality records']]} />
      {tab === 'collections' && <CollectionsTab cols={cols} />}
      {tab === 'pickups' && <Pickups />}
      {tab === 'schedules' && <Schedules />}
      {tab === 'quality' && <Quality cols={cols} />}
    </div>
  )
}

function CollectionsTab({ cols }) {
  const [q, setQ] = useState('')
  const [status, setStatus] = useState('open')
  const [open, setOpen] = useState(null)
  const [adding, setAdding] = useState(false)
  const rows = useMemo(() => (cols || []).filter((c) =>
    (status === 'all' || (status === 'open' ? ['submitted', 'inspected'].includes(c.status) : c.status === status)) &&
    (!q || `${c.farmer_name} ${c.code} ${c.village} ${c.crop}`.toLowerCase().includes(q.toLowerCase()))), [cols, q, status])
  const current = cols?.find((c) => c.id === open)
  return (
    <Card pad={false}>
      <div className="flex flex-wrap items-center gap-2 border-b border-line p-4">
        <div className="relative min-w-56 flex-1">
          <Search size={16} className="absolute left-3 top-3 text-ink-3" />
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search farmer, village, code, crop" className={`${inputCls} pl-9`} />
        </div>
        <select value={status} onChange={(e) => setStatus(e.target.value)} className={`${inputCls} w-auto!`} aria-label="Status filter">
          <option value="open">Needs action</option><option value="all">All</option><option value="submitted">Submitted</option>
          <option value="inspected">Inspected</option><option value="accepted">Accepted</option><option value="rejected">Rejected</option>
        </select>
        <Button onClick={() => setAdding(true)}><Plus size={16} />Record collection</Button>
      </div>
      <Table rows={rows} onRow={(r) => setOpen(r.id)} rowClass={(r) => (r.status === 'submitted' ? 'row-new' : '')} cols={[
        { key: 'code', label: 'Code', render: (r) => <span className="font-semibold">{r.code}</span> },
        { key: 'farmer', label: 'Farmer', render: (r) => <div><p className="font-semibold">{r.farmer_name}</p><p className="text-[12px] text-ink-3">{r.farmer_code} · {r.village}</p></div> },
        { key: 'crop', label: 'Produce', render: (r) => r.crop },
        { key: 'qty', label: 'Declared', right: true, render: (r) => kg(r.declared_qty_kg) },
        { key: 'w', label: 'Weighed', right: true, render: (r) => (r.inspection ? kg(r.inspection.weighed_qty_kg) : '—') },
        { key: 'g', label: 'Grade', render: (r) => (r.inspection ? <GradeChip g={r.inspection.grade} /> : '—') },
        { key: 'date', label: 'Date', render: (r) => dmy(r.collection_date) },
        { key: 'src', label: 'Source', render: (r) => <Badge tone={r.source === 'voice' ? 'warn' : 'muted'}>{r.source}</Badge> },
        { key: 'status', label: 'Status', render: (r) => <Status s={r.status} /> },
      ]} />
      <InspectDrawer c={current} onClose={() => setOpen(null)} />
      <AddCollection open={adding} onClose={() => setAdding(false)} />
    </Card>
  )
}

function InspectDrawer({ c, onClose }) {
  const act = useAction()
  const { crops } = useApp()
  const [f, setF] = useState({ weighed: '', moisture: '', foreign: '', grade: '', remarks: '', accept: true })
  const [reject, setReject] = useState('')
  useEffect(() => {
    if (c) setF({ weighed: c.inspection?.weighed_qty_kg ?? c.declared_qty_kg, moisture: c.inspection?.moisture_pct ?? '', foreign: c.inspection?.foreign_matter_pct ?? '', grade: c.inspection?.grade ?? '', remarks: c.inspection?.remarks ?? '', accept: true })
  }, [c?.id]) // eslint-disable-line react-hooks/exhaustive-deps
  if (!c) return null
  const m = parseFloat(f.moisture), fm = parseFloat(f.foreign), w = parseFloat(f.weighed)
  const auto = !isNaN(m) && !isNaN(fm) ? suggestGrade(m, fm) : null
  const grade = f.grade || auto
  const base = crops?.find((x) => x.code === c.crop_code)?.base_rate_per_kg
  const rate = grade && base ? +(base * GRADE_RATE[grade]).toFixed(2) : null
  const diff = w && c.declared_qty_kg ? ((w - c.declared_qty_kg) / c.declared_qty_kg) * 100 : 0
  const editable = ['submitted', 'inspected'].includes(c.status)
  const save = () => act(() => api.post(`/collections/${c.id}/inspection`, { weighed_qty_kg: w, moisture_pct: m, foreign_matter_pct: fm, grade: f.grade || null, remarks: f.remarks, accept: f.accept }),
    (r) => (r.status === 'accepted' ? `${r.code} accepted: ${kg(r.inspection.weighed_qty_kg)} grade ${r.inspection.grade} added to stock, payment created` : `${r.code} weighment saved`)).then((r) => r && onClose())
  return (
    <Drawer open title={`${c.code} · ${c.farmer_name}`} onClose={onClose}>
      <div className="grid gap-4">
        <div className="grid grid-cols-2 gap-3 rounded-xl bg-forest-50 p-3 text-[13.5px]">
          <div><p className="text-ink-3">Produce</p><p className="font-bold">{c.crop}</p></div>
          <div><p className="text-ink-3">Declared</p><p className="num font-bold">{kg(c.declared_qty_kg)}</p></div>
          <div><p className="text-ink-3">Village</p><p className="font-bold">{c.village}</p></div>
          <div><p className="text-ink-3">Status</p><Status s={c.status} /></div>
          {c.raw_command && <div className="col-span-2"><p className="text-ink-3">Farmer said</p><p className="font-semibold">“{c.raw_command}”</p></div>}
        </div>
        {editable ? (
          <>
            <h3 className="font-bold">Weighment & quality</h3>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <Field label="Weighed (kg)"><input className={inputCls} inputMode="decimal" value={f.weighed} onChange={(e) => setF({ ...f, weighed: e.target.value })} /></Field>
              <Field label="Moisture %"><input className={inputCls} inputMode="decimal" value={f.moisture} onChange={(e) => setF({ ...f, moisture: e.target.value })} /></Field>
              <Field label="Foreign matter %"><input className={inputCls} inputMode="decimal" value={f.foreign} onChange={(e) => setF({ ...f, foreign: e.target.value })} /></Field>
            </div>
            {Math.abs(diff) > 5 && <p className="rounded-xl bg-wheat-100 p-2 text-[13px] text-[#7a5300]">Check: weighed quantity differs from declared by {diff.toFixed(1)}%. It will appear in the daily report.</p>}
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[12.5px] font-bold text-ink-2">Grade</span>
              {['A', 'B', 'C'].map((g) => (
                <button key={g} onClick={() => setF({ ...f, grade: f.grade === g ? '' : g })}
                  className={`h-9 rounded-lg px-3 font-bold ring-1 ${grade === g ? 'bg-forest-800 text-white ring-forest-800' : 'ring-line hover:bg-forest-50'}`}>{g}</button>
              ))}
              {auto && <span className="text-[12.5px] text-ink-3">Suggested {auto} (A: ≤10% moisture & ≤1% FM; B: ≤12% & ≤2%)</span>}
            </div>
            {rate && w > 0 && <p className="num rounded-xl bg-card p-3 ring-1 ring-line">Rate ₹{rate}/kg × {kg(w)} = <b className="text-lg">{inr(rate * w)}</b> <span className="text-ink-3">(farmer payment)</span></p>}
            <Field label="Remarks"><input className={inputCls} value={f.remarks} onChange={(e) => setF({ ...f, remarks: e.target.value })} /></Field>
            <label className="flex items-center gap-2 font-semibold"><input type="checkbox" checked={f.accept} onChange={(e) => setF({ ...f, accept: e.target.checked })} className="h-4 w-4 accent-forest-800" /> Accept into inventory now (authorised)</label>
            <Button size="lg" disabled={!(w > 0) || isNaN(m) || isNaN(fm)} onClick={save}>{f.accept ? 'Save & accept into stock' : 'Save weighment'}</Button>
            {c.status === 'inspected' && !f.accept && <Button variant="subtle" onClick={() => act(() => api.post(`/collections/${c.id}/accept`), 'Accepted into stock').then((r) => r && onClose())}>Accept existing weighment</Button>}
            <div className="mt-2 grid gap-2 rounded-xl border border-clay-100 p-3">
              <Field label="Reject with reason"><input className={inputCls} value={reject} onChange={(e) => setReject(e.target.value)} placeholder="e.g. heavily damaged, not our member" /></Field>
              <Button variant="danger" disabled={reject.trim().length < 3} onClick={() => act(() => api.post(`/collections/${c.id}/reject`, { reason: reject }), 'Collection rejected; farmer notified').then((r) => r && onClose())}>Reject collection</Button>
            </div>
          </>
        ) : c.inspection && (
          <div className="grid grid-cols-2 gap-3 text-[13.5px]">
            <div><p className="text-ink-3">Weighed</p><p className="num font-bold">{kg(c.inspection.weighed_qty_kg)}</p></div>
            <div><p className="text-ink-3">Grade</p><GradeChip g={c.inspection.grade} /></div>
            <div><p className="text-ink-3">Moisture / FM</p><p className="font-bold">{c.inspection.moisture_pct}% / {c.inspection.foreign_matter_pct}%</p></div>
            <div><p className="text-ink-3">Amount</p><p className="num font-bold">{inr(c.inspection.amount)}</p></div>
            <div><p className="text-ink-3">Inspected by</p><p className="font-bold">{c.inspection.inspected_by}</p></div>
            <div><p className="text-ink-3">Accepted by</p><p className="font-bold">{c.accepted_by || '—'}</p></div>
          </div>
        )}
      </div>
    </Drawer>
  )
}

function AddCollection({ open, onClose }) {
  const act = useAction()
  const [farmers, setFarmers] = useState([])
  const [crops, setCrops] = useState([])
  const [f, setF] = useState({ farmer_id: '', crop_id: '', quantity_kg: '', notes: '' })
  useEffect(() => { if (open) { api.get('/farmers').then(setFarmers); api.get('/crops').then(setCrops) } }, [open])
  return (
    <Drawer open={open} onClose={onClose} title="Record a collection">
      <div className="grid gap-3">
        <Field label="Farmer"><select className={inputCls} value={f.farmer_id} onChange={(e) => setF({ ...f, farmer_id: +e.target.value })}><option value="">Select…</option>{farmers.map((x) => <option key={x.id} value={x.id}>{x.name} ({x.code}, {x.village})</option>)}</select></Field>
        <Field label="Crop"><select className={inputCls} value={f.crop_id} onChange={(e) => setF({ ...f, crop_id: +e.target.value })}><option value="">Select…</option>{crops.map((x) => <option key={x.id} value={x.id}>{x.name_en}</option>)}</select></Field>
        <Field label="Declared quantity (kg)"><input className={inputCls} inputMode="decimal" value={f.quantity_kg} onChange={(e) => setF({ ...f, quantity_kg: e.target.value })} /></Field>
        <Field label="Notes"><input className={inputCls} value={f.notes} onChange={(e) => setF({ ...f, notes: e.target.value })} /></Field>
        <Button disabled={!f.farmer_id || !f.crop_id || !(parseFloat(f.quantity_kg) > 0)}
          onClick={() => act(() => api.post('/collections', { ...f, quantity_kg: parseFloat(f.quantity_kg) }), (r) => `${r.code} recorded; weigh it next`).then((r) => r && onClose())}>Save</Button>
        <p className="text-[12.5px] text-ink-3">Tip: you can also say “Ramlal se 120 kg soybean aaya” to the voice agent.</p>
      </div>
    </Drawer>
  )
}

function Pickups() {
  const { tick } = useApp()
  const act = useAction()
  const { data } = useFetch(`/harvests?t=${tick}`, 5000)
  const { data: scheds } = useFetch(`/schedules?t=${tick}`, 10000)
  const rows = (data || []).filter((h) => ['collection_requested', 'scheduled', 'available'].includes(h.status))
  return (
    <Card pad={false} title="Farmer harvests & pickup requests" action={<span className="text-[12.5px] text-ink-3">Mark “Received” when produce reaches the centre → it enters weighment.</span>}>
      <Table rows={data ? rows : null} empty="No open harvests" cols={[
        { key: 'code', label: 'Code', render: (r) => <span className="font-semibold">{r.code}</span> },
        { key: 'farmer', label: 'Farmer', render: (r) => <div><p className="font-semibold">{r.farmer_name}</p><p className="text-[12px] text-ink-3">{r.village} · {r.phone}</p></div> },
        { key: 'crop', label: 'Produce', render: (r) => `${r.crop} · ${kg(r.quantity_kg)}` },
        { key: 'pref', label: 'Preferred', render: (r) => dmy(r.preferred_date) },
        { key: 'sched', label: 'Pickup', render: (r) => r.schedule ? <span className="text-[13px]">{dmy(r.schedule.date)} · {r.schedule.time_window}</span> : (
          <select className={`${inputCls} h-8 w-44!`} defaultValue="" aria-label="Assign schedule"
            onChange={(e) => e.target.value && act(() => api.post(`/harvests/${r.id}/schedule`, { schedule_id: +e.target.value }), 'Pickup scheduled; farmer notified')}>
            <option value="">Assign schedule…</option>
            {scheds?.filter((s) => s.village === r.village).map((s) => <option key={s.id} value={s.id}>{dmy(s.date)} {s.time_window}</option>)}
          </select>) },
        { key: 'status', label: 'Status', render: (r) => <Status s={r.status} /> },
        { key: 'act', label: '', render: (r) => <Button size="sm" variant="subtle" onClick={() => act(() => api.post(`/harvests/${r.id}/receive`), (c) => `Received as ${c.code}; ready for weighment`)}>Received</Button> },
      ]} />
    </Card>
  )
}

function Schedules() {
  const { tick } = useApp()
  const act = useAction()
  const { data } = useFetch(`/schedules?t=${tick}`, 10000)
  const [villages, setVillages] = useState([])
  const [f, setF] = useState({ village: '', scheduled_date: '', time_window: '8:00-11:00 AM', location: '', vehicle: '' })
  useEffect(() => { api.get('/villages').then(setVillages) }, [])
  return (
    <div className="grid gap-4 xl:grid-cols-3">
      <Card pad={false} title="Upcoming village pickups" className="xl:col-span-2">
        <Table rows={data} empty="No upcoming schedules" cols={[
          { key: 'date', label: 'Date', render: (r) => <b>{dmy(r.date)}</b> },
          { key: 'village', label: 'Village' }, { key: 'time_window', label: 'Time' }, { key: 'location', label: 'Collection point' },
          { key: 'vehicle', label: 'Vehicle' }, { key: 'p', label: 'Pickups', right: true, render: (r) => `${r.pickups} · ${kg(r.pickup_kg)}` },
        ]} />
      </Card>
      <Card title="Plan a pickup">
        <div className="grid gap-3">
          <Field label="Village"><select className={inputCls} value={f.village} onChange={(e) => setF({ ...f, village: e.target.value })}><option value="">Select…</option>{villages.map((v) => <option key={v}>{v}</option>)}</select></Field>
          <Field label="Date"><input type="date" className={inputCls} value={f.scheduled_date} onChange={(e) => setF({ ...f, scheduled_date: e.target.value })} /></Field>
          <Field label="Time window"><input className={inputCls} value={f.time_window} onChange={(e) => setF({ ...f, time_window: e.target.value })} /></Field>
          <Field label="Collection point"><input className={inputCls} value={f.location} onChange={(e) => setF({ ...f, location: e.target.value })} /></Field>
          <Field label="Vehicle"><input className={inputCls} value={f.vehicle} onChange={(e) => setF({ ...f, vehicle: e.target.value })} placeholder="MP37-G-2045" /></Field>
          <Button disabled={!f.village || !f.scheduled_date || !f.location}
            onClick={() => act(() => api.post('/schedules', { ...f, crops: [] }), 'Schedule created; village farmers notified, matching requests attached')}>Create & notify farmers</Button>
        </div>
      </Card>
    </div>
  )
}

function Quality({ cols }) {
  const rows = (cols || []).filter((c) => c.inspection)
  const dist = ['A', 'B', 'C'].map((g) => ({ grade: `Grade ${g}`, kg: Math.round(rows.filter((r) => r.inspection.grade === g).reduce((a, r) => a + r.inspection.weighed_qty_kg, 0)) }))
  const avgM = rows.length ? rows.reduce((a, r) => a + r.inspection.moisture_pct, 0) / rows.length : 0
  return (
    <div className="grid gap-4 xl:grid-cols-3">
      <Card title="Weighed kg by grade" action={<span className="text-[12.5px] text-ink-3">avg moisture {avgM.toFixed(1)}%</span>}>
        <SimpleBars data={dist} x="grade" y="kg" name="Weighed" />
      </Card>
      <Card pad={false} title="Weighment & quality records" className="xl:col-span-2">
        <Table rows={cols ? rows : null} cols={[
          { key: 'code', label: 'Code' }, { key: 'farmer_name', label: 'Farmer' }, { key: 'crop', label: 'Crop' },
          { key: 'w', label: 'Weighed', right: true, render: (r) => kg(r.inspection.weighed_qty_kg) },
          { key: 'm', label: 'Moist.', right: true, render: (r) => `${r.inspection.moisture_pct}%` },
          { key: 'f', label: 'FM', right: true, render: (r) => `${r.inspection.foreign_matter_pct}%` },
          { key: 'g', label: 'Grade', render: (r) => <GradeChip g={r.inspection.grade} /> },
          { key: 'a', label: 'Amount', right: true, render: (r) => inr(r.inspection.amount) },
          { key: 'by', label: 'By', render: (r) => <span className="text-[12.5px] text-ink-3">{r.inspection.inspected_by}</span> },
        ]} />
      </Card>
    </div>
  )
}
