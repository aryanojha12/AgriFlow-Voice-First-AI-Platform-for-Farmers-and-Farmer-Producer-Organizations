// Browser speech helpers (Web Speech API). Everything degrades gracefully:
// if recognition is unavailable the UI falls back to typing; if TTS is unavailable we stay silent.
// Note: browsers only allow the microphone on https:// or http://localhost.

const Recognition = typeof window !== 'undefined' && (window.SpeechRecognition || window.webkitSpeechRecognition)

// Hinglish is spoken Hindi written in Latin script, so en-IN recognition gives text our parser expects.
const RECOG_LANG = { hi: 'hi-IN', hinglish: 'en-IN', en: 'en-IN' }
const TTS_LANG = { hi: 'hi-IN', hinglish: 'en-IN', en: 'en-IN' }

export const recognitionSupported = () => !!Recognition
export const ttsSupported = () => typeof window !== 'undefined' && 'speechSynthesis' in window

export function startRecognition({ lang = 'hinglish', onInterim, onFinal, onError, onEnd }) {
  if (!Recognition) {
    onError?.('unsupported')
    return () => {}
  }
  const r = new Recognition()
  r.lang = RECOG_LANG[lang] || 'en-IN'
  r.interimResults = true
  r.continuous = false
  r.maxAlternatives = 1
  let finalText = ''
  r.onresult = (e) => {
    let interim = ''
    for (let i = e.resultIndex; i < e.results.length; i++) {
      const t = e.results[i][0].transcript
      if (e.results[i].isFinal) finalText += t
      else interim += t
    }
    onInterim?.((finalText + ' ' + interim).trim())
  }
  r.onerror = (e) => onError?.(e.error || 'error')
  r.onend = () => {
    if (finalText.trim()) onFinal?.(finalText.trim())
    onEnd?.()
  }
  try { r.start() } catch { onError?.('start-failed') }
  return () => { try { r.stop() } catch { /* already stopped */ } }
}

export function speak(text, lang = 'hinglish') {
  if (!ttsSupported() || !text) return
  const synth = window.speechSynthesis
  synth.cancel()
  const u = new SpeechSynthesisUtterance(text.replace(/₹\s?/g, lang === 'hi' ? 'रुपये ' : 'Rupees '))
  u.lang = TTS_LANG[lang] || 'en-IN'
  const voice = synth.getVoices().find((v) => v.lang === u.lang) || synth.getVoices().find((v) => v.lang?.startsWith(u.lang.slice(0, 2)))
  if (voice) u.voice = voice
  u.rate = 0.95
  synth.speak(u)
}

export const stopSpeaking = () => { if (ttsSupported()) window.speechSynthesis.cancel() }
