import { useState } from 'react'
import { track } from '../../lib/analytics'
import { assistantSteps, mcpUrl } from '../../utils/aiAssistant'
import './MeetingActions.css'

/**
 * "Add CommunityOne Navigator to your AI assistant" (#2307): pick your app, copy one line, paste it where the app says.
 * Then the assistant can look up your town's meetings, decisions and agendas. Hidden until the hosted MCP address is
 * set at build time (`VITE_MCP_URL`). Copying fires `add_ai_assistant` with the app (`method`), never what was copied.
 */
export default function AddToAssistant({ url = mcpUrl() }: { url?: string | null }) {
  const [open, setOpen] = useState(false)
  const [app, setApp] = useState<string | null>(null)
  const [copied, setCopied] = useState<string | null>(null)
  if (!url) return null
  const steps = assistantSteps(url)
  const step = steps.find((s) => s.id === app)
  const copy = async (id: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text)
      setCopied(id)
      track('add_ai_assistant', { method: id })
    } catch {
      setCopied(null)
    }
  }
  return (
    <div className="ma" data-add-to-assistant="">
      <div className="ma-row">
        <button
          type="button"
          className="ma-btn"
          aria-expanded={open}
          onClick={() => {
            if (!open) track('select_content', { content_type: 'action_open', item_id: 'ai_assistant' })
            setOpen(!open)
          }}
        >
          🤖 Add to your AI assistant
        </button>
      </div>
      {open && (
        <div className="ma-panel">
          <p className="ma-note">Connect CommunityOne Navigator to your AI assistant, and ask it what your town decided, what&apos;s on the next agenda, or what was said about a topic. It reads only public records. Which app do you use?</p>
          {steps.map((s) => (
            <button key={s.id} type="button" className="ma-opt" aria-pressed={app === s.id} onClick={() => setApp(s.id)}>
              {s.app}
            </button>
          ))}
          {step && (
            <div className="ma-script" data-assistant-step={step.id}>
              <p>{step.how}</p>
              <p>
                <code style={{ overflowWrap: 'anywhere' }}>{step.copy}</code>
              </p>
              <button type="button" className="ma-opt" onClick={() => void copy(step.id, step.copy)}>
                {copied === step.id ? 'Copied ✓' : 'Copy'}
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
