// Interface pieces of the voice agent: microphone, waveform, confirmation, results and the dock
// that keeps the agent available on every page. State lives in lib/voice.js.
import { useEffect, useRef, useState } from 'react'
import { AlertTriangle, ArrowUpRight, Check, CheckCircle2, ChevronDown, ChevronUp, CircleAlert, Download, Keyboard, Loader2, Mic, Printer, RotateCcw, ShieldCheck, Square, Volume2, VolumeX, X, XCircle } from 'lucide-react'
import { LANGUAGES, canListen, downloadCsv, say } from '../lib/voice.js'
import { useApp, useFetch } from '../lib/app.js'
import { Button, inputCls } from './ui.jsx'
import { ProposalCard } from '../pages/Dispatch.jsx'

const tr = (lang, en, hi, hg) => ({ en, hi, hinglish: hg }[lang] || en)
export const PAGE_LABEL = {
  overview: 'Overview', voice: 'Voice desk', collections: 'Collections & quality', farmers: 'Farmers', inventory: 'Inventory',
  orders: 'Buyers & orders', dispatch: 'Matching & dispatch', payments: 'Payments', requests: 'Farmer requests', reports: 'Daily report',
}
export const phase = (agent) => (agent.result?.pending_action && ['idle', 'success', 'error'].includes(agent.status) && !agent.problem ? 'confirm' : agent.status)

const MIC = {
  idle: 'bg-forest-800 hover:bg-forest-900', success: 'bg-forest-800 hover:bg-forest-900', confirm: 'bg-wheat-500 hover:bg-wheat-400',
  listening: 'bg-clay-600 mic-ring', processing: 'bg-ink-3', speaking: 'bg-forest-700 hover:bg-forest-800', error: 'bg-forest-800 hover:bg-forest-900',
}
export function MicButton({ agent, size = 'lg' }) {
  const s = phase(agent)
  const big = size === 'lg'
  const Icon = s === 'listening' ? Square : s === 'processing' ? Loader2 : Mic
  const label = s === 'listening' ? tr(agent.lang, 'Stop and send', 'रोकें और भेजें', 'Rokein aur bhejein') : tr(agent.lang, 'Start speaking', 'बोलना शुरू करें', 'Bolna shuru karein')
  return (
    <button type="button" onClick={agent.toggleMic} disabled={s === 'processing'} aria-label={label} title={`${label} (Space)`} data-testid="mic"
      className={`relative grid shrink-0 place-items-center rounded-full text-white shadow-lg transition ${MIC[s]} ${big ? 'h-28 w-28 ring-8 ring-forest-50' : 'h-12 w-12'}`}>
      <Icon size={big ? (s === 'listening' ? 34 : 44) : (s === 'listening' ? 16 : 22)} className={`relative ${s === 'processing' ? 'animate-spin' : ''}`} fill={s === 'listening' ? 'currentColor' : 'none'} />
    </button>
  )
}

const BAR = { listening: '#a8432a', speaking: '#27694a', processing: '#c98a14' }
export function Waveform({ mode, className = 'h-14' }) {
  const ref = useRef(null)
  useEffect(() => {
    const canvas = ref.current
    const g = canvas.getContext('2d')
    const moving = mode in BAR && !window.matchMedia('(prefers-reduced-motion: reduce)').matches
    let frame; let stream; let audio; let analyser; let data; let alive = true
    // Real microphone levels where possible. Phones may allow only one microphone user, so speech
    // recognition keeps it there and an activity animation is shown instead.
    if (mode === 'listening' && navigator.mediaDevices?.getUserMedia && !/Android|iPhone|iPad|iPod/i.test(navigator.userAgent)) {
      navigator.mediaDevices.getUserMedia({ audio: true }).then((s) => {
        if (!alive) { s.getTracks().forEach((t) => t.stop()); return }
        stream = s
        audio = new (window.AudioContext || window.webkitAudioContext)()
        audio.resume?.()
        analyser = audio.createAnalyser()
        analyser.fftSize = 256
        audio.createMediaStreamSource(s).connect(analyser)
        data = new Uint8Array(analyser.frequencyBinCount)
      }).catch(() => { /* animation fallback */ })
    }
    const draw = (t = 0) => {
      const w = canvas.clientWidth; const h = canvas.clientHeight; const dpr = window.devicePixelRatio || 1
      if (canvas.width !== Math.round(w * dpr)) { canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr) }
      g.setTransform(dpr, 0, 0, dpr, 0, 0)
      g.clearRect(0, 0, w, h)
      g.fillStyle = BAR[mode] || '#c9d2cb'
      const bars = Math.max(20, Math.floor(w / 8))
      analyser?.getByteFrequencyData(data)
      for (let i = 0; i < bars; i++) {
        const centre = 1 - Math.abs(i - bars / 2) / (bars / 2)
        let level = 0.05
        if (analyser) level = data[Math.floor((1 - centre) * data.length * 0.6)] / 255
        else if (mode === 'processing') level = 0.08 + 0.3 * Math.max(0, Math.sin(t / 180 - i * 0.28))
        else if (mode in BAR) level = centre * (0.2 + 0.75 * Math.abs(Math.sin(t / 190 + i * 0.55) * Math.sin(t / 430 + i * 0.21)))
        const bh = Math.max(3, level * h)
        g.fillRect((i * w) / bars + 2, (h - bh) / 2, Math.max(2, w / bars - 4), bh)
      }
      if (moving) frame = requestAnimationFrame(draw)
    }
    draw()
    return () => {
      alive = false
      cancelAnimationFrame(frame)
      stream?.getTracks().forEach((t) => t.stop())
      audio?.close()
    }
  }, [mode])
  return <canvas ref={ref} className={`w-full ${className}`} aria-hidden="true" />
}

const STATE_STYLE = {
  idle: 'text-ink-2', listening: 'text-clay-600', processing: 'text-[#8a5d06]', speaking: 'text-forest-700',
  success: 'text-forest-700', error: 'text-clay-600', confirm: 'text-[#8a5d06]',
}
export function StatusLine({ agent, className = '' }) {
  const s = phase(agent)
  const Icon = { success: CheckCircle2, error: CircleAlert, speaking: Volume2, confirm: ShieldCheck }[s]
  return (
    <p role="status" data-state={s} className={`flex items-center justify-center gap-1.5 font-semibold ${STATE_STYLE[s]} ${className}`}>
      {Icon && <Icon size={16} />}{say(s, agent.lang)}
    </p>
  )
}

export function LanguageSwitch({ agent }) {
  return (
    <div role="radiogroup" aria-label="Voice and reply language" className="inline-flex rounded-lg border border-line bg-card p-0.5">
      {LANGUAGES.map(([k, label]) => (
        <button key={k} role="radio" aria-checked={agent.lang === k} onClick={() => agent.setLang(k)}
          className={`h-8 rounded-md px-3 text-[13px] font-semibold ${agent.lang === k ? 'bg-forest-800 text-white' : 'text-ink-2 hover:bg-forest-50'}`}>{label}</button>
      ))}
    </div>
  )
}

export function SpeechControls({ agent }) {
  const active = agent.status === 'speaking' || agent.status === 'listening'
  return (
    <div className="flex flex-wrap items-center justify-center gap-2">
      {active && <Button size="sm" variant="danger" onClick={agent.interrupt}><Square size={13} fill="currentColor" />{tr(agent.lang, 'Stop', 'रोकें', 'Rokein')}</Button>}
      <Button size="sm" variant="ghost" onClick={agent.repeat} disabled={!agent.result?.speak}><RotateCcw size={14} />{tr(agent.lang, 'Repeat', 'दोबारा सुनें', 'Dobara suno')}</Button>
      <Button size="sm" variant="ghost" onClick={agent.toggleMuted} aria-pressed={agent.muted}>
        {agent.muted ? <VolumeX size={15} /> : <Volume2 size={15} />}{agent.muted ? tr(agent.lang, 'Voice off', 'आवाज़ बंद', 'Awaaz band') : tr(agent.lang, 'Voice on', 'आवाज़ चालू', 'Awaaz on')}
      </Button>
    </div>
  )
}

export function TypeBar({ agent }) {
  const [draft, setDraft] = useState('')
  const submit = (e) => { e.preventDefault(); if (draft.trim()) { agent.send(draft); setDraft('') } }
  return (
    <form onSubmit={submit} className="flex items-center gap-2">
      <div className="relative flex-1">
        <Keyboard size={16} className="absolute left-3 top-3 text-ink-3" />
        <input value={draft} onChange={(e) => setDraft(e.target.value)} maxLength={500} data-testid="type"
          placeholder={tr(agent.lang, 'Or type a command', 'या आदेश टाइप करें', 'Ya command type karein')} aria-label="Type a command" className={`${inputCls} pl-9`} />
      </div>
      <Button type="submit" variant="ghost" disabled={!draft.trim() || agent.status === 'processing'}>{tr(agent.lang, 'Send', 'भेजें', 'Bhejein')}</Button>
    </form>
  )
}

export function Alerts({ agent }) {
  return (
    <>
      {agent.problem && <p role="alert" className="flex items-start gap-2 rounded-lg border border-clay-100 bg-clay-100/50 px-3 py-2 text-[13.5px] text-clay-600"><CircleAlert size={16} className="mt-0.5 shrink-0" />{agent.problem}</p>}
      {agent.notice && <p className="flex items-start gap-2 rounded-lg bg-wheat-100 px-3 py-2 text-[13px] text-[#7a5300]"><AlertTriangle size={15} className="mt-0.5 shrink-0" />{agent.notice}</p>}
      {!canListen() && !agent.problem && <p className="rounded-lg bg-wheat-100 px-3 py-2 text-[13px] text-[#7a5300]">{say('unsupported', agent.lang)}</p>}
    </>
  )
}

export function ConfirmPanel({ agent }) {
  const pa = agent.result?.pending_action
  const panel = useRef(null)
  // a decision is waiting: make sure it is on screen
  useEffect(() => { panel.current?.scrollIntoView({ block: 'nearest', behavior: 'smooth' }) }, [pa?.id])
  if (!pa) return null
  const d = pa.display
  const lang = agent.result.language
  const busy = agent.status === 'processing'
  return (
    <section ref={panel} aria-label="Confirmation required" data-testid="confirm-panel" className="rounded-xl border-2 border-wheat-500 bg-card p-4 shadow-sm">
      <div className="flex flex-wrap items-center gap-2">
        <ShieldCheck size={20} className="text-wheat-500" />
        <h2 className="flex-1 text-base font-bold text-ink">{d.title}</h2>
        <span className="num rounded-md bg-wheat-100 px-2 py-1 text-sm font-bold text-[#7a5300]">{d.tag}</span>
      </div>
      <p className="mt-2 text-[14px] leading-relaxed text-ink-2">{d.effect}</p>
      <ul className="mt-2 max-h-40 divide-y divide-line overflow-y-auto rounded-lg border border-line text-[13px]">
        {d.lines.map((line, i) => <li key={`${line}-${i}`} className="num px-3 py-1.5">{line}</li>)}
      </ul>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <Button size="lg" onClick={agent.confirm} disabled={busy}><Check size={18} />{tr(lang, 'Confirm', 'पुष्टि करें', 'Confirm')}</Button>
        <Button size="lg" variant="danger" onClick={agent.cancel} disabled={busy}><X size={18} />{tr(lang, 'Cancel', 'रद्द करें', 'Cancel')}</Button>
        <p className="text-[13px] font-semibold text-ink-3">{tr(lang, 'or say “confirm” / “cancel”. Nothing changes until you confirm.', 'या “कन्फर्म” / “रद्द करो” बोलें। पुष्टि तक कुछ नहीं बदलेगा।', 'ya “confirm” / “cancel” bolein. Confirm tak kuch nahi badlega.')}</p>
      </div>
    </section>
  )
}

const TONE = { good: 'text-forest-700', warn: 'text-[#8a5d06]', bad: 'text-clay-600', info: 'text-river-700', default: 'text-ink' }
const EDGE = { good: 'border-l-forest-500', warn: 'border-l-wheat-500', bad: 'border-l-clay-600', info: 'border-l-river-700', default: 'border-l-line' }

function printReport(report) {
  const area = document.createElement('div')
  area.className = 'print-area'
  const add = (parent, tag, text) => { const el = document.createElement(tag); if (text !== undefined) el.textContent = text; parent.appendChild(el); return el }
  add(area, 'h1', report.title)
  const table = add(area, 'table')
  const head = add(table, 'tr')
  report.columns.forEach((c) => add(head, 'th', c))
  report.rows.forEach((r) => { const row = add(table, 'tr'); r.forEach((c) => add(row, 'td', c)) })
  document.body.appendChild(area)
  window.print()
  area.remove()
}

function Cards({ cards }) {
  const { tick } = useApp()
  const needsProposals = cards.some((c) => c.proposal_id)
  const { data: dispatches } = useFetch(needsProposals ? `/dispatches?status=proposed&t=${tick}` : null, 5000)
  const { data: vehicles } = useFetch(needsProposals ? `/vehicles?t=${tick}` : null, 8000)
  return (
    <ul className="grid gap-2 md:grid-cols-2">
      {cards.map((c, i) => {
        const proposal = c.proposal_id && dispatches?.find((d) => d.id === c.proposal_id)
        if (proposal) return <li key={c.title} className="md:col-span-2"><ProposalCard p={proposal} vehicles={vehicles || []} /></li>
        return (
          <li key={`${c.title}-${i}`} className={`rounded-lg border border-l-4 border-line bg-card p-3 ${EDGE[c.tone] || EDGE.default}`}>
            <p className="font-semibold">{c.title}</p>
            {c.subtitle && <p className="text-[12.5px] text-ink-2">{c.subtitle}</p>}
            {c.reasons && <details className="mt-1 text-[12.5px] text-ink-2"><summary className="cursor-pointer font-semibold text-forest-800">Reasoning</summary><ul className="list-disc pl-4">{c.reasons.map((x) => <li key={x}>{x}</li>)}</ul></details>}
          </li>
        )
      })}
    </ul>
  )
}

export function ResultView({ agent, compact = false }) {
  const { go } = useApp()
  const r = agent.result
  if (!r) return null
  const ex = r.execution
  const outcome = ex && (ex.ok ? 'good' : ex.succeeded.length ? 'warn' : 'bad')
  // inventory answers carry both a table and cards with the same facts: show the table only
  const showCards = r.cards?.length > 0 && !(r.table && !r.cards.some((c) => c.proposal_id || c.reasons))
  const lang = r.language
  return (
    <div className="grid gap-3" data-testid="result">
      {outcome && (
        <div data-testid="execution" data-outcome={outcome} className={`rounded-lg border px-3 py-2 text-[13.5px] ${{ good: 'border-forest-300 bg-forest-50 text-forest-800', warn: 'border-wheat-500 bg-wheat-100 text-[#7a5300]', bad: 'border-clay-600 bg-clay-100 text-clay-600' }[outcome]}`}>
          <p className="flex items-center gap-1.5 font-bold">
            {outcome === 'good' ? <CheckCircle2 size={16} /> : outcome === 'warn' ? <AlertTriangle size={16} /> : <XCircle size={16} />}
            {{ good: tr(lang, 'Executed', 'पूरा हुआ', 'Execute ho gaya'), warn: tr(lang, 'Partly executed', 'आंशिक हुआ', 'Partly execute hua'), bad: tr(lang, 'Failed: nothing changed', 'असफल: कुछ नहीं बदला', 'Fail: kuch nahi badla') }[outcome]}
          </p>
          <ul className="mt-1">
            {ex.succeeded.map((x, i) => <li key={`${x.ref}-${i}`} className="num flex items-center gap-1.5"><Check size={13} />{x.ref}{x.status ? ` · ${x.status.replaceAll('_', ' ')}` : ''}{x.note ? ` · ${x.note}` : ''}</li>)}
            {ex.failed.map((x, i) => <li key={`${x.ref}-${i}`} className="num flex items-center gap-1.5 text-clay-600"><X size={13} />{x.ref} · {x.error}</li>)}
          </ul>
        </div>
      )}
      <p data-testid="reply" className={`leading-relaxed text-ink ${compact ? 'text-[14px]' : 'text-[17px]'}`} lang={lang === 'hi' ? 'hi' : 'en'}>{r.reply}</p>
      {r.metrics?.length > 0 && (
        <dl className="grid grid-cols-2 gap-2 sm:grid-cols-[repeat(auto-fit,minmax(130px,1fr))]">
          {r.metrics.map((m, i) => (
            <div key={`${m.label}-${i}`} className="rounded-lg border border-line bg-paper px-3 py-2">
              <dt className="text-[12px] font-medium text-ink-3">{m.label}</dt>
              <dd className={`num text-lg font-bold ${TONE[m.tone] || TONE.default}`}>{m.value}</dd>
            </div>
          ))}
        </dl>
      )}
      {r.report && (
        <div className="flex flex-wrap items-center gap-2 rounded-lg border border-forest-300 bg-forest-50 px-3 py-2">
          <p className="min-w-0 flex-1 truncate font-semibold">{r.report.title} <span className="font-normal text-ink-3">· {r.report.rows.length} rows</span></p>
          <Button size="sm" onClick={() => downloadCsv(r.report)}><Download size={14} />CSV</Button>
          <Button size="sm" variant="ghost" onClick={() => printReport(r.report)}><Printer size={14} />Print</Button>
        </div>
      )}
      {r.table && (
        <div className="overflow-hidden rounded-lg border border-line">
          <p className="border-b border-line bg-paper px-3 py-1.5 text-[12.5px] font-semibold text-ink-2">{r.table.title}</p>
          <div className={`overflow-auto ${compact ? 'max-h-52' : 'max-h-96'}`}>
            <table className="w-full text-left text-[13px]">
              <thead className="sticky top-0 bg-card"><tr>{r.table.columns.map((c) => <th key={c} className="whitespace-nowrap border-b border-line px-3 py-2 text-[11.5px] font-semibold uppercase tracking-wide text-ink-3">{c}</th>)}</tr></thead>
              <tbody>{r.table.rows.map((row, i) => <tr key={`${row[0]}-${i}`} className="border-b border-line/70 last:border-0">{row.map((cell, j) => <td key={j} className="num whitespace-nowrap px-3 py-1.5">{cell}</td>)}</tr>)}</tbody>
            </table>
          </div>
        </div>
      )}
      {showCards && <Cards cards={r.cards} />}
      {(r.suggestions?.length > 0 || (r.view && r.view !== 'voice')) && (
        <div className="flex flex-wrap items-center gap-2">
          {r.view && r.view !== 'voice' && <button onClick={() => go(r.view)} className="flex h-8 items-center gap-1 rounded-md bg-forest-800 px-3 text-[13px] font-semibold text-white">{PAGE_LABEL[r.view]}<ArrowUpRight size={14} /></button>}
          {r.suggestions?.map((s) => <button key={s} onClick={() => agent.send(s)} className="min-h-8 rounded-md border border-line bg-card px-3 py-1 text-left text-[13px] font-medium text-forest-800 hover:bg-forest-50">{s}</button>)}
        </div>
      )}
      {r.tool_calls?.length > 0 && (
        <p className="text-[12px] text-ink-3">
          Live database · {r.tool_calls.map((t) => `${t.tool}${t.records ? ` (${t.records})` : ''}`).join(', ')} · understood by {r.interpreter === 'claude' ? 'Claude' : 'offline rules'}
        </p>
      )}
    </div>
  )
}

export function VoiceDock({ agent, page }) {
  const { go } = useApp()
  const r = agent.result
  const waiting = !!r?.pending_action
  const [open, setOpen] = useState(waiting)
  const seen = useRef(r)
  // stay out of the way on a newly opened page, unless a decision is waiting
  useEffect(() => { setOpen(waiting) }, [page]) // eslint-disable-line react-hooks/exhaustive-deps
  // bring up details when a NEW answer has something to review
  useEffect(() => {
    if (r === seen.current) return
    seen.current = r
    if (r?.navigate) setOpen(false)
    else if (r && (r.pending_action || r.table || r.cards?.length || r.execution)) setOpen(true)
  }, [r])
  const line = agent.status === 'listening' || agent.status === 'processing' ? agent.transcript : r?.reply
  return (
    <aside aria-label="Voice agent" className="fixed inset-x-2 bottom-2 z-30 flex max-h-[80vh] flex-col rounded-xl border border-line bg-card shadow-2xl sm:left-auto sm:right-4 sm:bottom-4 sm:w-[440px]">
      {open && (
        <div className="grid min-h-0 gap-3 overflow-y-auto border-b border-line p-3">
          <div className="flex flex-wrap items-center justify-between gap-2"><LanguageSwitch agent={agent} /><button onClick={() => go('voice')} className="text-[13px] font-semibold text-forest-700">Open voice desk</button></div>
          <ConfirmPanel agent={agent} />
          <ResultView agent={agent} compact />
          <SpeechControls agent={agent} />
          <TypeBar agent={agent} />
        </div>
      )}
      <div className="grid gap-2 p-3">
        <Alerts agent={agent} />
        <div className="flex items-center gap-3">
          <MicButton agent={agent} size="sm" />
          <div className="min-w-0 flex-1">
            <StatusLine agent={agent} className="!justify-start text-[13px]" />
            {agent.status === 'listening' ? <Waveform mode="listening" className="h-5" /> : null}
            {line && <p className="line-clamp-2 text-[12.5px] text-ink-2">{line}</p>}
          </div>
          {(agent.status === 'speaking') && <button onClick={agent.interrupt} aria-label="Stop speaking" className="grid h-9 w-9 place-items-center rounded-lg text-clay-600 hover:bg-clay-100"><Square size={15} fill="currentColor" /></button>}
          <button onClick={() => setOpen(!open)} aria-expanded={open} aria-label={open ? 'Hide details' : 'Show details'} className="grid h-9 w-9 place-items-center rounded-lg hover:bg-forest-50">{open ? <ChevronDown size={18} /> : <ChevronUp size={18} />}</button>
        </div>
      </div>
    </aside>
  )
}
