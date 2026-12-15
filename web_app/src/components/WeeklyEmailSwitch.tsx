/**
 * A followed place's weekly email switch (#3577): "This week in [place] by email on Mondays", on or off.
 *
 * Shown on the place page once the reader follows it, and in Settings → Following for every followed place. The
 * setting is the server's (`notify` on the follow); while it is unknown nothing is shown, never a guessed state. A
 * place followed before the weekly email existed shows the switch off: the reader turns it on. GA `subscribe` /
 * `unsubscribe` with `content_type=weekly_email` fire only after the server says it changed.
 * Design: web_docs/docs/development/weekly-email-and-alerts-design.md.
 */
import { useFollowNotify } from '../lib/follows'

export interface WeeklyEmailSwitchProps {
  targetId: string
  /** The place's name: "This week in Testville". */
  name?: string | null
  /** The setting, when the page already has it (Settings → Following); otherwise read from the reader's follow. */
  on?: boolean
}

// eslint-disable-next-line react-refresh/only-export-components
export function weeklyEmailLabel(name?: string | null): string {
  return `This week in ${name || 'this place'} by email on Mondays`
}

export default function WeeklyEmailSwitch({ targetId, name, on: known }: WeeklyEmailSwitchProps) {
  const n = useFollowNotify('place', targetId, { enabled: true, known })
  if (n.on === null) return null
  const label = weeklyEmailLabel(name)
  return (
    <div className="inline-flex flex-col items-start gap-1" data-testid="weekly-email-switch">
      <div className="inline-flex items-center gap-2 text-sm text-gray-700">
        <button
          type="button"
          role="switch"
          aria-checked={n.on}
          aria-label={label}
          // aria-disabled, not disabled: a disabled button loses keyboard focus, and with it the new state's announcement.
          aria-disabled={n.busy}
          onClick={() => {
            if (!n.busy) n.set(!n.on)
          }}
          className={`relative inline-flex h-6 w-11 shrink-0 items-center rounded-full border-2 border-transparent transition-colors aria-disabled:opacity-50 ${
            n.on ? 'bg-[#354F52]' : 'bg-gray-300'
          }`}
        >
          <span
            aria-hidden="true"
            className={`inline-block h-5 w-5 rounded-full bg-white shadow transition-transform ${
              n.on ? 'translate-x-5' : 'translate-x-0'
            }`}
          />
        </button>
        <span>
          {label}: <strong>{n.on ? 'on' : 'off'}</strong>
        </span>
      </div>
      {n.error && (
        <p role="alert" className="text-sm text-red-700">
          That didn&apos;t save. Please try again.
        </p>
      )}
    </div>
  )
}
