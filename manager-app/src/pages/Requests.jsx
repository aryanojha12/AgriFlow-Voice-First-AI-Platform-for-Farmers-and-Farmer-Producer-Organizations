import { useEffect, useState } from 'react'
import { Send } from 'lucide-react'
import { api, dmy, dt, inr, useAction, useApp, useFetch } from '../lib/app.js'
import { Badge, Button, Card, Field, PageHeader, Status, Table, Tabs, inputCls } from '../components/ui.jsx'

export default function Requests() {
  const { tick } = useApp()
  const [tab, setTab] = useState('inputs')
  const { data: sum } = useFetch(`/requests/summary?t=${tick}`, 5000)
  return (
    <div>
      <PageHeader title="Farmer requests" sub="Inputs, machinery, crop problems and messages from the Farmer App. Every decision notifies the farmer." />
      <Tabs value={tab} onChange={setTab} tabs={[['inputs', 'Input orders', sum?.inputs_requested], ['machinery', 'Machinery', sum?.bookings_requested],
        ['issues', 'Crop problems', sum?.issues_open], ['messages', 'Messages', sum?.messages_open], ['announce', 'Announcements']]} />
      {tab === 'inputs' && <Inputs />}
      {tab === 'machinery' && <Machinery />}
      {tab === 'issues' && <Issues />}
      {tab === 'messages' && <Messages />}
      {tab === 'announce' && <Announce />}
    </div>
  )
}

const NEXT_INPUT = { requested: [['approved', 'Approve'], ['rejected', 'Reject']], approved: [['ready', 'Mark ready']], ready: [['delivered', 'Delivered']] }
function Inputs() {
  const { tick } = useApp()
  const act = useAction()
  const { data } = useFetch(`/input-orders?t=${tick}`, 6000)
  return (
    <div className="grid gap-4 xl:grid-cols-3">
      <Card pad={false} title="Orders" className="xl:col-span-2">
        <Table rows={data?.orders} cols={[
          { key: 'code', label: 'Order', render: (r) => <span className="font-semibold">{r.code}</span> },
          { key: 'f', label: 'Farmer', render: (r) => `${r.farmer_name} · ${r.village}` },
          { key: 'p', label: 'Item', render: (r) => `${r.quantity} × ${r.product}` },
          { key: 'a', label: 'Amount', right: true, render: (r) => inr(r.amount) },
          { key: 'd', label: 'Placed', render: (r) => dmy(r.created_at.slice(0, 10)) },
          { key: 's', label: 'Status', render: (r) => <Status s={r.status} /> },
          { key: 'x', label: '', render: (r) => <div className="flex gap-1">{(NEXT_INPUT[r.status] || []).map(([s, l]) => (
            <Button key={s} size="sm" variant={s === 'rejected' ? 'danger' : 'subtle'} onClick={() => act(() => api.post(`/input-orders/${r.id}/status`, { status: s }), `${r.code}: ${s}`)}>{l}</Button>))}</div> },
        ]} />
      </Card>
      <Card pad={false} title="Store stock">
        <Table rows={data?.products} cols={[
          { key: 'name', label: 'Product' }, { key: 'price', label: 'Price', right: true, render: (r) => `₹${r.price}/${r.unit}` },
          { key: 'stock', label: 'Stock', right: true, render: (r) => (r.stock > 0 ? r.stock : <Badge tone="bad">out</Badge>) },
        ]} />
      </Card>
    </div>
  )
}

const NEXT_BOOK = { requested: [['confirmed', 'Confirm'], ['rejected', 'Reject']], confirmed: [['completed', 'Completed'], ['cancelled', 'Cancel']] }
function Machinery() {
  const { tick } = useApp()
  const act = useAction()
  const { data } = useFetch(`/machinery-bookings?t=${tick}`, 6000)
  return (
    <Card pad={false}>
      <Table rows={data?.bookings} cols={[
        { key: 'code', label: 'Booking', render: (r) => <span className="font-semibold">{r.code}</span> },
        { key: 'f', label: 'Farmer', render: (r) => `${r.farmer_name} · ${r.village}` },
        { key: 'e', label: 'Equipment', render: (r) => r.equipment },
        { key: 'd', label: 'Date', render: (r) => dmy(r.booking_date) },
        { key: 'u', label: 'Duration', right: true, render: (r) => `${r.duration} ${r.rate_unit}` },
        { key: 'c', label: 'Est. cost', right: true, render: (r) => inr(r.estimated_cost) },
        { key: 's', label: 'Status', render: (r) => <Status s={r.status} /> },
        { key: 'x', label: '', render: (r) => <div className="flex gap-1">{(NEXT_BOOK[r.status] || []).map(([s, l]) => (
          <Button key={s} size="sm" variant={['rejected', 'cancelled'].includes(s) ? 'danger' : 'subtle'} onClick={() => act(() => api.post(`/machinery-bookings/${r.id}/status`, { status: s }), `${r.code}: ${s}`)}>{l}</Button>))}</div> },
      ]} />
    </Card>
  )
}

function ReplyBox({ onSend, placeholder }) {
  const [text, setText] = useState('')
  return (
    <div className="flex gap-2">
      <input className={inputCls} value={text} onChange={(e) => setText(e.target.value)} placeholder={placeholder} />
      <Button disabled={text.trim().length < 2} onClick={async () => { if (await onSend(text)) setText('') }}><Send size={15} />Send</Button>
    </div>
  )
}

function Issues() {
  const { tick } = useApp()
  const act = useAction()
  const { data } = useFetch(`/issues?t=${tick}`, 6000)
  return (
    <div className="grid gap-3 xl:grid-cols-2">
      {data?.map((i) => (
        <Card key={i.id} className="grid gap-2">
          <div className="flex items-start justify-between gap-2">
            <div><p className="font-bold">{i.code} · {i.farmer_name} <span className="font-normal text-ink-3">({i.village})</span></p>
              <p className="text-[12.5px] text-ink-3">{dt(i.created_at)} · {i.crop || 'no crop'} {i.source === 'voice' && '· by voice'}</p></div>
            <Status s={i.status} />
          </div>
          <p className="text-ink">{i.description}</p>
          {i.photo && <img src={i.photo} alt={`Photo from ${i.farmer_name}`} className="max-h-56 rounded-xl object-cover" />}
          {i.response ? <p className="rounded-xl bg-forest-50 p-3 text-[13.5px]"><b>{i.responded_by}:</b> {i.response}</p>
            : <ReplyBox placeholder="Advice for the farmer…" onSend={(t) => act(() => api.post(`/issues/${i.id}/respond`, { text: t }), 'Reply sent to farmer')} />}
        </Card>
      ))}
    </div>
  )
}

function Messages() {
  const { tick } = useApp()
  const act = useAction()
  const { data } = useFetch(`/messages?t=${tick}`, 6000)
  return (
    <div className="grid gap-3 xl:grid-cols-2">
      {data?.map((m) => (
        <Card key={m.id} className="grid gap-2">
          <div className="flex items-start justify-between gap-2">
            <div><p className="font-bold">{m.subject}</p><p className="text-[12.5px] text-ink-3">{m.farmer_name} · {m.village} · {m.phone} · {dt(m.created_at)}</p></div>
            <Status s={m.status} />
          </div>
          <p>{m.body}</p>
          {m.reply ? <p className="rounded-xl bg-forest-50 p-3 text-[13.5px]"><b>{m.replied_by}:</b> {m.reply}</p>
            : <ReplyBox placeholder="Reply…" onSend={(t) => act(() => api.post(`/messages/${m.id}/reply`, { text: t }), 'Reply sent')} />}
        </Card>
      ))}
    </div>
  )
}

function Announce() {
  const { tick, crops } = useApp()
  const act = useAction()
  const { data } = useFetch(`/announcements?t=${tick}`, 15000)
  const [villages, setVillages] = useState([])
  useEffect(() => { api.get('/villages').then(setVillages).catch(() => {}) }, [])
  const [f, setF] = useState({ kind: 'announcement', title: '', title_hi: '', body: '', body_hi: '', village: '', event_date: '', location: '', crop_id: '' })
  return (
    <div className="grid gap-4 xl:grid-cols-3">
      <Card title="New announcement">
        <div className="grid gap-3">
          <Field label="Type"><select className={inputCls} value={f.kind} onChange={(e) => setF({ ...f, kind: e.target.value })}>
            {[['announcement', 'Announcement'], ['meeting', 'Meeting'], ['opportunity', 'Selling opportunity'], ['buyer_update', 'Buyer update'], ['advisory', 'Crop advisory']].map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></Field>
          <Field label="Title (English)"><input className={inputCls} value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></Field>
          <Field label="Title (हिंदी)"><input className={inputCls} value={f.title_hi} onChange={(e) => setF({ ...f, title_hi: e.target.value })} /></Field>
          <Field label="Details"><textarea className={`${inputCls} h-20 py-2`} value={f.body} onChange={(e) => setF({ ...f, body: e.target.value })} /></Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Village"><select className={inputCls} value={f.village} onChange={(e) => setF({ ...f, village: e.target.value })}><option value="">All villages</option>{villages?.map((v) => <option key={v}>{v}</option>)}</select></Field>
            <Field label="Crop"><select className={inputCls} value={f.crop_id} onChange={(e) => setF({ ...f, crop_id: e.target.value })}><option value="">—</option>{crops?.map((c) => <option key={c.id} value={c.id}>{c.name_en}</option>)}</select></Field>
          </div>
          {f.kind === 'meeting' && <div className="grid grid-cols-2 gap-3">
            <Field label="Date"><input type="date" className={inputCls} value={f.event_date} onChange={(e) => setF({ ...f, event_date: e.target.value })} /></Field>
            <Field label="Place"><input className={inputCls} value={f.location} onChange={(e) => setF({ ...f, location: e.target.value })} /></Field></div>}
          <Button disabled={f.title.trim().length < 3} onClick={() => act(() => api.post('/announcements', { ...f, village: f.village || null, event_date: f.event_date || null, crop_id: f.crop_id ? +f.crop_id : null }),
            'Published; farmers notified').then((r) => r && setF({ ...f, title: '', title_hi: '', body: '' }))}>Publish to farmers</Button>
        </div>
      </Card>
      <Card pad={false} title="Published" className="xl:col-span-2">
        <Table rows={data} cols={[
          { key: 'kind', label: 'Type', render: (r) => <Badge tone={{ meeting: 'info', opportunity: 'good', advisory: 'warn' }[r.kind] || 'muted'}>{r.kind.replace('_', ' ')}</Badge> },
          { key: 'title', label: 'Title', render: (r) => <div><p className="font-semibold">{r.title}</p><p className="text-[12px] text-ink-3">{r.title_hi}</p></div> },
          { key: 'v', label: 'Audience', render: (r) => r.village || 'All villages' },
          { key: 'd', label: 'Event', render: (r) => (r.event_date ? dmy(r.event_date) : '—') },
          { key: 'c', label: 'Posted', render: (r) => dmy(r.created_at.slice(0, 10)) },
        ]} />
      </Card>
    </div>
  )
}
