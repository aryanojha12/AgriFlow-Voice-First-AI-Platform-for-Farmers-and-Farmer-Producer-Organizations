// Voice desk: the home screen. Speech is the primary way to run the FPO; everything else supports it.
import { useState } from 'react'
import { ArrowRight, MessageSquarePlus } from 'lucide-react'
import { inr, kg, useApp, useFetch } from '../lib/app.js'
import { Alerts, ConfirmPanel, LanguageSwitch, MicButton, ResultView, SpeechControls, StatusLine, TypeBar, Waveform, phase } from '../components/Assistant.jsx'
import { Button, Card, PageHeader } from '../components/ui.jsx'

export const EXAMPLES = {
  hinglish: [
    ['Look up', ['Aaj kitna soybean collect hua?', 'Kitne farmers ka payment pending hai?', 'Ramlal ka payment status batao', 'Available stock kitna hai?', 'Pending buyer orders dikhao', 'Kya kisi order mein shortage hai?']],
    ['Act', ['Ramlal se 120 kg soybean aaya', 'Soybean ke liye dispatch proposal prepare karo', 'Payment approve karo']],
    ['Report', ['Aaj ki collection report generate karo', 'Pending payment report banao']],
  ],
  hi: [
    ['जानकारी', ['आज कितना सोयाबीन जमा हुआ?', 'कितने किसानों का भुगतान बाकी है?', 'रामलाल का भुगतान बताओ', 'उपलब्ध स्टॉक कितना है?', 'बाकी खरीदार ऑर्डर दिखाओ', 'क्या किसी ऑर्डर में स्टॉक की कमी है?']],
    ['काम', ['रामलाल से 120 किलो सोयाबीन आया', 'सोयाबीन के लिए डिस्पैच प्रस्ताव तैयार करो', 'भुगतान मंज़ूर करो']],
    ['रिपोर्ट', ['आज की कलेक्शन रिपोर्ट बनाओ', 'बाकी भुगतान की रिपोर्ट बनाओ']],
  ],
  en: [
    ['Look up', ['How much soybean was collected today?', 'How many farmers have pending payments?', "What is Ramlal's payment status?", 'How much stock is available?', 'Show pending buyer orders', 'Are we short of anything?']],
    ['Act', ['Ramlal brought 120 kg soybean', 'Prepare dispatch proposals for soybean', 'Approve payment']],
    ['Report', ["Generate today's collection report", 'Generate the pending payment report']],
  ],
}

const greeting = (lang) => {
  const h = new Date().getHours()
  const i = h < 12 ? 0 : h < 17 ? 1 : 2
  return { en: ['Good morning', 'Good afternoon', 'Good evening'], hinglish: ['Good morning', 'Namaste', 'Good evening'], hi: ['सुप्रभात', 'नमस्ते', 'शुभ संध्या'] }[lang][i]
}

export default function Voice() {
  const { agent, me, go, tick, today } = useApp()
  const { data: o } = useFetch(`/dashboard/overview?t=${tick}`, 6000)
  const k = o?.kpis
  const s = phase(agent)
  const [allHistory, setAllHistory] = useState(false)
  const date = new Date(`${today}T00:00:00`).toLocaleDateString(agent.lang === 'hi' ? 'hi-IN' : 'en-IN', { weekday: 'long', day: 'numeric', month: 'long' })
  const facts = k ? [
    ['Collected today', kg(k.today_kg), 'collections'], ['Awaiting weighment', k.awaiting_weighment, 'collections'],
    ['Stock on hand', kg(k.inventory_kg), 'inventory'], ['Open buyer orders', k.open_orders, 'orders'],
    ['Dispatch approvals', k.dispatch_awaiting_approval, 'dispatch'], ['Unpaid to farmers', inr(k.payments_pending_amount), 'payments'],
  ] : []
  const earlier = agent.history.slice(1, allHistory ? 30 : 5)

  return (
    <div>
      <PageHeader title={`${greeting(agent.lang)}, ${me.name.split(' ')[0]}`} sub={`${date} · Voice desk`}>
        <LanguageSwitch agent={agent} />
        <label className="flex h-9 cursor-pointer items-center gap-2 rounded-lg border border-line bg-card px-3 text-[13px] font-semibold text-ink-2" title="Keep listening after every answer">
          <input type="checkbox" checked={agent.handsFree} onChange={agent.toggleHandsFree} className="h-4 w-4 accent-forest-800" />Hands-free
        </label>
        <Button variant="ghost" size="sm" className="!h-9" onClick={agent.reset}><MessageSquarePlus size={15} />New</Button>
      </PageHeader>

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_340px]">
        <div className="grid content-start gap-4">
          <section aria-label="Speak to the agent" className="rounded-xl border border-line bg-card px-4 py-6 shadow-sm sm:px-8">
            <div className="flex flex-col items-center gap-3">
              <MicButton agent={agent} />
              <StatusLine agent={agent} className="text-[15px]" />
              <div className="w-full max-w-xl"><Waveform mode={s === 'confirm' ? 'idle' : s} /></div>
              <p aria-live="polite" data-testid="transcript" className={`min-h-7 max-w-2xl text-center text-lg font-medium ${agent.status === 'listening' ? 'text-ink' : 'text-ink-2'}`}>
                {agent.transcript ? `“${agent.transcript}”` : <span className="text-[13.5px] font-normal text-ink-3">{agent.lang === 'hi' ? 'आपकी बात यहां लिखी दिखेगी · Space से बोलें, Esc से रोकें' : agent.lang === 'en' ? 'Your words appear here · Space to talk, Esc to stop' : 'Aapki baat yahan dikhegi · Space se bolein, Esc se rokein'}</span>}
              </p>
              <SpeechControls agent={agent} />
            </div>
            <div className="mx-auto mt-5 grid max-w-2xl gap-2"><Alerts agent={agent} /><TypeBar agent={agent} /></div>
          </section>

          <ConfirmPanel agent={agent} />
          {agent.result && <Card title={agent.result.input ? `“${agent.result.input}”` : 'Result'}><ResultView agent={agent} /></Card>}
        </div>

        <div className="grid content-start gap-4">
          <Card title="At a glance">
            <ul className="grid grid-cols-2 gap-2">
              {facts.map(([label, value, page]) => (
                <li key={label}><button onClick={() => go(page)} className="w-full rounded-lg border border-line bg-paper px-3 py-2 text-left hover:border-forest-300">
                  <span className="block text-[12px] text-ink-3">{label}</span><span className="num text-lg font-bold">{value}</span></button></li>
              ))}
            </ul>
            <button onClick={() => go('overview')} className="mt-3 flex items-center gap-1 text-[13px] font-semibold text-forest-700">Full overview<ArrowRight size={14} /></button>
          </Card>
          <Card title={agent.lang === 'hi' ? 'ऐसे बोलें' : agent.lang === 'en' ? 'Try saying' : 'Aise bolein'}>
            <div className="grid gap-3">
              {EXAMPLES[agent.lang].map(([group, items]) => (
                <div key={group}>
                  <p className="mb-1 text-[11.5px] font-semibold uppercase tracking-wide text-ink-3">{group}</p>
                  <ul>{items.map((e) => <li key={e}><button onClick={() => agent.send(e)} className="w-full rounded-md px-2 py-1.5 text-left text-[13.5px] text-ink-2 hover:bg-forest-50 hover:text-ink">{e}</button></li>)}</ul>
                </div>
              ))}
            </div>
          </Card>
          {earlier.length > 0 && (
            <Card title="Earlier in this session">
              <ul className="divide-y divide-line">
                {earlier.map((h) => <li key={h.id} className="py-2"><p className="text-[13px] font-semibold">{h.you}</p><p className="line-clamp-3 text-[12.5px] text-ink-3">{h.r.reply}</p></li>)}
              </ul>
              {agent.history.length > 5 && <button onClick={() => setAllHistory(!allHistory)} className="mt-1 text-[13px] font-semibold text-forest-700">{allHistory ? 'Show less' : 'Show all'}</button>}
            </Card>
          )}
        </div>
      </div>
    </div>
  )
}
