// Voice agent state for the whole console: speech recognition, speech synthesis and the
// conversation with /api/ai. The backend decides everything; this file only listens, speaks and shows.
//
// status: idle | listening | processing | speaking | success | error
import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from './app.js'

const Recognition = typeof window !== 'undefined' ? window.SpeechRecognition || window.webkitSpeechRecognition : null
export const canListen = () => !!Recognition
export const canSpeak = () => typeof window !== 'undefined' && 'speechSynthesis' in window

export const LANGUAGES = [['hinglish', 'Hinglish'], ['hi', 'हिंदी'], ['en', 'English']]
// Hinglish is Hindi mixed with English; the Indian English recogniser returns it in Latin script.
const LOCALE = { en: 'en-IN', hi: 'hi-IN', hinglish: 'en-IN' }

const T = {
  idle: ['Tap the microphone and speak', 'माइक दबाकर बोलें', 'Mic dabakar boliye'],
  listening: ['Listening', 'सुन रहा हूं', 'Sun raha hoon'],
  processing: ['Working on it', 'काम हो रहा है', 'Kaam ho raha hai'],
  speaking: ['Speaking', 'जवाब बोल रहा हूं', 'Jawab bol raha hoon'],
  success: ['Done', 'हो गया', 'Ho gaya'],
  error: ['Something went wrong', 'कुछ गड़बड़ हुई', 'Kuch gadbad hui'],
  confirm: ['Waiting for your confirmation', 'आपकी पुष्टि का इंतज़ार', 'Aapke confirmation ka intezaar'],
  unsupported: ['This browser has no speech recognition. Use Chrome or Edge, or type below.', 'इस ब्राउज़र में आवाज़ पहचान नहीं है। Chrome या Edge इस्तेमाल करें, या नीचे टाइप करें।', 'Is browser mein speech recognition nahi hai. Chrome ya Edge use karein, ya neeche type karein.'],
  'not-allowed': ['Microphone access is blocked. Allow it in the address bar, then try again.', 'माइक की अनुमति बंद है। एड्रेस बार में अनुमति दें और दोबारा कोशिश करें।', 'Mic permission blocked hai. Address bar mein allow karke dobara try karein.'],
  'audio-capture': ['No microphone was found.', 'कोई माइक्रोफोन नहीं मिला।', 'Koi microphone nahi mila.'],
  'no-speech': ['I did not hear anything. Please try again.', 'कुछ सुनाई नहीं दिया। दोबारा बोलें।', 'Kuch sunai nahi diya. Dobara boliye.'],
  network: ['Speech recognition needs an internet connection and could not reach it. You can type below.', 'आवाज़ पहचान के लिए इंटरनेट चाहिए। आप नीचे टाइप कर सकते हैं।', 'Speech recognition ko internet chahiye. Aap neeche type kar sakte hain.'],
  'language-not-supported': ['This language is not available for speech recognition here.', 'यह भाषा यहां आवाज़ पहचान में उपलब्ध नहीं है।', 'Yeh bhasha yahan speech recognition mein available nahi hai.'],
  failed: ['The microphone could not start. Please try again.', 'माइक शुरू नहीं हो सका। दोबारा कोशिश करें।', 'Mic start nahi ho saka. Dobara try karein.'],
  unheard: ['I did not catch that clearly. Please repeat.', 'साफ़ सुनाई नहीं दिया। दोबारा बोलें।', 'Saaf sunai nahi diya. Dobara boliye.'],
  offline: ['The server did not respond, so I cannot say whether anything changed. Please check before repeating', 'सर्वर से जवाब नहीं मिला। दोबारा करने से पहले जांच लें', 'Server se jawab nahi mila. Dobara karne se pehle check karein'],
  noVoice: ['No Hindi voice is installed on this device, so replies may sound wrong or stay silent.', 'इस डिवाइस पर हिंदी आवाज़ नहीं है, इसलिए जवाब सुनाई न दे सकता है।', 'Is device par Hindi voice nahi hai, isliye jawab theek se sunai na de.'],
  nothingToRepeat: ['There is nothing to repeat yet.', 'दोहराने के लिए अभी कुछ नहीं है।', 'Repeat karne ke liye abhi kuch nahi hai.'],
}
export const say = (key, lang) => T[key]?.[{ en: 0, hi: 1, hinglish: 2 }[lang] ?? 0] ?? key

// Commands handled in the browser. Each must match the WHOLE utterance so real instructions are never swallowed.
const clean = (s) => s.toLowerCase().replace(/[.,!?।]/g, ' ').replace(/\s+/g, ' ').trim()
const LOCAL = [
  ['repeat', /^(please )?(repeat( that| again)?|say (that )?again|dobara (bolo|boliye|batao)|phir se (bolo|boliye|batao)|repeat karo|दोबारा (बोलो|बोलिए|बताओ)|फिर से (बोलो|बोलिए|बताओ)|दोहराओ|दोहराइए)$/],
  ['quiet', /^(stop( speaking| talking)?|be quiet|quiet|chup( ho jao| raho)?|bas karo|चुप( रहो| हो जाओ)?|बस करो)$/],
  ['download', /^(please )?(download( (the )?report| it| karo)?|report download( karo)?|डाउनलोड( करो)?|रिपोर्ट डाउनलोड( करो)?)$/],
  ['lang:hi', /^(speak (in )?hindi|(switch to )?hindi( mein| me)?( bolo| baat karo)?|हिंदी( में)?( बोलो| बात करो)?)$/],
  ['lang:en', /^(speak (in )?english|(switch to )?english( mein| me)?( bolo| baat karo)?|(अंग्रेज़ी|अंग्रेजी|इंग्लिश)( में)?( बोलो| बात करो)?)$/],
  ['lang:hinglish', /^(speak (in )?hinglish|(switch to )?hinglish( mein| me)?( bolo| baat karo)?|हिंग्लिश( में)?( बोलो| बात करो)?)$/],
]

export function downloadCsv(report) {
  // cells starting with = + @ are prefixed so spreadsheets never run them as formulas
  const cell = (v) => { const s = String(v ?? ''); return `"${(/^[=+@]|^-(?=[^\d\s])/.test(s) ? `'${s}` : s).replaceAll('"', '""')}"` }
  const csv = [report.columns, ...report.rows].map((r) => r.map(cell).join(',')).join('\r\n')
  const url = URL.createObjectURL(new Blob(['﻿' + csv], { type: 'text/csv;charset=utf-8' }))
  const a = document.createElement('a')
  a.href = url
  a.download = report.filename
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

const read = (k, d) => { try { return localStorage.getItem(k) ?? d } catch { return d } }
const write = (k, v) => { try { localStorage.setItem(k, v) } catch { /* storage unavailable */ } }

export function useVoiceAgent({ onNavigate, onChanged }) {
  const [lang, setLangState] = useState(() => read('agriflow.manager.lang', 'hinglish'))
  const [muted, setMuted] = useState(() => read('agriflow.manager.muted', '0') === '1')
  const [handsFree, setHandsFree] = useState(() => read('agriflow.manager.handsfree', '0') === '1')
  const [status, setStatus] = useState('idle')
  const [transcript, setTranscript] = useState('')
  const [result, setResult] = useState(null)
  const [history, setHistory] = useState([])
  const [problem, setProblem] = useState(null)
  const [notice, setNotice] = useState(null)

  // refs hold the live values for callbacks fired by the browser's speech engines
  const live = useRef({})
  const context = useRef(null)
  const recognition = useRef(null)
  const speechRun = useRef(0)
  const speechTimer = useRef(null)
  const resultRef = useRef(null)
  const busy = useRef(false)
  live.current = { lang, muted, handsFree, onNavigate, onChanged }
  resultRef.current = result

  const stopSpeech = useCallback(() => {
    speechRun.current += 1
    clearTimeout(speechTimer.current)
    if (canSpeak()) window.speechSynthesis.cancel()
  }, [])

  const stopRecognition = useCallback(() => {
    const r = recognition.current
    recognition.current = null
    if (r) { r.onresult = r.onerror = r.onend = null; try { r.abort() } catch { /* already stopped */ } }
  }, [])

  // Speaks in short pieces (long utterances get cut off in Chrome) and always calls done exactly once.
  const speak = useCallback((text, language, done) => {
    stopSpeech()
    if (!text || live.current.muted || !canSpeak()) { done?.(); return }
    const run = speechRun.current
    const synth = window.speechSynthesis
    const locale = LOCALE[language] || 'en-IN'
    const voices = synth.getVoices()
    const voice = voices.find((v) => v.lang?.replace('_', '-') === locale) || voices.find((v) => v.lang?.startsWith(locale.slice(0, 2)))
    setNotice(language === 'hi' && voices.length && !voice ? say('noVoice', language) : null)
    const parts = text.split(/(?<=[.।?!;])\s+/).reduce((out, s) => {
      if (out.length && out[out.length - 1].length + s.length < 180) out[out.length - 1] += ` ${s}`
      else out.push(s)
      return out
    }, [])
    let i = 0
    setStatus('speaking')
    const next = () => {
      if (run !== speechRun.current) return
      clearTimeout(speechTimer.current)
      if (i >= parts.length) { done?.(); return }
      const u = new window.SpeechSynthesisUtterance(parts[i++].trim())
      u.lang = locale
      if (voice) u.voice = voice
      u.rate = 0.97
      let moved = false
      const advance = () => { if (!moved) { moved = true; next() } }
      u.onend = advance
      u.onerror = advance
      synth.speak(u)
      speechTimer.current = setTimeout(advance, 5000 + u.text.length * 110) // some engines never report the end
    }
    next()
  }, [stopSpeech])

  const startRef = useRef(null)
  const settle = useCallback((r, viaVoice) => {
    const failed = r.error || r.execution?.ok === false
    const wantsReply = r.pending_action || r.needs?.length
    setStatus(failed ? 'error' : 'success')
    speak(r.speak, r.language, () => {
      setStatus(failed ? 'error' : 'success')
      // reopen the mic when the agent has asked something (or in hands-free mode)
      if (viaVoice && (wantsReply || live.current.handsFree) && canListen()) {
        const run = speechRun.current
        speechTimer.current = setTimeout(() => run === speechRun.current && startRef.current?.(), 450)
      }
    })
  }, [speak])

  const remember = (you, r) => setHistory((h) => [{ id: `${Date.now()}-${h.length}`, you, r, at: new Date() }, ...h].slice(0, 30))

  const apply = useCallback((r, you, viaVoice) => {
    context.current = r.context ?? context.current
    resultRef.current = r
    setResult(r)
    remember(you, r)
    if (r.changed) live.current.onChanged?.()
    if (r.navigate) live.current.onNavigate?.(r.navigate)
    settle(r, viaVoice)
  }, [settle])

  const fail = useCallback((message) => {
    setProblem(message)
    setStatus('error')
  }, [])

  const send = useCallback(async (text, { source = 'text', alternatives } = {}) => {
    const command = text.trim()
    if (!command || busy.current) return
    stopSpeech(); stopRecognition()
    setProblem(null); setTranscript(command)
    const language = live.current.lang

    const local = LOCAL.find(([, re]) => re.test(clean(command)))?.[0]
    const current = resultRef.current
    if (local === 'repeat') {
      if (current?.speak) speak(current.speak, current.language, () => setStatus('idle'))
      else fail(say('nothingToRepeat', language))
      return
    }
    // "stop" with something awaiting confirmation means cancel it, so the backend must hear it
    if (local === 'quiet' && !current?.pending_action) { setStatus('idle'); return }
    if (local === 'download' && current?.report) { downloadCsv(current.report); setStatus('success'); return }
    if (local?.startsWith('lang:')) {
      const next = local.slice(5)
      setLangState(next); write('agriflow.manager.lang', next); live.current.lang = next
      setStatus('speaking')
      speak(say('idle', next), next, () => setStatus('idle'))
      return
    }

    busy.current = true
    setStatus('processing')
    try {
      const r = await api.post('/ai/command', { text: command.slice(0, 500), language, source, context: context.current, alternatives: alternatives?.slice(0, 4) })
      apply(r, r.input || command, source === 'voice')
    } catch (e) {
      fail(`${say('offline', language)} (${e.message}).`)
    } finally { busy.current = false }
  }, [apply, fail, speak, stopRecognition, stopSpeech])

  const startListening = useCallback(() => {
    const language = live.current.lang
    stopSpeech(); stopRecognition()
    setProblem(null)
    if (!Recognition) { fail(say('unsupported', language)); return }
    if (busy.current) return
    const r = new Recognition()
    r.lang = LOCALE[language]
    r.interimResults = true
    r.continuous = false
    r.maxAlternatives = 4
    let finals = []
    let interim = ''
    let errored = false
    r.onresult = (e) => {
      finals = []
      interim = ''
      for (let i = 0; i < e.results.length; i++) {
        if (e.results[i].isFinal) finals.push(e.results[i])
        else interim += e.results[i][0].transcript
      }
      setTranscript(`${finals.map((x) => x[0].transcript).join(' ')} ${interim}`.trim())
    }
    r.onerror = (e) => {
      if (e.error === 'aborted') return
      errored = true
      fail(say(T[e.error] ? e.error : e.error === 'service-not-allowed' ? 'not-allowed' : 'failed', language))
    }
    r.onend = () => {
      if (recognition.current !== r) return
      recognition.current = null
      if (errored) return
      const text = finals.map((x) => x[0].transcript).join(' ').trim()
      if (text) {
        const alternatives = finals.length === 1
          ? Array.from({ length: finals[0].length - 1 }, (_, k) => finals[0][k + 1].transcript.trim()).filter(Boolean) : []
        send(text, { source: 'voice', alternatives })
      } else if (interim.trim() && !resultRef.current?.pending_action) {
        send(interim, { source: 'voice' })
      } else if (interim.trim()) {
        fail(say('unheard', language)) // never act on a half-heard answer to a confirmation
      } else {
        fail(say('no-speech', language))
      }
    }
    recognition.current = r
    setTranscript('')
    setStatus('listening')
    try { r.start() } catch { recognition.current = null; fail(say('failed', language)) }
  }, [fail, send, stopRecognition, stopSpeech])
  startRef.current = startListening

  const interrupt = useCallback(() => {
    stopSpeech(); stopRecognition()
    setProblem(null)
    setStatus((s) => (s === 'processing' ? s : 'idle'))
  }, [stopRecognition, stopSpeech])

  const toggleMic = useCallback(() => {
    if (recognition.current) { try { recognition.current.stop() } catch { interrupt() } return }
    startListening()
  }, [interrupt, startListening])

  const repeat = useCallback(() => {
    const r = resultRef.current
    if (!r?.speak) return
    stopRecognition()
    if (live.current.muted) { setMuted(false); write('agriflow.manager.muted', '0'); live.current.muted = false }
    speak(r.speak, r.language, () => setStatus('idle'))
  }, [speak, stopRecognition])

  const decide = useCallback(async (confirm) => {
    const current = resultRef.current
    const pending = current?.pending_action
    if (!pending || busy.current) return
    stopSpeech(); stopRecognition()
    busy.current = true
    setStatus('processing'); setProblem(null)
    const language = live.current.lang
    try {
      const out = await api.post(`/ai/actions/${pending.id}/${confirm ? 'confirm' : 'cancel'}`, { language })
      context.current = { ...context.current, pending_action_id: null, ask: null }
      apply({ intent: confirm ? 'confirm_action' : 'cancel_action', language, reply: out.reply, speak: out.speak, execution: out.execution || null,
        changed: confirm, context: context.current, view: current.view, pending_action: null, needs: [], metrics: [], cards: [], suggestions: [], tool_calls: [] },
      confirm ? 'Confirm (button)' : 'Cancel (button)', false)
    } catch (e) {
      context.current = { ...context.current, pending_action_id: null }
      setResult((r) => r && { ...r, pending_action: null, execution: null, reply: `${say('offline', language)} (${e.message}).` })
      live.current.onChanged?.()
      fail(`${say('offline', language)} (${e.message}).`)
    } finally { busy.current = false }
  }, [apply, fail, stopRecognition, stopSpeech])

  const setLang = useCallback((next) => {
    interrupt()
    setLangState(next); write('agriflow.manager.lang', next)
  }, [interrupt])

  const toggleMuted = useCallback(() => {
    const next = !live.current.muted
    live.current.muted = next
    setMuted(next); write('agriflow.manager.muted', next ? '1' : '0')
    if (next) { stopSpeech(); setStatus((s) => (s === 'speaking' ? 'idle' : s)) }
  }, [stopSpeech])

  const toggleHandsFree = useCallback(() => {
    setHandsFree((v) => { write('agriflow.manager.handsfree', v ? '0' : '1'); return !v })
  }, [])

  const reset = useCallback(() => {
    interrupt()
    context.current = null
    setResult(null); setTranscript(''); setHistory([]); setStatus('idle')
  }, [interrupt])

  // "Done" fades back to ready
  useEffect(() => {
    if (status !== 'success') return undefined
    const id = setTimeout(() => setStatus('idle'), 6000)
    return () => clearTimeout(id)
  }, [status])

  // keyboard: Space talks, Escape interrupts
  useEffect(() => {
    const key = (e) => {
      if (e.key === 'Escape') interrupt()
      else if (e.code === 'Space' && !e.repeat && !e.target.closest?.('input, textarea, select, button, a, summary, [role="dialog"]')) { e.preventDefault(); toggleMic() }
    }
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  }, [interrupt, toggleMic])

  useEffect(() => {
    if (canSpeak()) window.speechSynthesis.getVoices() // voices load lazily
    return () => { stopSpeech(); stopRecognition() }
  }, [stopRecognition, stopSpeech])

  return { lang, setLang, muted, toggleMuted, handsFree, toggleHandsFree, status, transcript, result, history, problem, notice,
    send, toggleMic, startListening, interrupt, repeat, confirm: () => decide(true), cancel: () => decide(false), reset }
}
