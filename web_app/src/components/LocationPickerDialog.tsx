import { useEffect, useId, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import AddressLookup from './AddressLookup'
import type { LocationData } from '../contexts/LocationContext'
import { useAuth } from '../contexts/AuthContext'
import { afterPick, type PickHow } from '../contexts/accountTown'
import { useFavoritePlaces, type FavoritePlace } from '../lib/favoritePlaces'
import { useMyTowns, useTownLocation } from '../hooks/useMyTowns'
import type { HeaderPlace } from '../utils/headerPlace'
import type { MyTown } from '../utils/myTowns'
import { newsletterTitle } from '../utils/newsletter'
import SaveFavoritePlaceButton from './SaveFavoritePlaceButton'

const TEAL_DARK = '#0f766e'

/** Why the picker opened by itself after a sign-in, and what it doesn't do (#5514). */
export const WELCOME_LINE =
  'You are signed in. Pick your town and your account opens on it, on any phone or computer. This turns on no email.'
/** The same, for a person whose browser already has a town from before the sign-in. */
export const keepLine = (town: string) =>
  `You are signed in. Keep ${town} and your account opens on it, on any phone or computer. This turns on no email.`
/** Under the ZIP box for a signed-in person, in place of "Nothing stored." */
export const KEPT_NOTE = 'Your town is kept with your account. Your ZIP is not.'
/** When the account didn't keep the town (refused, or offline). The picker stays open, and the next visit asks again. */
export const TROUBLE_LINE = 'We could not keep your town with your account. It is set on this browser. Please try again.'
/** While the account is keeping it. */
export const KEEPING_LINE = 'Keeping your town…'

interface Props {
  open: boolean
  onClose: () => void
  /** The place set now ("Tuscaloosa, AL"), or null when none is. */
  current: string | null
  /**
   * A place was picked: `lookup` from the ZIP, city or county search, `saved` from the person's saved places. An answer
   * of false means the account was asked to keep it and didn't; the picker then stays open and says so (#5514).
   */
  onPicked: (loc: LocationData, how: PickHow) => Promise<boolean> | void
  /** The current place's weekly edition ("/this-week?state=&city="), or null when no town is set (#3514). */
  thisWeekHref?: string | null
  /** The place the header shows (#2895), so a signed-in reader can save it; null when none or a whole state. */
  currentPlace?: HeaderPlace | null
  /** Opened by itself right after a sign-in (#5514): says why we ask, and offers "Not now". */
  welcome?: boolean
  /** In the welcome, with `current` naming the town this browser already has: keep it with the account. */
  onKeep?: () => Promise<boolean>
}

/** A saved place as the picker applies it (#2895): the same as picking that town in the geocoder. */
// eslint-disable-next-line react-refresh/only-export-components
export function favoriteToLocation(p: FavoritePlace): LocationData {
  return { address: p.state_code ? `${p.name}, ${p.state_code}` : p.name, state: p.state_code ?? '', county: '', city: p.name }
}

const PLACE_CHIP = 'min-h-[44px] rounded-full border border-gray-300 bg-white px-3 py-1.5 text-sm font-semibold text-gray-800 hover:bg-gray-50'

/** The reader's towns, first in the picker, from two up (#5524). The one set now is marked. */
function MyTownsPick({ towns, onPick }: { towns: readonly MyTown[]; onPick: (loc: LocationData) => void }) {
  const read = useTownLocation()
  const [failed, setFailed] = useState(false)
  if (towns.length < 2) return null
  const pick = async (id: string) => {
    setFailed(false)
    try {
      onPick(await read(id))
    } catch {
      setFailed(true)
    }
  }
  return (
    <section aria-label="My towns" className="mb-6" data-testid="picker-my-towns">
      <h3 className="text-sm font-semibold text-gray-700 mb-2">My towns</h3>
      <ul className="flex flex-wrap gap-2">
        {towns.map((t) => (
          <li key={t.id}>
            <button type="button" aria-pressed={t.active} onClick={() => void pick(t.id)} className={t.active ? 'min-h-[44px] rounded-full border border-[#0f766e] bg-[#0f766e] px-3 py-1.5 text-sm font-semibold text-white hover:bg-[#115e59]' : PLACE_CHIP}>
              {t.active && <span aria-hidden="true">✓ </span>}
              {t.name}
            </button>
          </li>
        ))}
      </ul>
      {failed && (
        <p role="alert" className="mt-2 text-sm text-red-700">
          That town could not be opened. Please try again.
        </p>
      )}
    </section>
  )
}

/** The reader's saved places, next in the picker (#2895), without the ones in My towns. Nothing while signed out, loading or unavailable. */
function SavedPlaces({ onPick, listed }: { onPick: (loc: LocationData) => void; listed: readonly MyTown[] }) {
  const { isAuthenticated } = useAuth()
  const fav = useFavoritePlaces(isAuthenticated)
  const places = (fav.places ?? []).filter((p) => listed.length < 2 || !listed.some((t) => t.id === p.jurisdiction_id))
  if (places.length === 0) return null
  return (
    <section aria-label="Your saved places" className="mb-6" data-testid="saved-places">
      <h3 className="text-sm font-semibold text-gray-700 mb-2">Your saved places</h3>
      <ul className="flex flex-wrap gap-2">
        {places.map((p) => (
          <li key={p.jurisdiction_id}>
            <button
              type="button"
              onClick={() => onPick(favoriteToLocation(p))}
              className={PLACE_CHIP}
            >
              {p.state_code ? `${p.name}, ${p.state_code}` : p.name}
            </button>
          </li>
        ))}
      </ul>
    </section>
  )
}

/**
 * The "Find your town" picker (#1179, shared since #1191): a centred dialog over the real geocoder
 * (AddressLookup → api/routes/geocode.py → Nominatim). Opened from the header's place control and the home page.
 * No place is suggested or hard-coded: any town the geocoder finds can be picked.
 */
export default function LocationPickerDialog({ open, onClose, current, onPicked, thisWeekHref = null, currentPlace = null, welcome = false, onKeep }: Props) {
  const { isAuthenticated } = useAuth()
  const { towns } = useMyTowns()
  const titleId = useId()
  const panelRef = useRef<HTMLDivElement>(null)
  const [keeping, setKeeping] = useState(false)
  const [trouble, setTrouble] = useState(false)
  useEffect(() => {
    if (open) setTrouble(false)
  }, [open])
  // A pick or Keep closes the picker once the account has the town (#5514). When the account didn't keep it, the
  // picker stays open and says so, and the next visit asks again.
  const settle = async (work: Promise<boolean> | void) => {
    setTrouble(false)
    setKeeping(true)
    const next = await afterPick(work)
    setKeeping(false)
    if (next === 'close') onClose()
    else setTrouble(true)
  }

  // Escape closes; Tab is trapped; focus moves into the dialog on open and back to whatever opened it on close.
  useEffect(() => {
    if (!open) return
    const opener = document.activeElement as HTMLElement | null
    // Modal: the page behind doesn't scroll, and Tab stays inside the dialog.
    const prevOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.stopPropagation()
        onClose()
        return
      }
      if (e.key !== 'Tab' || !panelRef.current) return
      const nodes = Array.from(
        panelRef.current.querySelectorAll<HTMLElement>('a[href], button:not([disabled]), input:not([disabled]), select, textarea, [tabindex]:not([tabindex="-1"])'),
      )
      if (nodes.length === 0) return
      const first = nodes[0]!
      const last = nodes[nodes.length - 1]!
      const inside = panelRef.current.contains(document.activeElement)
      if (e.shiftKey && (document.activeElement === first || !inside)) {
        e.preventDefault()
        last.focus()
      } else if (!e.shiftKey && (document.activeElement === last || !inside)) {
        e.preventDefault()
        first.focus()
      }
    }
    document.addEventListener('keydown', onKey, true)
    const raf = requestAnimationFrame(() => {
      // In the welcome, focus starts on Keep, or on the ZIP box: never on Close, where a stray Enter would dismiss it.
      const first = panelRef.current?.querySelector<HTMLElement>(
        welcome ? '[data-testid="town-step-keep"], input' : 'input, button, [href], [tabindex]:not([tabindex="-1"])',
      )
      first?.focus()
    })
    return () => {
      document.removeEventListener('keydown', onKey, true)
      document.body.style.overflow = prevOverflow
      cancelAnimationFrame(raf)
      if (opener && document.contains(opener)) opener.focus()
    }
  }, [open, onClose, welcome])

  if (!open) return null
  return (
    <div
      className="fixed inset-0 bg-black/50 z-[70] flex items-center justify-center p-4"
      onClick={onClose}
      style={{ animation: 'fadeIn 150ms ease' }}
    >
      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        className="bg-white rounded-2xl shadow-2xl p-6 sm:p-8 max-w-2xl w-full text-left max-h-[calc(100dvh-2rem)] overflow-y-auto overscroll-contain"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between mb-4">
          <h2 id={titleId} className="text-2xl font-bold" style={{ color: TEAL_DARK, fontFamily: 'Playfair Display, Georgia, serif' }}>
            {welcome ? (current ? `Keep ${current}?` : 'Pick your town') : current ? 'Change your location' : 'Find your community'}
          </h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
            className="hover:bg-stone-100"
            style={{ padding: 8, borderRadius: 10, border: 'none', background: 'none', color: '#78716c', fontSize: 20, cursor: 'pointer', lineHeight: 1 }}
          >
            ✕
          </button>
        </div>
        <p className="text-gray-600 mb-6" data-testid={welcome ? 'town-step-why' : undefined}>
          {welcome
            ? current
              ? keepLine(current)
              : WELCOME_LINE
            : current
              ? `Currently set to ${current}. Enter another ZIP code, city or county to change it.`
              : 'Enter your ZIP code to see the meetings, votes, spending, and debates near you.'}
        </p>
        {trouble && (
          <p role="alert" data-testid="town-step-trouble" className="mb-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm font-semibold text-red-800">
            {TROUBLE_LINE}
          </p>
        )}
        {keeping && (
          <p role="status" data-testid="town-step-keeping" className="mb-4 text-sm font-semibold text-gray-700">
            {KEEPING_LINE}
          </p>
        )}
        {welcome && current && onKeep && (
          <p className="mb-5">
            <button
              type="button"
              onClick={() => void settle(onKeep())}
              disabled={keeping}
              data-testid="town-step-keep"
              className="min-h-11 w-full rounded-lg bg-[#0f766e] px-4 text-base font-semibold text-white hover:bg-[#115e59] disabled:opacity-60"
            >
              Keep {current}
            </button>
            <span className="mt-4 block text-sm font-semibold text-gray-700">Or pick another town:</span>
          </p>
        )}
        {!welcome && current && thisWeekHref && (
          <p className="mb-4">
            <Link to={thisWeekHref} onClick={onClose} className="font-semibold text-[#1d6b5f] hover:underline" data-testid="this-week-link">
              {newsletterTitle(current)}
            </Link>
          </p>
        )}
        {!welcome && currentPlace?.city && (
          <div className="mb-4">
            <SaveFavoritePlaceButton
              target={{ state_code: currentPlace.stateCode, city: currentPlace.city }}
              name={current}
              compact
            />
          </div>
        )}
        <MyTownsPick towns={towns} onPick={(loc) => void settle(onPicked(loc, 'saved'))} />
        <SavedPlaces listed={towns} onPick={(loc) => void settle(onPicked(loc, 'saved'))} />
        <AddressLookup
          storedNote={isAuthenticated ? KEPT_NOTE : undefined}
          onLocationFound={(loc) => void settle(onPicked(loc, 'lookup'))}
        />
        {welcome && (
          <p className="mt-4 text-center">
            <button
              type="button"
              onClick={onClose}
              data-testid="town-step-not-now"
              className="min-h-11 rounded-lg px-4 text-sm font-semibold text-[#1d6b5f] underline hover:bg-stone-100"
            >
              Not now
            </button>
          </p>
        )}
      </div>
    </div>
  )
}
