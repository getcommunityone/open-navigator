import { useEffect, useState } from 'react'
import { canPromptInstall, isInstalled, isIOS, onInstallPromptChange, promptInstall } from '../../lib/installPrompt'
import './MeetingActions.css'

/**
 * "Add to your phone" (#2367): the browser's own install prompt where it has one; on an iPhone, where it doesn't, the
 * two taps to do it by hand. Hidden once the site runs as the installed app. The `appinstalled` event is the conversion
 * (`add_to_home_screen`, #2323).
 */
export default function AddToPhone() {
  const [can, setCan] = useState(canPromptInstall())
  const [help, setHelp] = useState(false)
  useEffect(() => onInstallPromptChange(() => setCan(canPromptInstall())), [])
  if (isInstalled()) return null
  if (can) {
    return (
      <button type="button" className="lm-chip" data-action="install" onClick={() => void promptInstall()}>
        📱 Add to your phone
      </button>
    )
  }
  if (!isIOS()) return null
  return (
    <div data-action="install-help">
      <button type="button" className="lm-chip" aria-expanded={help} onClick={() => setHelp((h) => !h)}>
        📱 Add to your phone
      </button>
      {help && <p className="sc-note">In Safari, tap Share, then “Add to Home Screen”.</p>}
    </div>
  )
}
