import { AlertTriangle, ArrowRight, Boxes, ClipboardCheck, IndianRupee, PackageCheck, Scale, Truck } from 'lucide-react'
import { dt, inr, kg, useApp, useFetch } from '../lib/app.js'
import { Badge, Card, Demo, PageHeader, Stat, Status } from '../components/ui.jsx'
import { InventoryChart, TrendChart } from '../components/charts.jsx'

const VIA = { ui: ['muted', 'Dashboard'], ai_mock: ['info', 'Voice agent'], ai_claude: ['info', 'Voice agent (Claude)'], mock_rules: ['info', 'Voice agent'], system: ['muted', 'System'] }

export default function Overview() {
  const { go, tick } = useApp()
  const { data: o } = useFetch(`/dashboard/overview?t=${tick}`, 5000)
  const { data: req } = useFetch(`/requests/summary?t=${tick}`, 5000)
  const { data: latest } = useFetch(`/collections?t=${tick}`, 5000)
  const k = o?.kpis
  const tasks = k && req ? [
    { n: k.awaiting_weighment, label: 'collections awaiting weighment & quality', page: 'collections', icon: Scale },
    { n: k.awaiting_acceptance, label: 'inspected, awaiting acceptance into stock', page: 'collections', icon: PackageCheck },
    { n: k.dispatch_awaiting_approval, label: 'dispatch proposals need your approval', page: 'dispatch', icon: Truck },
    { n: k.payments_pending_count, label: `farmer payments to approve / release (${inr(k.payments_pending_amount)})`, page: 'payments', icon: IndianRupee },
    { n: req.pickups_requested, label: 'farmer pickup requests to schedule', page: 'collections', icon: Truck },
    { n: req.inputs_requested + req.bookings_requested, label: 'input orders & machinery bookings', page: 'requests', icon: ClipboardCheck },
    { n: req.issues_open + req.messages_open, label: 'crop problems & farmer messages', page: 'requests', icon: AlertTriangle },
  ] : []
  return (
    <div>
      <PageHeader title="Operations overview" sub={o ? `${new Date(o.date + 'T00:00:00').toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'long' })} · live, refreshes every 5 s` : 'Loading…'}>
        <Demo />
      </PageHeader>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-3 xl:grid-cols-6">
        <Stat label="Collected today" value={k ? kg(k.today_kg) : '—'} sub={k ? `${k.today_collections} collection(s)` : ''} icon={Scale} onClick={() => go('collections')} />
        <Stat label="Awaiting weighment" value={k?.awaiting_weighment ?? '—'} sub={k ? `+${k.awaiting_acceptance} awaiting acceptance` : ''} tone={k?.awaiting_weighment ? 'warn' : 'default'} icon={ClipboardCheck} onClick={() => go('collections')} />
        <Stat label="Stock on hand" value={k ? kg(k.inventory_kg) : '—'} sub="all crops & grades" icon={Boxes} onClick={() => go('inventory')} />
        <Stat label="Open buyer orders" value={k?.open_orders ?? '—'} sub={k ? `${kg(k.open_order_kg)} still to supply` : ''} icon={PackageCheck} onClick={() => go('orders')} />
        <Stat label="Dispatch approvals" value={k?.dispatch_awaiting_approval ?? '—'} sub={k ? `${k.vehicles_available} vehicle(s) free` : ''} tone={k?.dispatch_awaiting_approval ? 'warn' : 'default'} icon={Truck} onClick={() => go('dispatch')} />
        <Stat label="Payments pending" value={k ? inr(k.payments_pending_amount) : '—'} sub={k ? `${k.payments_pending_count} farmer payment(s)` : ''} icon={IndianRupee} onClick={() => go('payments')} />
      </div>

      <div className="mt-4 grid gap-4 xl:grid-cols-3">
        <Card title="Collections, last 14 days" className="xl:col-span-2" action={<span className="text-[12.5px] text-ink-3">kg declared per day</span>}>
          {o ? <TrendChart data={o.collection_trend} /> : <div className="h-[220px]" />}
        </Card>
        <Card title="Needs attention">
          <ul className="grid gap-1.5">
            {tasks.filter((x) => x.n > 0).map((x) => (
              <li key={x.label}>
                <button onClick={() => go(x.page)} className="flex w-full items-center gap-3 rounded-xl px-2 py-2 text-left hover:bg-forest-50">
                  <span className="num grid h-8 min-w-8 place-items-center rounded-lg bg-wheat-100 px-1.5 font-extrabold text-[#7a5300]">{x.n}</span>
                  <span className="flex-1 text-[13.5px] text-ink-2">{x.label}</span>
                  <ArrowRight size={16} className="text-ink-3" />
                </button>
              </li>
            ))}
            {tasks.length > 0 && tasks.every((x) => !x.n) && <p className="py-6 text-center text-ink-3">Nothing needs attention.</p>}
          </ul>
        </Card>
      </div>

      <div className="mt-4 grid gap-4 xl:grid-cols-2">
        <Card title="Stock by crop and grade" action={<button onClick={() => go('inventory')} className="text-[13px] font-bold text-forest-700">Inventory →</button>}>
          {o && <InventoryChart data={o.inventory_by_crop.filter((r) => r.A + r.B + r.C > 0)} />}
        </Card>
        <Card title="Latest collections" action={<button onClick={() => go('collections')} className="text-[13px] font-bold text-forest-700">All →</button>}>
          <ul className="divide-y divide-line/70">
            {latest?.slice(0, 7).map((c) => (
              <li key={c.id} className={`flex items-center gap-3 py-2 ${c.status === 'submitted' ? 'row-new' : ''}`}>
                <div className="min-w-0 flex-1">
                  <p className="truncate font-semibold">{c.farmer_name} <span className="font-normal text-ink-3">· {c.village}</span></p>
                  <p className="text-[12.5px] text-ink-3">{c.code} · {c.crop} · {c.collection_date}{c.source === 'voice' ? ' · by voice' : c.source === 'pickup' ? ' · pickup' : ''}</p>
                </div>
                <span className="num font-bold">{kg(c.inspection?.weighed_qty_kg ?? c.declared_qty_kg)}</span>
                <Status s={c.status} />
              </li>
            ))}
          </ul>
        </Card>
      </div>

      <Card title="Activity log" className="mt-4">
        <ul className="grid gap-1">
          {o?.recent_activity.map((a) => (
            <li key={a.id} className="flex flex-wrap items-center gap-2 text-[13px]">
              <span className="num w-28 shrink-0 text-ink-3">{dt(a.created_at)}</span>
              <Badge tone={(VIA[a.via] || VIA.ui)[0]}>{(VIA[a.via] || VIA.ui)[1]}</Badge>
              <span className="font-semibold">{a.actor}</span>
              <span className="text-ink-2">{a.action.replace('.', ' · ')}</span>
              {a.details?.qty_kg && <span className="text-ink-3">{a.details.qty_kg} kg</span>}
            </li>
          ))}
        </ul>
      </Card>
    </div>
  )
}
