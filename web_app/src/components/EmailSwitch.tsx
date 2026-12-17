/**
 * The on/off switch for one email setting (#3577, #3578): a place's weekly email, a topic's alerts, all email. It shows
 * only the server's setting; the caller renders nothing while that is unknown.
 */
export interface EmailSwitchProps {
  /** What the switch turns on or off, in words: "Our Town Weekly for Testville by email on Mondays". */
  label: string
  on: boolean
  busy: boolean
  error: boolean
  onChange: (on: boolean) => void
  testId?: string
}

export default function EmailSwitch({ label, on, busy, error, onChange, testId }: EmailSwitchProps) {
  return (
    <div className="inline-flex flex-col items-start gap-1" data-testid={testId}>
      <div className="inline-flex items-center gap-2 text-sm text-gray-700">
        <button
          type="button"
          role="switch"
          aria-checked={on}
          aria-label={label}
          // aria-disabled, not disabled: a disabled button loses keyboard focus, and with it the new state's announcement.
          aria-disabled={busy}
          onClick={() => {
            if (!busy) onChange(!on)
          }}
          className={`relative inline-flex h-6 w-11 shrink-0 items-center rounded-full border-2 border-transparent transition-colors aria-disabled:opacity-50 ${
            on ? 'bg-[#354F52]' : 'bg-gray-300'
          }`}
        >
          <span
            aria-hidden="true"
            className={`inline-block h-5 w-5 rounded-full bg-white shadow transition-transform ${
              on ? 'translate-x-5' : 'translate-x-0'
            }`}
          />
        </button>
        <span>
          {label}: <strong>{on ? 'on' : 'off'}</strong>
        </span>
      </div>
      {error && (
        <p role="alert" className="text-sm text-red-700">
          That didn&apos;t save. Please try again.
        </p>
      )}
    </div>
  )
}
