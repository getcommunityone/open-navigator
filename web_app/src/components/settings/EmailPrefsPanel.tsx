/**
 * Settings → Following: the reader's email settings (#3578). How topic alerts arrive (in the Monday email, the default,
 * an email of their own on days with something new, or only on the website, #4295) and one switch for all email from CommunityOne Navigator. Only the
 * server's settings are shown; nothing while they load or if they can't be loaded.
 * Design: web_docs/docs/development/weekly-email-and-alerts-design.md (Decision 5).
 */
import { Link } from 'react-router-dom'
import { ALERTS_PATH } from '../../lib/siteAlerts'
import { useEmailPrefs, type AlertFrequency } from '../../lib/emailPrefs'
import EmailSwitch from '../EmailSwitch'

const CHOICES: { value: AlertFrequency; label: string }[] = [
  { value: 'weekly', label: 'In my Monday email' },
  { value: 'daily', label: 'In a separate email on days with something new' },
  { value: 'site', label: 'Only on this website, no email' },
]

// eslint-disable-next-line react-refresh/only-export-components
export const ALL_EMAIL_LABEL = 'Email from CommunityOne Navigator'

/** Every alert shows on the site whatever is chosen here (#4295). */
// eslint-disable-next-line react-refresh/only-export-components
export const ALSO_ON_SITE = 'Your alerts always show on this website too.'

export default function EmailPrefsPanel() {
  const e = useEmailPrefs()
  if (!e.prefs) return null
  const { alert_frequency: frequency, all_off: allOff } = e.prefs
  return (
    <section className="mb-6 rounded-lg border border-gray-200 p-4" aria-labelledby="email-prefs-heading" data-testid="email-prefs">
      <h3 id="email-prefs-heading" className="text-sm font-semibold text-gray-900 mb-3">
        Email
      </h3>
      <fieldset className="mb-3" disabled={allOff} aria-describedby={allOff ? 'email-prefs-off' : undefined}>
        <legend className="text-sm text-gray-700 mb-1">Topic alerts</legend>
        <div className="flex flex-col gap-1">
          {CHOICES.map((c) => (
            <label key={c.value} className="inline-flex items-center gap-2 text-sm text-gray-700">
              <input
                type="radio"
                name="alert-frequency"
                value={c.value}
                checked={frequency === c.value}
                aria-disabled={e.busy}
                onChange={() => {
                  if (!e.busy && frequency !== c.value) e.save({ alert_frequency: c.value })
                }}
              />
              {c.label}
            </label>
          ))}
        </div>
      </fieldset>
      <p className="mb-3 text-sm text-gray-600">
        {ALSO_ON_SITE}{' '}
        <Link to={ALERTS_PATH} className="font-medium text-teal-800 underline">
          See your alerts
        </Link>
      </p>
      <EmailSwitch
        label={ALL_EMAIL_LABEL}
        on={!allOff}
        busy={e.busy}
        error={e.error}
        onChange={(on) => e.save({ all_off: !on })}
        testId="all-email-switch"
      />
      {allOff && (
        <p id="email-prefs-off" className="mt-2 text-sm text-gray-600">
          All email is off. Your places and topics keep their own settings for when you turn it back on.
        </p>
      )}
    </section>
  )
}
