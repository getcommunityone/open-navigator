import { ZEFFY_FORM_URL } from '../components/actions/DollarAsk'
import { useSavedState } from '../contexts/LocationContext'
import { mayAsk } from '../utils/givingStates'

/**
 * Where "Donate" goes, or null when it isn't shown (#5564). Many states want a charity to register before it asks their
 * residents for a gift, so the link shows only when the reader's own town is in a state on `ASK_STATES` (#4339). With no
 * town known we can't tell, so there is no link. The header, its menu and the footer all ask here.
 */
export function useGiveHref(): string | null {
  const saved = useSavedState()
  return mayAsk(saved, saved) ? ZEFFY_FORM_URL : null
}
