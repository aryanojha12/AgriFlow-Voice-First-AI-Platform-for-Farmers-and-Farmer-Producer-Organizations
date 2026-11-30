import { useState } from 'react'
import { ShieldCheck } from 'lucide-react'
import { api, dmy, inr, kg, useAction, useApp, useFetch } from '../lib/app.js'
import { Badge, Button, Card, PageHeader, Stat, Status, Table, Tabs } from '../components/ui.jsx'

export default function Payments() {
  const { tick } = useApp()
  const act = useAction()
  const [tab, setTab] = useState('pending')
  const { data } = useFetch(`/payments?t=${tick}`, 5000)
  const sum = (s) => (data || []).filter((p) => p.status === s).reduce((a, p) => a + p.amount, 0)
  const cnt = (s) => (data || []).filter((p) => p.status === s).length
  const rows = (data || []).filter((p) => tab === 'all' || p.status === tab)
  return (
    <div>
      <PageHeader title="Farmer payments" sub="Created automatically when a collection is accepted. Approve, then release. Transfers are simulated in this prototype." />
      <div className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Awaiting approval" value={inr(sum('pending'))} sub={`${cnt('pending')} payment(s)`} tone={cnt('pending') ? 'warn' : 'default'} />
        <Stat label="Approved, to release" value={inr(sum('approved'))} sub={`${cnt('approved')} payment(s)`} />
        <Stat label="Paid" value={inr(sum('paid'))} sub={`${cnt('paid')} payment(s)`} />
        <Stat label="Total value" value={inr((data || []).reduce((a, p) => a + p.amount, 0))} />
      </div>
      <Tabs value={tab} onChange={setTab} tabs={[['pending', 'Awaiting approval', cnt('pending')], ['approved', 'To release', cnt('approved')], ['paid', 'Paid'], ['all', 'All']]} />
      <Card pad={false}>
        <Table rows={data ? rows : null} empty="No payments in this view" cols={[
          { key: 'code', label: 'Payment', render: (r) => <span className="font-semibold">{r.code}</span> },
          { key: 'farmer', label: 'Farmer', render: (r) => r.farmer_name },
          { key: 'col', label: 'Collection', render: (r) => `${r.collection_code} · ${r.crop}` },
          { key: 'q', label: 'Qty × rate', right: true, render: (r) => `${kg(r.quantity_kg)} × ₹${r.rate_per_kg}` },
          { key: 'a', label: 'Amount', right: true, render: (r) => <b>{inr(r.amount)}</b> },
          { key: 'd', label: 'Created', render: (r) => dmy(r.created_at.slice(0, 10)) },
          { key: 's', label: 'Status', render: (r) => <Status s={r.status} /> },
          { key: 'ref', label: 'Reference', render: (r) => (r.reference ? <Badge>{r.reference}</Badge> : r.approved_by ? <span className="text-[12px] text-ink-3">by {r.approved_by}</span> : '') },
          { key: 'x', label: '', render: (r) => r.status === 'pending'
            ? <Button size="sm" onClick={() => act(() => api.post(`/payments/${r.id}/approve`), `${r.code} approved`)}><ShieldCheck size={14} />Approve</Button>
            : r.status === 'approved' ? <Button size="sm" variant="accent" onClick={() => act(() => api.post(`/payments/${r.id}/pay`), (x) => `${x.code} released (${x.reference}), farmer notified`)}>Release (demo)</Button> : null },
        ]} />
      </Card>
    </div>
  )
}
