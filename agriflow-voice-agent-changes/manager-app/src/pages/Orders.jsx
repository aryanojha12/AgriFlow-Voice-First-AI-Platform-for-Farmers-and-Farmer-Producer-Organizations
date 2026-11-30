import { useState } from 'react'
import { Plus } from 'lucide-react'
import { api, dmy, inr, kg, useAction, useApp, useFetch } from '../lib/app.js'
import { Badge, Button, Card, Drawer, Field, PageHeader, Status, Table, Tabs, inputCls } from '../components/ui.jsx'

export default function Orders() {
  const { tick, crops, go } = useApp()
  const act = useAction()
  const [tab, setTab] = useState('orders')
  const { data: orders } = useFetch(`/orders?t=${tick}`, 8000)
  const { data: buyers } = useFetch(`/buyers?t=${tick}`, 15000)
  const [adding, setAdding] = useState(null)
  const [o, setO] = useState({ buyer_id: '', crop_id: '', min_grade: 'B', quantity_kg: '', price_per_kg: '', required_by: '', delivery_location: '' })
  const [b, setB] = useState({ name: '', buyer_type: 'processor', location: '', contact_person: '', phone: '' })
  const open = orders?.filter((x) => ['pending', 'partially_allocated'].includes(x.status)).length
  return (
    <div>
      <PageHeader title="Buyers & orders" sub="Who wants what, by when, and at what quality">
        <Button variant="accent" onClick={() => go('dispatch')}>Match stock to orders →</Button>
        <Button onClick={() => setAdding(tab === 'orders' ? 'order' : 'buyer')}><Plus size={16} />{tab === 'orders' ? 'New order' : 'New buyer'}</Button>
      </PageHeader>
      <Tabs value={tab} onChange={setTab} tabs={[['orders', 'Buyer orders', open], ['buyers', 'Buyers']]} />
      {tab === 'orders' ? (
        <Card pad={false}>
          <Table rows={orders} cols={[
            { key: 'code', label: 'Order', render: (r) => <span className="font-semibold">{r.code}</span> },
            { key: 'buyer', label: 'Buyer' }, { key: 'crop', label: 'Crop' },
            { key: 'g', label: 'Min grade', render: (r) => <Badge tone="dark">≥ {r.min_grade}</Badge> },
            { key: 'q', label: 'Qty', right: true, render: (r) => kg(r.quantity_kg) },
            { key: 'al', label: 'Allocated', right: true, render: (r) => kg(r.allocated_kg) },
            { key: 'rem', label: 'Still needed', right: true, render: (r) => <b>{kg(r.remaining_kg)}</b> },
            { key: 'p', label: 'Price', right: true, render: (r) => `₹${r.price_per_kg}/kg` },
            { key: 'v', label: 'Value', right: true, render: (r) => inr(r.quantity_kg * r.price_per_kg) },
            { key: 'by', label: 'Required by', render: (r) => dmy(r.required_by) },
            { key: 's', label: 'Status', render: (r) => <Status s={r.status} /> },
            { key: 'x', label: '', render: (r) => r.status === 'pending' && r.allocated_kg === 0 ? <Button size="sm" variant="danger" onClick={() => act(() => api.post(`/orders/${r.id}/cancel`), 'Order cancelled')}>Cancel</Button> : null },
          ]} />
        </Card>
      ) : (
        <Card pad={false}>
          <Table rows={buyers} cols={[
            { key: 'name', label: 'Buyer', render: (r) => <span className="font-semibold">{r.name}</span> },
            { key: 'buyer_type', label: 'Type' }, { key: 'location', label: 'Location' },
            { key: 'c', label: 'Contact', render: (r) => `${r.contact_person} · ${r.phone}` },
            { key: 'rating', label: 'Rating', right: true, render: (r) => `${r.rating} / 5` },
            { key: 'o', label: 'Open / total', right: true, render: (r) => `${r.open_orders} / ${r.orders}` },
            { key: 'v', label: 'Order value', right: true, render: (r) => inr(r.total_value) },
          ]} />
        </Card>
      )}
      <Drawer open={adding === 'order'} onClose={() => setAdding(null)} title="New buyer order">
        <div className="grid gap-3">
          <Field label="Buyer"><select className={inputCls} value={o.buyer_id} onChange={(e) => setO({ ...o, buyer_id: +e.target.value })}><option value="">Select…</option>{buyers?.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}</select></Field>
          <Field label="Crop"><select className={inputCls} value={o.crop_id} onChange={(e) => setO({ ...o, crop_id: +e.target.value })}><option value="">Select…</option>{crops?.map((x) => <option key={x.id} value={x.id}>{x.name_en}</option>)}</select></Field>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <Field label="Min grade"><select className={inputCls} value={o.min_grade} onChange={(e) => setO({ ...o, min_grade: e.target.value })}><option>A</option><option>B</option><option>C</option></select></Field>
            <Field label="Quantity (kg)"><input className={inputCls} value={o.quantity_kg} onChange={(e) => setO({ ...o, quantity_kg: e.target.value })} /></Field>
            <Field label="Price ₹/kg"><input className={inputCls} value={o.price_per_kg} onChange={(e) => setO({ ...o, price_per_kg: e.target.value })} /></Field>
          </div>
          <Field label="Required by"><input type="date" className={inputCls} value={o.required_by} onChange={(e) => setO({ ...o, required_by: e.target.value })} /></Field>
          <Field label="Delivery location"><input className={inputCls} value={o.delivery_location} onChange={(e) => setO({ ...o, delivery_location: e.target.value })} /></Field>
          <Button disabled={!o.buyer_id || !o.crop_id || !(+o.quantity_kg > 0) || !(+o.price_per_kg > 0) || !o.required_by || !o.delivery_location}
            onClick={() => act(() => api.post('/orders', { ...o, quantity_kg: +o.quantity_kg, price_per_kg: +o.price_per_kg }), (r) => `${r.code} created`).then((r) => r && setAdding(null))}>Create order</Button>
        </div>
      </Drawer>
      <Drawer open={adding === 'buyer'} onClose={() => setAdding(null)} title="New buyer">
        <div className="grid gap-3">
          <Field label="Name"><input className={inputCls} value={b.name} onChange={(e) => setB({ ...b, name: e.target.value })} /></Field>
          <Field label="Type"><select className={inputCls} value={b.buyer_type} onChange={(e) => setB({ ...b, buyer_type: e.target.value })}>{['processor', 'trader', 'retailer', 'exporter'].map((x) => <option key={x}>{x}</option>)}</select></Field>
          <Field label="Location"><input className={inputCls} value={b.location} onChange={(e) => setB({ ...b, location: e.target.value })} /></Field>
          <Field label="Contact person"><input className={inputCls} value={b.contact_person} onChange={(e) => setB({ ...b, contact_person: e.target.value })} /></Field>
          <Field label="Phone"><input className={inputCls} value={b.phone} maxLength={10} onChange={(e) => setB({ ...b, phone: e.target.value.replace(/\D/g, '') })} /></Field>
          <Button disabled={!b.name || !b.location || !b.contact_person || b.phone.length !== 10}
            onClick={() => act(() => api.post('/buyers', b), 'Buyer added').then((r) => r && setAdding(null))}>Save buyer</Button>
        </div>
      </Drawer>
    </div>
  )
}
