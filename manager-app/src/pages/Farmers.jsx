import { useMemo, useState } from 'react'
import { Plus, Search } from 'lucide-react'
import { api, dmy, inr, kg, useAction, useApp, useFetch } from '../lib/app.js'
import { Badge, Button, Card, Demo, Drawer, Field, PageHeader, Stat, Status, Table, inputCls } from '../components/ui.jsx'

export default function Farmers() {
  const { tick, crops } = useApp()
  const act = useAction()
  const { data } = useFetch(`/farmers?t=${tick}`, 15000)
  const [q, setQ] = useState('')
  const [village, setVillage] = useState('')
  const [open, setOpen] = useState(null)
  const [adding, setAdding] = useState(false)
  const [f, setF] = useState({ name: '', phone: '', village: '', land_acres: '', primary_crops: [] })
  const villages = [...new Set((data || []).map((x) => x.village))].sort()
  const rows = useMemo(() => (data || []).filter((x) => (!village || x.village === village) && (!q || `${x.name} ${x.code} ${x.phone}`.toLowerCase().includes(q.toLowerCase()))), [data, q, village])
  const { data: detail } = useFetch(open ? `/farmers/${open}?t=${tick}` : null, 0)
  return (
    <div>
      <PageHeader title="Farmers" sub="FPO members, their deliveries and dues">
        <Button onClick={() => setAdding(true)}><Plus size={16} />Add farmer</Button>
      </PageHeader>
      <div className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Members" value={data?.length ?? '—'} sub={`${villages.length} villages`} />
        <Stat label="Accepted produce" value={data ? kg(data.reduce((a, x) => a + x.accepted_kg, 0)) : '—'} sub="all members" />
        <Stat label="Dues to farmers" value={data ? inr(data.reduce((a, x) => a + x.pending_amount, 0)) : '—'} sub="pending + approved" />
        <Stat label="Land under members" value={data ? `${data.reduce((a, x) => a + x.land_acres, 0).toFixed(1)} ac` : '—'} />
      </div>
      <Card pad={false}>
        <div className="flex flex-wrap gap-2 border-b border-line p-4">
          <div className="relative min-w-56 flex-1"><Search size={16} className="absolute left-3 top-3 text-ink-3" />
            <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search name, member ID, phone" className={`${inputCls} pl-9`} /></div>
          <select value={village} onChange={(e) => setVillage(e.target.value)} className={`${inputCls} w-auto!`} aria-label="Village"><option value="">All villages</option>{villages.map((v) => <option key={v}>{v}</option>)}</select>
        </div>
        <Table rows={data ? rows : null} onRow={(r) => setOpen(r.id)} cols={[
          { key: 'code', label: 'ID', render: (r) => <span className="font-semibold">{r.code}</span> },
          { key: 'name', label: 'Name', render: (r) => <div><p className="font-semibold">{r.name} {!r.is_demo && <Badge tone="info">new</Badge>}</p><p className="text-[12px] text-ink-3">{r.name_hi}</p></div> },
          { key: 'village', label: 'Village' }, { key: 'phone', label: 'Phone' },
          { key: 'land', label: 'Land', right: true, render: (r) => `${r.land_acres} ac` },
          { key: 'crops', label: 'Crops', render: (r) => r.primary_crops.join(', ') },
          { key: 'n', label: 'Deliveries', right: true, render: (r) => r.total_collections },
          { key: 'kg', label: 'Accepted', right: true, render: (r) => kg(r.accepted_kg) },
          { key: 'due', label: 'Due', right: true, render: (r) => (r.pending_amount ? <b>{inr(r.pending_amount)}</b> : '—') },
          { key: 'last', label: 'Last', render: (r) => dmy(r.last_collection) },
        ]} />
      </Card>
      <Drawer open={!!open} onClose={() => setOpen(null)} title={detail?.farmer.name || 'Farmer'} width="max-w-2xl">
        {detail && (
          <div className="grid gap-4">
            <div className="flex flex-wrap gap-2 text-[13px]">
              <Badge>{detail.farmer.code}</Badge><Badge>{detail.farmer.village}</Badge><Badge>{detail.farmer.phone}</Badge>
              <Badge>{detail.farmer.land_acres} acres</Badge><Badge>Bank {detail.farmer.bank_account_masked || '—'}</Badge>{detail.farmer.is_demo && <Demo />}
            </div>
            <Card pad={false} title="Collections"><Table rows={detail.collections} cols={[
              { key: 'code', label: 'Code' }, { key: 'crop', label: 'Crop' }, { key: 'collection_date', label: 'Date', render: (r) => dmy(r.collection_date) },
              { key: 'q', label: 'Kg', right: true, render: (r) => kg(r.inspection?.weighed_qty_kg ?? r.declared_qty_kg) },
              { key: 'g', label: 'Grade', render: (r) => r.inspection?.grade || '—' }, { key: 's', label: 'Status', render: (r) => <Status s={r.status} /> }]} /></Card>
            <Card pad={false} title="Payments"><Table rows={detail.payments} cols={[
              { key: 'code', label: 'Code' }, { key: 'collection_code', label: 'Collection' }, { key: 'a', label: 'Amount', right: true, render: (r) => inr(r.amount) },
              { key: 's', label: 'Status', render: (r) => <Status s={r.status} /> }, { key: 'reference', label: 'Ref' }]} /></Card>
          </div>
        )}
      </Drawer>
      <Drawer open={adding} onClose={() => setAdding(false)} title="Add farmer">
        <div className="grid gap-3">
          <Field label="Name"><input className={inputCls} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
          <Field label="Mobile (10 digits)"><input className={inputCls} value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value.replace(/\D/g, '') })} maxLength={10} /></Field>
          <Field label="Village"><input className={inputCls} list="vlist" value={f.village} onChange={(e) => setF({ ...f, village: e.target.value })} /><datalist id="vlist">{villages.map((v) => <option key={v} value={v} />)}</datalist></Field>
          <Field label="Land (acres)"><input className={inputCls} value={f.land_acres} onChange={(e) => setF({ ...f, land_acres: e.target.value })} /></Field>
          <div className="flex flex-wrap gap-2">{crops?.map((c) => (
            <button key={c.code} onClick={() => setF({ ...f, primary_crops: f.primary_crops.includes(c.code) ? f.primary_crops.filter((x) => x !== c.code) : [...f.primary_crops, c.code] })}
              className={`h-8 rounded-full px-3 text-[13px] font-bold ring-1 ${f.primary_crops.includes(c.code) ? 'bg-forest-800 text-white ring-forest-800' : 'ring-line'}`}>{c.name_en}</button>))}</div>
          <Button disabled={!f.name || f.phone.length !== 10 || !f.village}
            onClick={() => act(() => api.post('/farmers', { ...f, land_acres: parseFloat(f.land_acres) || 0 }), (r) => `${r.name} added as ${r.code}`).then((r) => r && setAdding(false))}>Save farmer</Button>
          <p className="text-[12.5px] text-ink-3">Farmers can also self-register in the Farmer App with phone + OTP.</p>
        </div>
      </Drawer>
    </div>
  )
}
