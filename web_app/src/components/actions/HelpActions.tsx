import { useState } from 'react'
import type { HelpResource, HelpTag } from '../../api/homelessResources'
import { track, type ShareMethod } from '../../lib/analytics'
import { smsHref } from '../../utils/actionScripts'
import { helpCallScript, helpEvents, helpText, helpVoiceScript } from '../../utils/helpScripts'
import { telHref } from '../../utils/officialScripts'
import './MeetingActions.css'

/**
 * Call and Send to someone on a help listing (#2367), like the officials' actions (#2362). Call opens a script with what to
 * confirm, then the number. Send to someone gives a text with no number (the reader picks who), a voice-message script,
 * the copied message, or the share sheet. A withheld address is never in the words. Nothing is sent or stored by the site.
 */
export default function HelpActions({ resource: r, tag }: { resource: HelpResource; tag: HelpTag }) {
  const [open, setOpen] = useState<'call' | 'send' | null>(null)
  const [script, setScript] = useState(false)
  const [copied, setCopied] = useState<string | null>(null)
  const ev = helpEvents(tag)
  const base = { state_code: r.state_code ?? undefined }
  const tel = telHref(r.phone)
  const text = helpText(r)
  const voice = helpVoiceScript(r)
  const shared = (method: ShareMethod) => {
    track(ev.share, { ...base, method, for_someone_else: true })
    if (method === 'text') track('send_text', { ...base, content_type: ev.content })
  }
  const copy = async (s: string, what: string, method: ShareMethod) => {
    try {
      await navigator.clipboard.writeText(s)
      setCopied(what)
      shared(method)
    } catch {
      setCopied(null)
    }
  }
  const canShare = typeof navigator !== 'undefined' && typeof navigator.share === 'function'
  const toggle = (which: 'call' | 'send') => {
    const next = open === which ? null : which
    setOpen(next)
    // Opening a way to act is funnel step 3, as on meetings and officials.
    if (next) track('select_content', { ...base, content_type: 'action_open', item_id: ev.content })
  }

  return (
    <div className="ma" data-help-actions="">
      <div className="ma-row">
        {tel && (
          <button type="button" className="ma-btn" aria-expanded={open === 'call'} onClick={() => toggle('call')} data-help-call="">
            📞 Call
          </button>
        )}
        <button type="button" className="ma-btn" aria-expanded={open === 'send'} onClick={() => toggle('send')}>
          💬 Send to someone
        </button>
      </div>
      {open === 'call' && tel && (
        <div className="ma-panel">
          <div className="ma-script">
            <p>{helpCallScript(r, tag)}</p>
          </div>
          <a className="ma-opt" href={tel} onClick={() => track(ev.call, { ...base, method: 'tel' })}>
            Call {r.phone}
          </a>
        </div>
      )}
      {open === 'send' && (
        <div className="ma-panel">
          <p className="ma-note">For someone you&apos;re helping: they get the name, number and where. You choose who on your own phone; we never see the number.</p>
          <a className="ma-opt" href={smsHref(text)} onClick={() => shared('text')}>
            Text it
          </a>
          <button type="button" className="ma-opt" aria-expanded={script} onClick={() => setScript(!script)}>
            Voice message script
          </button>
          <button type="button" className="ma-opt" onClick={() => void copy(text, 'message', 'copy')}>
            {copied === 'message' ? 'Copied ✓' : 'Copy the message'}
          </button>
          {canShare && (
            <button type="button" className="ma-opt" onClick={() => navigator.share({ text }).then(() => shared('native'), () => undefined)}>
              Share…
            </button>
          )}
          {script && (
            <div className="ma-script">
              <p>{voice}</p>
              <button type="button" className="ma-opt" onClick={() => void copy(voice, 'script', 'voice_script')}>
                {copied === 'script' ? 'Copied ✓' : 'Copy the script'}
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
