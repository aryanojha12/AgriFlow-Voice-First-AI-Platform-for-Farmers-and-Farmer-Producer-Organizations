import { useEffect, useState } from 'react'
import { ArrowRight, KeyRound, Phone, ShieldCheck, UserPlus } from 'lucide-react'
import { api, makeTx, useApp } from '../lib/app.js'
import { cropLabel } from '../lib/i18n.js'
import { BigButton, Chip, DemoBadge, ErrorNote, Field, LangSwitch, inputCls } from '../components/ui.jsx'
import { CROP_ICONS, STROKE } from '../components/icons.jsx'

export default function Login({ onLogin }) {
  const { lang } = useApp()
  const tx = makeTx(lang)
  const [step, setStep] = useState('phone') // phone | otp | register
  const [phone, setPhone] = useState('')
  const [otp, setOtp] = useState('')
  const [demoOtp, setDemoOtp] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const [demoUsers, setDemoUsers] = useState([])

  useEffect(() => { api.get('/auth/demo-users?role=farmer').then((u) => setDemoUsers(u.slice(0, 4))).catch(() => {}) }, [])

  const run = async (fn) => {
    setBusy(true); setError(null)
    try { await fn() } catch (e) { setError(e.message) } finally { setBusy(false) }
  }
  const requestOtp = () => run(async () => {
    const r = await api.post('/auth/otp/request', { phone })
    setDemoOtp(r.demo_otp); setOtp('')
    setStep(r.registered ? 'otp' : 'register')
  })
  const verify = () => run(async () => {
    const r = await api.post('/auth/otp/verify', { phone, otp })
    api.setToken(r.token); onLogin(r.user)
  })

  return (
    <div className="min-h-dvh bg-soil-100">
      <div className="bg-leaf-800 px-5 pb-8 pt-[max(env(safe-area-inset-top),1.75rem)] text-white">
        <div className="flex items-center gap-3">
          <img src="/icon.svg" alt="" className="h-12 w-12 rounded-lg" />
          <div>
            <p className="text-2xl font-semibold leading-tight">{tx('AgriFlow Kisan', 'एग्रीफ्लो किसान', 'AgriFlow Kisan')}</p>
            <p className="text-[15px] text-white/75">{tx('Farmer services of your FPO', 'आपके FPO की किसान सेवाएं', 'Aapke FPO ki kisan sevayein')}</p>
          </div>
        </div>
        <div className="mt-5"><LangSwitch dark /></div>
      </div>

      <div className="mx-auto -mt-4 max-w-md px-4 pb-10">
        <div className="rounded-xl border border-soil-200 bg-white p-5 shadow-[0_6px_24px_-14px_rgba(14,35,24,.4)]">
          {step === 'phone' && (
            <div className="grid gap-4">
              <div>
                <h1 className="text-xl font-semibold">{tx('Sign in with mobile number', 'मोबाइल नंबर से लॉग इन करें', 'Mobile number se login karein')}</h1>
                <p className="text-[15px] text-soil-500">{tx('We will send a one-time password (OTP).', 'हम एक OTP भेजेंगे।', 'Hum ek OTP bhejenge.')}</p>
              </div>
              <div className="flex items-center gap-2 rounded-lg border border-soil-300 bg-white px-3.5 focus-within:border-leaf-700 focus-within:ring-2 focus-within:ring-leaf-100">
                <Phone size={20} strokeWidth={STROKE} className="text-soil-500" aria-hidden />
                <span className="text-lg font-medium text-soil-500">+91</span>
                <input inputMode="numeric" autoComplete="tel" maxLength={10} value={phone} aria-label="mobile"
                  onChange={(e) => setPhone(e.target.value.replace(/\D/g, ''))} placeholder="98260 11001"
                  className="num h-14 w-0 min-w-0 flex-1 bg-transparent text-xl font-semibold tracking-wide outline-none" />
              </div>
              <ErrorNote error={error} />
              <BigButton disabled={!/^[6-9]\d{9}$/.test(phone) || busy} onClick={requestOtp}>
                {tx('Get OTP', 'OTP पाएं', 'OTP paayein')} <ArrowRight size={20} />
              </BigButton>
            </div>
          )}

          {step === 'otp' && (
            <div className="grid gap-4">
              <div>
                <h1 className="flex items-center gap-2 text-xl font-semibold"><KeyRound size={22} strokeWidth={STROKE} />{tx('Enter OTP', 'OTP डालें', 'OTP daalein')}</h1>
                <p className="text-[15px] text-soil-500">{tx('Sent to', 'भेजा गया', 'Bheja gaya')} +91 {phone}</p>
              </div>
              <input inputMode="numeric" autoComplete="one-time-code" maxLength={6} value={otp} aria-label="OTP"
                onChange={(e) => setOtp(e.target.value.replace(/\D/g, ''))}
                className="num h-16 w-full min-w-0 rounded-lg border border-soil-300 text-center text-3xl font-semibold tracking-[0.45em] outline-none focus:border-leaf-700 focus:ring-2 focus:ring-leaf-100" />
              {demoOtp && <p className="flex flex-wrap items-center gap-2 rounded-lg bg-turmeric-100 p-3 text-[15px] text-soil-700"><DemoBadge />{tx('No SMS in demo mode. OTP:', 'डेमो में SMS नहीं जाता। OTP:', 'Demo mein SMS nahi jaata. OTP:')} <b className="num tracking-widest">{demoOtp}</b></p>}
              <ErrorNote error={error} />
              <BigButton disabled={otp.length !== 6 || busy} onClick={verify}><ShieldCheck size={20} />{tx('Verify and log in', 'पुष्टि करें और लॉग इन', 'Verify karke login')}</BigButton>
              <BigButton variant="ghost" onClick={() => setStep('phone')}>{tx('Change number', 'नंबर बदलें', 'Number badlein')}</BigButton>
            </div>
          )}

          {step === 'register' && <Register phone={phone} demoOtp={demoOtp} onDone={onLogin} onBack={() => setStep('phone')} />}
        </div>

        {step === 'phone' && (
          <div className="mt-4 rounded-xl border border-dashed border-soil-300 p-4">
            <p className="mb-2 flex items-center gap-2 text-[15px] font-medium text-soil-700"><DemoBadge />{tx('Demo farmer accounts', 'डेमो किसान खाते', 'Demo kisan khate')}</p>
            <div className="grid gap-2">
              {demoUsers.map((u) => (
                <button key={u.id} onClick={() => setPhone(u.phone)} className="flex items-center justify-between rounded-lg border border-soil-200 bg-white px-3 py-2.5 text-left hover:border-leaf-200">
                  <span><span className="block font-semibold">{lang === 'hi' ? u.name_hi : u.name}</span><span className="text-sm text-soil-500">{u.village}</span></span>
                  <span className="num text-[15px] text-soil-700">{u.phone}</span>
                </button>
              ))}
            </div>
            <p className="mt-2 text-sm text-soil-500">{tx('A new number opens farmer registration.', 'नया नंबर डालने पर पंजीकरण खुलेगा।', 'Naya number daalne par registration khulega.')}</p>
          </div>
        )}
      </div>
    </div>
  )
}

function Register({ phone, demoOtp, onDone, onBack }) {
  const { lang } = useApp()
  const tx = makeTx(lang)
  const [crops, setCrops] = useState([])
  const [villages, setVillages] = useState([])
  const [f, setF] = useState({ name: '', village: '', land_acres: '', primary_crops: [], otp: demoOtp || '' })
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  useEffect(() => { api.get('/crops').then(setCrops); api.get('/villages').then(setVillages) }, [])
  const set = (k, v) => setF((x) => ({ ...x, [k]: v }))
  const toggle = (code) => set('primary_crops', f.primary_crops.includes(code) ? f.primary_crops.filter((c) => c !== code) : [...f.primary_crops, code])
  const valid = f.name.trim().length >= 2 && f.village.trim().length >= 2 && f.otp.length === 6
  const submit = async () => {
    setBusy(true); setError(null)
    try {
      const r = await api.post('/auth/register-farmer', { phone, otp: f.otp, name: f.name, village: f.village,
        land_acres: parseFloat(f.land_acres) || 0, primary_crops: f.primary_crops, language: lang })
      api.setToken(r.token); onDone(r.user)
    } catch (e) { setError(e.message) } finally { setBusy(false) }
  }
  return (
    <div className="grid gap-4">
      <div>
        <h1 className="flex items-center gap-2 text-xl font-semibold"><UserPlus size={22} strokeWidth={STROKE} />{tx('New farmer registration', 'नया किसान पंजीकरण', 'Naya kisan registration')}</h1>
        <p className="num text-[15px] text-soil-500">+91 {phone}</p>
      </div>
      <Field label={tx('Your name', 'आपका नाम', 'Aapka naam')}><input className={inputCls} value={f.name} onChange={(e) => set('name', e.target.value)} /></Field>
      <Field label={tx('Village', 'गांव', 'Gaon')}>
        <input className={inputCls} list="villages" value={f.village} onChange={(e) => set('village', e.target.value)} />
        <datalist id="villages">{villages.map((v) => <option key={v} value={v} />)}</datalist>
      </Field>
      <Field label={tx('Land (acres)', 'ज़मीन (एकड़)', 'Zameen (acre)')}><input className={inputCls} inputMode="decimal" value={f.land_acres} onChange={(e) => set('land_acres', e.target.value.replace(/[^\d.]/g, ''))} /></Field>
      <div>
        <p className="mb-2 px-0.5 text-[15px] font-medium text-soil-700">{tx('Crops you grow', 'आप कौन सी फसलें उगाते हैं', 'Aap kaunsi fasal ugaate hain')}</p>
        <div className="flex flex-wrap gap-2">
          {crops.map((c) => { const I = CROP_ICONS[c.code]; return <Chip key={c.id} active={f.primary_crops.includes(c.code)} onClick={() => toggle(c.code)}>{I && <I size={18} strokeWidth={STROKE} />}{cropLabel(c, lang)}</Chip> })}
        </div>
      </div>
      <Field label="OTP"><input className={inputCls} inputMode="numeric" maxLength={6} value={f.otp} onChange={(e) => set('otp', e.target.value.replace(/\D/g, ''))} /></Field>
      {demoOtp && <p className="flex items-center gap-2 text-sm text-soil-500"><DemoBadge /> OTP: {demoOtp}</p>}
      <ErrorNote error={error} />
      <BigButton disabled={!valid || busy} onClick={submit}>{tx('Register', 'पंजीकरण करें', 'Register karein')}</BigButton>
      <BigButton variant="ghost" onClick={onBack}>{tx('Back', 'वापस', 'Wapas')}</BigButton>
    </div>
  )
}
