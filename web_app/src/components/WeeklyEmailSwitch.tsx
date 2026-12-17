/**
 * A followed place's weekly email switch (#3577): "Our Town Weekly for [place] by email on Mondays", on or off.
 *
 * Shown on the place page once the reader follows it, and in Settings → Following for every followed place. The
 * setting is the server's (`notify` on the follow); while it is unknown nothing is shown, never a guessed state. A
 * place followed before the weekly email existed shows the switch off: the reader turns it on. GA `subscribe` /
 * `unsubscribe` with `content_type=weekly_email` fire only after the server says it changed.
 * Design: web_docs/docs/development/weekly-email-and-alerts-design.md.
 */
import { useFollowNotify } from '../lib/follows'
import { newsletterFor } from '../utils/newsletter'
import EmailSwitch from './EmailSwitch'

export interface WeeklyEmailSwitchProps {
  targetId: string
  /** The place's name: "Our Town Weekly for Testville". */
  name?: string | null
  /** The setting, when the page already has it (Settings → Following); otherwise read from the reader's follow. */
  on?: boolean
}

// eslint-disable-next-line react-refresh/only-export-components
export function weeklyEmailLabel(name?: string | null): string {
  return `${newsletterFor(name)} by email on Mondays`
}

export default function WeeklyEmailSwitch({ targetId, name, on: known }: WeeklyEmailSwitchProps) {
  const n = useFollowNotify('place', targetId, { enabled: true, known })
  if (n.on === null) return null
  return (
    <EmailSwitch
      label={weeklyEmailLabel(name)}
      on={n.on}
      busy={n.busy}
      error={n.error}
      onChange={n.set}
      testId="weekly-email-switch"
    />
  )
}
