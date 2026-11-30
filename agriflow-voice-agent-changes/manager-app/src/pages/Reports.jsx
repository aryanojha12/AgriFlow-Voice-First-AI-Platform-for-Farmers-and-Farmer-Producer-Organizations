import { useState } from 'react'
import { Printer } from 'lucide-react'
import { dmy, inr, kg, useApp, useFetch } from '../lib/app.js'
import { Badge, Button, Card, PageHeader, Status, Table, inputCls } from '../components/ui.jsx'

export default function Reports() {
  const { tick, today } = useApp()
  const [day, setDay] = useState(today)
  const { data: r } = useFetch(`/reports/daily?day=${day}&t=${tick}`, 10000)
  return (
    <div className="print:bg-white">
      <PageHeader title="Daily operations report" sub={r ? `Sehore Kisan Producer Company (Demo) · ${new Date(r.date + 'T00:00:00').toDateString()}` : ''}>
        <input type="date" value={day} max={today} onChange={(e) => setDay(e.target.value)} className={`${inputCls} w-auto!`} aria-label="Report date" />
        <Button variant="ghost" onClick={() => window.print()}><Printer size={16} />Print</Button>
      </PageHeader>
      {r && (
        <div className="grid gap-4">
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
            {[['Collections', r.collections.count], ['Declared', kg(r.collections.total_declared_kg)], ['Accepted', kg(r.collections.total_accepted_kg)],
              ['Pending payments', inr(r.pending_payments.total_amount)], ['Missing records', r.missing_records.length]].map(([l, v]) => (
              <div key={l} className="rounded-2xl border border-line bg-card p-4"><p className="text-[12.5px] font-semibold text-ink-2">{l}</p><p className="num text-2xl font-bold">{v}</p></div>
            ))}
          </div>
          <div className="grid gap-4 xl:grid-cols-2">
            <Card pad={false} title="1 · Farmer-wise collection">
              <Table rows={r.collections.by_farmer} rowKey={(x) => x.farmer} empty="No collections on this day" cols={[
                { key: 'farmer', label: 'Farmer', render: (x) => <div><p className="font-semibold">{x.farmer}</p><p className="text-[12px] text-ink-3">{x.farmer_code} · {x.village}</p></div> },
                { key: 'collections', label: 'Lots', right: true }, { key: 'd', label: 'Declared', right: true, render: (x) => kg(x.declared_kg) },
                { key: 'a', label: 'Accepted', right: true, render: (x) => kg(x.accepted_kg) }]} />
            </Card>
            <Card pad={false} title="2 · Available inventory">
              <Table rows={r.inventory} rowKey={(x) => x.inventory_id} cols={[
                { key: 'crop', label: 'Crop' }, { key: 'grade', label: 'Grade' }, { key: 'o', label: 'On hand', right: true, render: (x) => kg(x.on_hand_kg) },
                { key: 'h', label: 'Held', right: true, render: (x) => kg(x.held_kg) }, { key: 'a', label: 'Free', right: true, render: (x) => <b>{kg(x.available_kg)}</b> }]} />
            </Card>
            <Card pad={false} title="3 · Pending buyer orders">
              <Table rows={r.pending_orders} rowKey={(x) => x.code} empty="No pending orders" cols={[
                { key: 'code', label: 'Order' }, { key: 'buyer', label: 'Buyer' }, { key: 'c', label: 'Crop', render: (x) => `${x.crop} ≥${x.min_grade}` },
                { key: 'r', label: 'Still needed', right: true, render: (x) => kg(x.remaining_kg) }, { key: 'd', label: 'Due', render: (x) => dmy(x.required_by) }]} />
            </Card>
            <Card pad={false} title="4 · Dispatch status">
              <Table rows={r.dispatches} rowKey={(x) => x.code} empty="No dispatch activity" cols={[
                { key: 'code', label: 'Dispatch' }, { key: 'o', label: 'Order', render: (x) => `${x.order} · ${x.buyer}` },
                { key: 'q', label: 'Qty', right: true, render: (x) => kg(x.quantity_kg) }, { key: 'v', label: 'Vehicle', render: (x) => x.vehicle || '—' },
                { key: 's', label: 'Status', render: (x) => <Status s={x.status} /> }]} />
            </Card>
            <Card pad={false} title="5 · Pending farmer payments">
              <Table rows={r.pending_payments.items} rowKey={(x) => x.code} empty="None" cols={[
                { key: 'code', label: 'Payment' }, { key: 'farmer', label: 'Farmer' }, { key: 'a', label: 'Amount', right: true, render: (x) => inr(x.amount) },
                { key: 's', label: 'Status', render: (x) => <Status s={x.status} /> }]} />
            </Card>
            <Card title="6 · Missing or inconsistent records">
              {r.missing_records.length === 0 ? <p className="text-ink-3">None. All records are complete.</p> : (
                <ul className="grid gap-2">{r.missing_records.map((m, i) => (
                  <li key={i} className="flex items-start gap-2 rounded-xl bg-wheat-100/60 p-2.5 text-[13.5px]">
                    <Badge tone="warn">{m.type.replace(/_/g, ' ')}</Badge><span><b>{m.ref}</b> · {m.detail}</span></li>))}</ul>)}
            </Card>
          </div>
        </div>
      )}
    </div>
  )
}
