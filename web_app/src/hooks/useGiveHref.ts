import { PAYPAL_DONATE_URL, ZEFFY_FORM_URL } from '../components/actions/DollarAsk'
import { useSavedState } from '../contexts/LocationContext'
import { mayAsk } from '../utils/givingStates'

/**
 * Where "Donate" goes: the header, its menu and the footer all ask here. A reader whose own town is in a state on
 * `ASK_STATES` gets our own form (#4339). Everyone else, a reader with no town known included, gets our PayPal Giving Fund
 * page, where the gift goes to a charity of its own that passes it on (owner, 2026-12-29, #5572). Our own form pays us
 * directly, so it stays in those states: many states want a charity to register before it asks their residents for money.
 */
export function useGiveHref(): string {
  const saved = useSavedState()
  return mayAsk(saved, saved) ? ZEFFY_FORM_URL : PAYPAL_DONATE_URL
}
