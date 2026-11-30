import { useEffect, useRef, useState } from 'react'
import { Bot, CheckCircle2, Mic, Send, Square, Volume2, X } from 'lucide-react'
import { recognitionSupported, speak, startRecognition, stopSpeaking } from '@shared/speech.js'
import { api, useApp } from '../lib/app.js'
import { EXAMPLES } from '../lib/i18n.js'
import { ScreenHeader } from '../components/ui.jsx'

export default function Assistant({ back }) {
  const { t, lang } = useApp()
  const [msgs, setMsgs] = useState([])
  const [draft, setDraft] = useState('')
  const [fromVoice, setFromVoice] = useState(false)
  const [listening, setListening] = useState(false)
  const [micError, setMicError] = useState(recognitionSupported() ? null : 'unsupported')
  const [context, setContext] = useState(null)
  const [busy, setBusy] = useState(false)
  const stopRef = useRef(null)
  const endRef = useRef(null)
  const inputRef = useRef(null)

  useEffect(() => { endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }) }, [msgs, busy])
  useEffect(() => () => { stopRef.current?.(); stopSpeaking() }, [])

  const listen = () => {
    if (listening) { stopRef.current?.(); return }
    stopSpeaking()
    setMicError(null)
    setDraft('')
    setListening(true)
    stopRef.current = startRecognition({
      lang,
      onInterim: (txt) => setDraft(txt),
      onFinal: (txt) => { setDraft(txt); setFromVoice(true) },
      onError: (err) => {
        setMicError(err === 'not-allowed' || err === 'service-not-allowed' ? 'denied' : err === 'unsupported' ? 'unsupported' : null)
        setListening(false)
      },
      onEnd: () => setListening(false),
    })
  }

  const push = (m) => setMsgs((xs) => [...xs, { id: Math.random(), ...m }])
  const say = (text, l) => speak(text, l || lang)

  const send = async (text = draft) => {
    const clean = text.trim()
    if (!clean || busy) return
    push({ role: 'user', text: clean, voice: fromVoice })
    setDraft(''); setFromVoice(false); setBusy(true)
    try {
      const r = await api.post('/ai/command', { text: clean, language: lang, source: fromVoice ? 'voice' : 'text', context })
      setContext(r.context || null)
      push({ role: 'bot', text: r.reply, resp: r, actionState: r.pending_action ? 'open' : null })
      say(r.speak, r.language)
    } catch (e) {
      push({ role: 'bot', text: `${t('offlineErr')} (${e.message})`, error: true })
    } finally {
      setBusy(false)
    }
  }

  const decide = async (msg, ok) => {
    const id = msg.resp.pending_action.id
    setMsgs((xs) => xs.map((m) => (m.id === msg.id ? { ...m, actionState: 'busy' } : m)))
    try {
      const r = await api.post(`/ai/actions/${id}/${ok ? 'confirm' : 'cancel'}`, { language: msg.resp.language })
      setMsgs((xs) => xs.map((m) => (m.id === msg.id ? { ...m, actionState: ok ? 'confirmed' : 'cancelled' } : m)))
      const saved = r.collection || r.harvest || r.issue || r.input_order || r.booking
      push({ role: 'bot', text: r.reply, saved })
      say(r.speak, msg.resp.language)
    } catch (e) {
      setMsgs((xs) => xs.map((m) => (m.id === msg.id ? { ...m, actionState: 'open' } : m)))
      push({ role: 'bot', text: e.message, error: true })
    }
  }

  return (
    <div className="flex h-dvh flex-col">
      <ScreenHeader title={t('assistant')} onBack={back} />
      <p className="flex items-center justify-center gap-1 bg-turmeric-100 px-3 py-1.5 text-center text-sm font-semibold text-soil-700">
        <Bot size={16} /> {t('assistantTag')}
      </p>

      <div className="flex-1 overflow-y-auto px-4 py-4">
        {msgs.length === 0 && (
          <div className="grid gap-2">
            <p className="px-1 font-semibold text-soil-500">{t('tryThese')}</p>
            {EXAMPLES[lang].map((ex) => (
              <button key={ex} onClick={() => { setDraft(ex); setFromVoice(false); inputRef.current?.focus() }}
                className="rounded-2xl bg-white p-4 text-left text-lg shadow-sm active:bg-soil-50">“{ex}”</button>
            ))}
          </div>
        )}
        <ul className="grid gap-3">
          {msgs.map((m) => (
            <li key={m.id} className={m.role === 'user' ? 'flex justify-end' : 'flex justify-start'}>
              {m.role === 'user' ? (
                <div className="max-w-[85%] rounded-3xl rounded-br-md bg-leaf-700 px-4 py-3 text-lg text-white">
                  {m.voice && <span aria-hidden>🎙️ </span>}{m.text}
                </div>
              ) : (
                <div className={`max-w-[92%] rounded-3xl rounded-bl-md px-4 py-3 text-lg shadow-sm ${m.error ? 'bg-clay-100 text-clay-600' : 'bg-white'}`}>
                  <p>{m.text}</p>
                  <ResultCards cards={m.resp?.cards} />
                  {m.resp?.pending_action && <ActionCard msg={m} onDecide={decide} />}
                  {!!m.resp?.suggestions?.length && m.id === msgs.at(-1)?.id && (
                    <div className="mt-3 flex flex-wrap gap-2">
                      {m.resp.suggestions.map((s) => (
                        <button key={s} onClick={() => send(s)} className="min-h-11 rounded-full bg-leaf-50 px-4 text-base font-bold text-leaf-800 ring-2 ring-leaf-100 active:bg-leaf-100">{s}</button>
                      ))}
                    </div>
                  )}
                  {m.saved?.code && <p className="mt-2 inline-flex items-center gap-2 rounded-xl bg-leaf-100 px-3 py-1 font-bold text-leaf-800"><CheckCircle2 size={20} />{m.saved.code}</p>}
                  {!m.error && (
                    <button onClick={() => say(m.text, m.resp?.language)} className="mt-2 inline-flex min-h-10 items-center gap-1 rounded-full px-2 text-base font-semibold text-leaf-700 active:bg-leaf-50">
                      <Volume2 size={20} /> {t('listen')}
                    </button>
                  )}
                </div>
              )}
            </li>
          ))}
          {busy && <li className="h-12 w-24 animate-pulse rounded-3xl bg-white" />}
        </ul>
        <div ref={endRef} />
      </div>

      <div className="safe-bottom border-t border-soil-200 bg-soil-50 px-4 pt-3">
        {micError && (
          <p className="mb-2 rounded-xl bg-turmeric-100 px-3 py-2 text-base text-soil-700">
            {micError === 'denied' ? t('micDenied') : micError === 'unsupported' ? t('noMic') : micError}
          </p>
        )}
        {(draft || listening) && <p className="mb-1 px-1 text-sm font-semibold text-soil-500">{listening ? t('listening') : t('youSaid')}</p>}
        <div className="flex items-end gap-2">
          <textarea ref={inputRef} value={draft} rows={draft.length > 40 ? 3 : 1}
            onChange={(e) => { setDraft(e.target.value) }}
            onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send() } }}
            placeholder={t('typeInstead')} aria-label={t('typeInstead')}
            className="min-h-14 flex-1 resize-none rounded-2xl bg-white px-4 py-3 text-lg ring-2 ring-soil-200 focus:ring-leaf-600" />
          {draft.trim() && !listening ? (
            <button onClick={() => send()} disabled={busy} aria-label={t('send')}
              className="grid h-14 w-14 shrink-0 place-items-center rounded-2xl bg-leaf-700 text-white disabled:opacity-50"><Send size={26} /></button>
          ) : null}
        </div>
        <div className="flex justify-center py-3">
          <button onClick={listen} disabled={micError === 'unsupported'} aria-label={listening ? 'Stop' : t('tapToSpeak')}
            className={`relative grid h-20 w-20 place-items-center rounded-full text-white shadow-lg disabled:bg-soil-200 disabled:text-soil-500 ${listening ? 'mic-ring bg-clay-600' : 'bg-clay-600 active:scale-95'}`}>
            <span className="relative z-10">{listening ? <Square size={30} fill="currentColor" /> : <Mic size={36} />}</span>
          </button>
        </div>
      </div>
    </div>
  )
}

const TONE_BG = { good: 'bg-leaf-50', warn: 'bg-turmeric-100/60', info: 'bg-sky-100/60', default: 'bg-soil-50' }

function ResultCards({ cards }) {
  if (!cards?.length) return null
  return (
    <ul className="mt-3 grid gap-2">
      {cards.map((c, i) => (
        <li key={i} className={`flex items-center gap-3 rounded-2xl p-3 ${TONE_BG[c.tone] || TONE_BG.default}`}>
          <span className="text-3xl" aria-hidden>{c.emoji}</span>
          <div className="min-w-0"><p className="font-bold leading-snug">{c.title}</p>{c.subtitle && <p className="text-base text-soil-700">{c.subtitle}</p>}</div>
        </li>
      ))}
    </ul>
  )
}

function ActionCard({ msg, onDecide }) {
  const { t } = useApp()
  const pa = msg.resp.pending_action
  const d = pa.display || { emoji: '✅', title: pa.summary }
  const state = msg.actionState
  return (
    <div className="mt-3 rounded-2xl border-2 border-dashed border-turmeric-500 bg-turmeric-100/50 p-3">
      <div className="flex items-center gap-3">
        <span className="text-4xl" aria-hidden>{d.emoji}</span>
        <div className="min-w-0">
          <p className="text-2xl font-extrabold leading-tight">{d.title}</p>
          {d.subtitle && <p className="font-semibold">{d.subtitle}</p>}
          {d.tag && <p className="mt-1 inline-block rounded-lg bg-white px-2 text-sm font-bold text-leaf-800">{d.tag}</p>}
        </div>
      </div>
      {state === 'open' || state === 'busy' ? (
        <div className="mt-3 grid grid-cols-3 gap-2">
          <button disabled={state === 'busy'} onClick={() => onDecide(msg, true)}
            className="col-span-2 flex min-h-14 items-center justify-center gap-2 rounded-2xl bg-leaf-700 text-lg font-bold text-white disabled:opacity-60"><CheckCircle2 size={24} />{t('confirmSave')}</button>
          <button disabled={state === 'busy'} onClick={() => onDecide(msg, false)}
            className="flex min-h-14 items-center justify-center gap-1 rounded-2xl bg-white text-lg font-bold text-clay-600 ring-2 ring-clay-100"><X size={22} />{t('cancel')}</button>
        </div>
      ) : (
        <p className={`mt-2 font-bold ${state === 'confirmed' ? 'text-leaf-700' : 'text-soil-500'}`}>
          {state === 'confirmed' ? `✓ ${t('saved')}` : `✕ ${t('cancel')}`}
        </p>
      )}
    </div>
  )
}
