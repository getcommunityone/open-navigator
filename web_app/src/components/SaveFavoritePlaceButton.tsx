/**
 * Save a place as a favorite (#2895), on the place page and in the header's place dialog.
 *
 * - Signed in: "Save" (a star) or "Saved" (hover or focus: "Remove"). At 10 saved places a save is refused by the
 *   server and the button says "You can save up to 10 places."; nothing is dropped.
 * - Signed out: the click opens the same sign-in prompt as Follow, and signing in returns to this page. Nothing is kept
 *   in the browser as a stand-in.
 * - While the reader's list is unknown (loading or an error) the button waits rather than guessing.
 */
import { useState } from 'react'
import { StarIcon as StarSolid } from '@heroicons/react/24/solid'
import { StarIcon as StarOutline } from '@heroicons/react/24/outline'
import { useAuth } from '../contexts/AuthContext'
import { findFavorite, useFavoritePlaces, type FavoriteTarget } from '../lib/favoritePlaces'
import { SIGN_IN_PROVIDERS, SignInToFollow } from './FollowTargetButton'
import { useOfferedProviders } from '../hooks/useOfferedProviders'

export interface SaveFavoritePlaceButtonProps {
  /** The place: its jurisdiction id, or the state and city the header shows. Null hides the button. */
  target: FavoriteTarget | null
  /** The place's name, for the accessible label ("Save Testville"). */
  name?: string | null
  compact?: boolean
}

/** What a click does: signed out opens the sign-in prompt; signed in saves or removes. */
// eslint-disable-next-line react-refresh/only-export-components
export function saveClickAction(signedIn: boolean, saved: boolean): 'prompt' | 'save' | 'remove' {
  if (!signedIn) return 'prompt'
  return saved ? 'remove' : 'save'
}

export default function SaveFavoritePlaceButton({ target, name, compact = false }: SaveFavoritePlaceButtonProps) {
  // #4086: only the sign-in methods set up on this site.
  const offeredProviders = useOfferedProviders(SIGN_IN_PROVIDERS, (p) => p.id)
  const { isAuthenticated, isLoading: authLoading, login } = useAuth()
  const fav = useFavoritePlaces(isAuthenticated)
  const [prompt, setPrompt] = useState(false)
  const [hover, setHover] = useState(false)
  if (!target) return null

  const saved = fav.places ? findFavorite(fav.places, target) : null
  const waiting = isAuthenticated && fav.places === null
  const who = name ? ` ${name}` : ' this place'
  const onClick = () => {
    const action = saveClickAction(isAuthenticated, saved !== null)
    if (action === 'prompt') setPrompt((p) => !p)
    else if (action === 'remove' && saved) fav.remove(saved.jurisdiction_id)
    else fav.save(target)
  }
  const word = saved ? (hover ? 'Remove' : 'Saved') : 'Save'
  const Icon = saved && !hover ? StarSolid : StarOutline
  const size = compact ? 'px-4 rounded-full text-sm min-h-[44px]' : 'px-4 py-2 rounded-lg text-sm min-h-[44px]'

  return (
    <div className="inline-flex flex-col items-start gap-2">
      <button
        type="button"
        onClick={onClick}
        disabled={authLoading || waiting || fav.busy}
        aria-pressed={isAuthenticated ? saved !== null : undefined}
        aria-label={`${saved ? 'Remove' : 'Save'}${who}${saved ? ' from your places' : ' to your places'}`}
        aria-expanded={!isAuthenticated ? prompt : undefined}
        onMouseEnter={() => setHover(true)}
        onMouseLeave={() => setHover(false)}
        onFocus={() => setHover(true)}
        onBlur={() => setHover(false)}
        className={`inline-flex items-center gap-1.5 font-semibold border border-gray-300 bg-white text-gray-800 hover:bg-gray-50 transition-colors disabled:opacity-50 disabled:cursor-not-allowed ${size}`}
        data-testid="save-favorite-place"
      >
        <Icon className={`h-4 w-4 ${saved && !hover ? 'text-amber-500' : ''}`} aria-hidden="true" />
        <span>{word}</span>
      </button>
      {fav.error && (
        <p role="alert" className="text-sm text-red-700">
          {fav.error}
        </p>
      )}
      {prompt && !isAuthenticated && (
        <SignInToFollow who={who} login={login} returnTo={window.location.href} verb="save" providers={offeredProviders} />
      )}
    </div>
  )
}
