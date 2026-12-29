// "Make this my town" on the page of a town that isn't the reader's (#5524). It sets the town in this browser and, signed
// in, keeps it with the account (#5514). It turns on no email.
import { useEffect, useRef, useState } from 'react'
import { MapPinIcon } from '@heroicons/react/24/outline'
import type { PlaceIdentity } from '../../api/places'
import { useLocation as useSavedTown } from '../../contexts/LocationContext'
import { useIsActiveTown } from '../../hooks/useMyTowns'
import { placeLocation } from '../../utils/myTowns'
import { TROUBLE_LINE } from '../LocationPickerDialog'

export default function MakeMyTown({ place }: { place: PlaceIdentity }) {
  const { setLocation } = useSavedTown()
  const active = useIsActiveTown(place)
  const [said, setSaid] = useState<{ id: string; line: string; trouble: boolean } | null>(null)
  const line = useRef<HTMLParagraphElement>(null)
  const now = said?.id === place.jurisdiction_id ? said : null
  // The button goes once pressed, so the keyboard moves to the line that took its place.
  useEffect(() => {
    if (now) line.current?.focus()
  }, [now])
  const loc = placeLocation(place)
  if (now) {
    return (
      <p ref={line} tabIndex={-1} role={now.trouble ? 'alert' : 'status'} className={`flex min-h-[44px] items-center text-sm font-semibold focus:outline-none ${now.trouble ? 'text-red-800' : 'text-gray-800'}`}>
        {now.line}
      </p>
    )
  }
  if (active || !loc) return null
  const press = async () => {
    const kept = await setLocation(loc, { withAccount: true })
    setSaid({ id: place.jurisdiction_id, trouble: !kept, line: kept ? `${place.name} is now your town.` : TROUBLE_LINE })
  }
  return (
    <button type="button" onClick={() => void press()} data-testid="make-my-town" className="inline-flex min-h-[44px] items-center gap-1.5 rounded-full border border-gray-400 bg-white px-4 text-sm font-semibold text-gray-800 hover:bg-gray-50">
      <MapPinIcon className="h-4 w-4" aria-hidden="true" />Make this my town
    </button>
  )
}
