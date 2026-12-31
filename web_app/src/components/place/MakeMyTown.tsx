// The one button for choosing a town in the strip under a town's photo (#5803). On the page of a town that isn't the reader's
// active one it is "Make this my town" (#5524): it sets the town in this browser and, signed in, keeps it with the account
// (#5514). It turns on no email. On the reader's own town it is "Change town", which opens the site's town picker.
import { useEffect, useRef, useState } from 'react'
import { MapPinIcon } from '@heroicons/react/24/outline'
import type { PlaceIdentity } from '../../api/places'
import { afterPick } from '../../contexts/accountTown'
import { useLocation as useSavedTown } from '../../contexts/LocationContext'
import { useAccountTown, useIsActiveTown } from '../../hooks/useMyTowns'
import { ownTown, placeLocation, plainTownName, sameTown } from '../../utils/myTowns'
import { OPEN_FIND_TOWN_EVENT } from '../../utils/nextSteps'
import { TROUBLE_LINE } from '../LocationPickerDialog'

type Step = { id: string; at: 'saving' | 'kept' | 'trouble' }

/** What is drawn: the button (also while the account saves), the line that takes its place, or nothing. */
// eslint-disable-next-line react-refresh/only-export-components
export function makeMyTownView(step: Step | null, id: string, active: boolean): 'button' | 'saving' | 'kept' | 'trouble' | null {
  const at = step?.id === id ? step.at : null
  if (at === 'saving') return 'saving'
  // The line is about this town only while it is the active one: the reader may have switched since and come back.
  if (at && active) return at
  return active ? null : 'button'
}

const BUTTON = 'inline-flex min-h-[44px] items-center gap-1.5 rounded-full border border-gray-400 bg-white px-4 text-sm font-semibold text-gray-800 hover:bg-gray-50 max-sm:px-3'

export default function MakeMyTown({ place }: { place: PlaceIdentity }) {
  const { setLocation } = useSavedTown()
  const account = useAccountTown()
  const active = useIsActiveTown(place)
  const [step, setStep] = useState<Step | null>(null)
  const line = useRef<HTMLParagraphElement>(null)
  const id = place.jurisdiction_id
  const loc = placeLocation(place)
  const view = loc ? makeMyTownView(step, id, active) : null
  // The button goes once the town is saved, so the keyboard moves to the line that took its place.
  useEffect(() => {
    if (step && step.at !== 'saving') line.current?.focus()
  }, [step])
  if (!loc || !view) {
    return (
      <button type="button" onClick={() => window.dispatchEvent(new CustomEvent(OPEN_FIND_TOWN_EVENT))} data-testid="change-town" className={BUTTON}>
        <MapPinIcon className="h-4 w-4 max-sm:hidden" aria-hidden="true" />Change town
      </button>
    )
  }
  if (view === 'kept' || view === 'trouble') {
    return (
      <p ref={line} tabIndex={-1} role={view === 'trouble' ? 'alert' : 'status'} className={`flex min-h-[44px] items-center text-sm font-semibold focus:outline-none ${view === 'trouble' ? 'text-red-800' : 'text-gray-800'}`}>
        {view === 'trouble' ? TROUBLE_LINE : `${plainTownName(place.name)} is now your town.`}
      </p>
    )
  }
  const press = async () => {
    if (view === 'saving') return
    setStep({ id, at: 'saving' })
    // The account's own town comes back as the account has it: its school board is not wiped by a second save.
    const own = account !== null && sameTown(ownTown(account), { stateCode: place.state_code ?? '', name: place.name, id })
    const work = own ? setLocation({ ...account, jurisdiction_id: id }) : setLocation(loc, { withAccount: true })
    setStep({ id, at: (await afterPick(work)) === 'trouble' ? 'trouble' : 'kept' })
  }
  return (
    <button type="button" onClick={() => void press()} aria-disabled={view === 'saving' || undefined} data-testid="make-my-town" className={BUTTON}>
      <MapPinIcon className="h-4 w-4 max-sm:hidden" aria-hidden="true" />{view === 'saving' ? 'Making this my town…' : 'Make this my town'}
    </button>
  )
}
