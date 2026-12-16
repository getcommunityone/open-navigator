import { useState, type FormEvent } from 'react'
import { useQuery } from '@tanstack/react-query'
import { countAskStep, fetchCityQuestion, postAsked, postReply, type AskAbout, type AskMethod, type CityQuestionOut } from '../../api/cityQuestions'
import { safeUrl } from '../../api/homelessResources'
import { track } from '../../lib/analytics'
import { shortDay } from '../../lib/ruleAreaPopup'
import { mailtoHref, telHref } from '../../utils/officialScripts'
import './MeetingActions.css'

interface Props {
  topic: string
  stateCode: string
  city: string
}

const STEP: Record<AskMethod, 'mailto_opened' | 'number_opened' | 'copied'> = { email: 'mailto_opened', call: 'number_opened', copy: 'copied' }

/**
 * "Ask the city" (#4059): a number only the city has, as a question the reader sends from their own email or phone, and
 * a place to send us the reply. Renders nothing where there is nothing to ask.
 */
export default function AskCity({ topic, stateCode, city }: Props) {
  const q = useQuery({
    queryKey: ['city-question', topic, stateCode, city],
    queryFn: () => fetchCityQuestion(topic, stateCode, city),
    staleTime: 5 * 60_000,
    retry: 1,
  })
  return q.data?.available ? <AskCityPanel key={q.data.jurisdiction_id} data={q.data} topic={topic} stateCode={stateCode} /> : null
}

/** The asks themselves; split out so the tests can render it from data. */
export function AskCityPanel({ data, topic, stateCode, startOpen = false }: { data: CityQuestionOut; topic: string; stateCode: string; startOpen?: boolean }) {
  const [open, setOpen] = useState(startOpen)
  const [script, setScript] = useState(false)
  const [copied, setCopied] = useState<'no' | 'yes' | 'failed'>('no')
  const [replying, setReplying] = useState(false)
  const [everOpened, setEverOpened] = useState(startOpen)
  const { question, contact, jurisdiction_id: id, jurisdiction_name: name } = data
  if (!question || !id || !name) return null
  const about = { topic, jurisdiction_id: id, question_key: question.key } as AskAbout
  const step = { topic, stateCode, jurisdictionId: id }
  const mailto = mailtoHref(contact?.email, question)
  const tel = telHref(contact?.phone)
  const site = contact?.website_url ? safeUrl(contact.website_url) : null

  // The reader's own app sends it, so opening it is the most we can see. The reply is the conversion we can confirm.
  const asked = (method: AskMethod) => {
    track('ask_city', { topic, state_code: stateCode, method })
    countAskStep(STEP[method], step)
    void postAsked(about, method).catch(() => undefined)
  }
  const toggle = () => {
    if (!open && !everOpened) {
      setEverOpened(true)
      track('select_content', { topic, state_code: stateCode, content_type: 'action_open', item_id: 'ask_city' })
      countAskStep('opened', step)
    }
    setOpen(!open)
  }
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(question.body)
      setCopied('yes')
      asked('copy')
    } catch {
      setCopied('failed')
    }
  }

  return (
    <div className="ma" data-ask-city="">
      <div className="ma-row">
        <button type="button" className="ma-btn" aria-expanded={open} onClick={toggle}>
          ✉️ Ask {name}
        </button>
      </div>
      {open && (
        <div className="ma-panel">
          <p className="ma-note">
            Only the city can answer this. {mailto ? 'Your email app opens with the question written; add your name and send it.' : 'Here is the question, ready to send.'}
          </p>
          {data.last_asked_on && (
            <p className="ma-note" data-asked="">
              Someone opened this question on {shortDay(data.last_asked_on)}. If they sent it, the city may already be working on an answer.
            </p>
          )}
          {data.has_pending_reply && <p className="ma-note">A reader has sent us a reply. We’re checking it.</p>}
          <div className="ma-script">
            <p style={{ whiteSpace: 'pre-line' }}>{question.body}</p>
          </div>
          {mailto && (
            <a className="ma-opt" href={mailto} onClick={() => asked('email')}>
              Email {contact?.email}
            </a>
          )}
          {tel && (
            <button type="button" className="ma-opt" aria-expanded={script} onClick={() => setScript(!script)}>
              Call instead
            </button>
          )}
          <button type="button" className="ma-opt" onClick={() => void copy()}>
            {copied === 'yes' ? 'Copied ✓' : 'Copy the question'}
          </button>
          {!mailto && site && (
            <a className="ma-opt" href={site} target="_blank" rel="noopener noreferrer">
              {name}’s website ↗
            </a>
          )}
          <button type="button" className="ma-opt" aria-expanded={replying} onClick={() => setReplying(!replying)}>
            I got a reply
          </button>
          {script && tel && (
            <div className="ma-script">
              <p>{question.script}</p>
              <a className="ma-opt" href={tel} onClick={() => asked('call')}>
                Call {contact?.phone}
              </a>
            </div>
          )}
          <p className="ma-note" role="status" hidden={copied === 'no'}>
            {copied === 'yes' ? 'Copied.' : copied === 'failed' ? 'Copying didn’t work. Select the question and copy it.' : ''}
          </p>
          {/* Kept mounted once open, so closing it neither loses the text nor lets the same reply be sent twice. */}
          <div className="ma-script" hidden={!replying}>
            <ReplyForm about={about} step={step} />
          </div>
        </div>
      )}
    </div>
  )
}

function ReplyForm({ about, step }: { about: AskAbout; step: { topic: string; stateCode: string; jurisdictionId: string } }) {
  const [text, setText] = useState('')
  const [link, setLink] = useState('')
  const [state, setState] = useState<'idle' | 'sending' | 'sent' | 'failed'>('idle')
  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setState('sending')
    try {
      const stored = await postReply(about, { reply_text: text, source_url: link.trim() || null })
      setState(stored ? 'sent' : 'failed')
      if (stored) {
        // Only once the API says it is stored, never on the click.
        track('city_reply_sent', { topic: step.topic, state_code: step.stateCode })
        countAskStep('reply_sent', step)
      }
    } catch {
      setState('failed')
    }
  }
  if (state === 'sent') return <p className="ma-note" role="status">Thank you. We’ll check the number before we show it.</p>
  return (
    <form className="ma-script" onSubmit={(e) => void submit(e)}>
      <p className="ma-note">Paste what the city said. Leave out names; we remove email addresses and phone numbers.</p>
      <label style={{ display: 'block' }}>
        The city’s reply
        <textarea required minLength={2} maxLength={5000} rows={4} value={text} onChange={(e) => setText(e.target.value)} style={{ width: '100%', border: '1px solid var(--rule, #d6d3d1)', borderRadius: 8, padding: 8 }} />
      </label>
      <label style={{ display: 'block' }}>
        A link to it, if the city publishes it
        <input type="url" maxLength={1000} value={link} onChange={(e) => setLink(e.target.value)} style={{ width: '100%', border: '1px solid var(--rule, #d6d3d1)', borderRadius: 8, padding: 8, marginBottom: 8 }} />
      </label>
      <button type="submit" className="ma-opt" disabled={state === 'sending'}>
        {state === 'sending' ? 'Sending…' : 'Send the reply'}
      </button>
      {state === 'failed' && <p className="ma-note" role="alert">That didn’t go through. Please try again.</p>}
    </form>
  )
}
