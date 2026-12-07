import { useState } from 'react'
import type { ShareMethod } from '../../lib/analytics'
import { smsHref } from '../../utils/actionScripts'
import './actions.css'

interface Props {
  /** The text to send. */
  text: string
  /** The script to read aloud or leave as a voicemail. */
  voiceScript: string
  /** Reports how it was sent, for the `share_*` conversion. Never what was sent or to whom. */
  onSent: (method: ShareMethod) => void
}

async function copy(s: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(s)
    return true
  } catch {
    return false
  }
}

/**
 * "For someone else" (#2305): the same action, sent to a person you're helping. A text opens the phone's messages app
 * with the words filled in and no number (the reader picks who; we never see it). The voice script is shown to read or
 * leave as a voicemail. Copy puts the text on the clipboard. Nothing is sent or stored by the site.
 */
export default function ForSomeoneElse({ text, voiceScript, onSent }: Props) {
  const [script, setScript] = useState(false)
  const [copied, setCopied] = useState<'text' | 'script' | null>(null)
  const doCopy = async (what: 'text' | 'script') => {
    if (await copy(what === 'text' ? text : voiceScript)) {
      setCopied(what)
      onSent(what === 'text' ? 'copy' : 'voice_script')
    }
  }
  return (
    <div className="ta-else" data-for-someone-else="">
      <span className="ta-else-label">For someone else:</span>
      <a className="lm-chip" href={smsHref(text)} onClick={() => onSent('text')} data-action="text">
        Text it
      </a>
      <button type="button" className="lm-chip" aria-expanded={script} onClick={() => setScript((s) => !s)} data-action="voice">
        Voice message script
      </button>
      <button type="button" className="lm-chip" onClick={() => doCopy('text')} data-action="copy">
        {copied === 'text' ? 'Copied' : 'Copy'}
      </button>
      {script && (
        <div className="ta-script" data-voice-script="">
          <p>{voiceScript}</p>
          <button type="button" className="lm-chip" onClick={() => doCopy('script')}>
            {copied === 'script' ? 'Copied' : 'Copy the script'}
          </button>
        </div>
      )}
    </div>
  )
}
