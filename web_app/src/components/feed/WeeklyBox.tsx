// The weekly email in one box beside the feed (#5566): the town first, then the email address. The address is never asked for
// before a town is known, and while this server can't take one the box says so in a line.
import { useId, useState, type FormEvent } from 'react'
import { useQuery } from '@tanstack/react-query'
import { fetchNewsletterStatus } from '../../api/newsletter'
import { useAuth } from '../../contexts/AuthContext'
import { useLocation as useSavedTown } from '../../contexts/LocationContext'
import { newsletterTitle } from '../../utils/newsletter'
import { looksLikeStreetAddress, NO_STREET_ADDRESS } from '../../utils/resolvePlace'
import { TownAnswerView, townProblem, useTownFinder } from '../home/FindMyTown'
import type { HomeTown } from '../home/HomeHero'
import NewsletterSignup from '../NewsletterSignup'

const button = 'min-h-[44px] w-full rounded-full bg-[#0f766e] px-5 text-[15px] font-bold text-white hover:bg-[#115e59] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-900'
const link = 'inline-flex min-h-[44px] items-center border-0 bg-transparent p-0 text-sm font-semibold text-teal-800 underline'

/** The first question. A town found is kept as the reader's, and the box then asks for the email address. */
function AskTown({ onFound }: { onFound: () => void }) {
  const { setLocation } = useSavedTown()
  const finder = useTownFinder((loc) => {
    onFound()
    void setLocation(loc)
  })
  const id = useId()
  const [text, setText] = useState('')
  const [mistake, setMistake] = useState<string | null>(null)
  const byZip = /^\d+$/.test(text.trim())
  const submit = (e: FormEvent) => {
    e.preventDefault()
    const t = text.trim()
    const wrong = !t ? 'Type a town or a ZIP code.' : byZip && t.length !== 5 ? 'Type a 5-digit ZIP code.' : looksLikeStreetAddress(t) ? NO_STREET_ADDRESS : null
    setMistake(wrong)
    if (!wrong) void finder.look(t)
  }
  const problem = mistake ?? townProblem(finder.phase, byZip)
  return (
    <>
      <form onSubmit={submit} noValidate>
        <label htmlFor={`${id}-town`} className="block text-sm font-semibold text-stone-900">Your town or ZIP code</label>
        <input
          id={`${id}-town`}
          name="place"
          type="text"
          value={text}
          autoComplete="postal-code"
          onChange={(e) => {
            setText(e.target.value)
            setMistake(null)
            finder.reset()
          }}
          aria-invalid={problem ? true : undefined}
          aria-describedby={problem ? `${id}-problem` : undefined}
          className="mt-1 min-h-[44px] w-full rounded-xl border border-stone-500 bg-white px-3 text-base text-stone-900 focus:border-teal-700 focus:outline-none focus:ring-2 focus:ring-teal-700"
        />
        {problem && <p id={`${id}-problem`} role="alert" className="m-0 mt-1 text-sm font-semibold text-red-700">{problem}</p>}
        <button type="submit" className={`mt-2 ${button}`}>{finder.phase.step === 'looking' ? 'Finding…' : 'Next'}</button>
      </form>
      <TownAnswerView id={id} finder={finder} />
    </>
  )
}

/** Signed out, with sign-up by email switched off on this server: one line, and the way that does work. */
function NoSignUp({ town, placeId }: { town: HomeTown; placeId: string }) {
  const [open, setOpen] = useState(false)
  if (open) return <NewsletterSignup jurisdictionId={placeId} placeName={town.name} showEditionLink={false} brief asked />
  return (
    <>
      <p className="m-0 text-[15px] text-stone-800" data-testid="weekly-unavailable">Sign-up by email isn’t open yet.</p>
      <button type="button" className={link} onClick={() => setOpen(true)}>Sign in to get it</button>
    </>
  )
}

export default function WeeklyBox({ town, placeId, pending = false }: {
  town: HomeTown | null
  /** The town's record. Undefined while it loads (`pending`) and for a town we hold none of. */
  placeId: string | undefined
  pending?: boolean
}) {
  const { isAuthenticated, isLoading } = useAuth()
  // The reader has just answered with a town here, so the email field that follows takes the focus.
  const [answered, setAnswered] = useState(false)
  // The site's own sign-up reads the same answer under the same key.
  const status = useQuery({ queryKey: ['newsletter', 'status'], queryFn: fetchNewsletterStatus, staleTime: 10 * 60_000, retry: 0, enabled: !isLoading && !isAuthenticated })
  const off = !isLoading && !isAuthenticated && !status.isPending && !status.data?.available
  // The sign-up form says how often the email comes, so the line over it doesn't.
  const form = Boolean(town && placeId) && !off && !isAuthenticated
  return (
    <section id="town" className="scroll-mt-[var(--site-header-h,104px)] rounded-2xl border border-[#99f6e4] bg-[#f0fdfa] p-4" aria-labelledby="weekly-box-h" data-testid="home-weekly-box">
      <h2 id="weekly-box-h" className="m-0 font-display text-lg font-bold text-stone-900">{town ? newsletterTitle(town.name) : 'Get your town’s weekly email'}</h2>
      <p className="m-0 mb-2 mt-0.5 text-sm text-stone-700">Votes and meeting highlights{town ? ` for ${town.name}` : ''}.{!form && ' One email a week, on Mondays.'}</p>
      {!town ? (
        <AskTown onFound={() => setAnswered(true)} />
      ) : !placeId ? (
        pending ? <div className="min-h-[44px]" aria-hidden="true" /> : <p className="m-0 text-[15px] text-stone-800">We don’t have a weekly email for {town.name} yet.</p>
      ) : off ? (
        <NoSignUp key={placeId} town={town} placeId={placeId} />
      ) : (
        <NewsletterSignup key={placeId} jurisdictionId={placeId} placeName={town.name} showEditionLink={false} brief asked={!isAuthenticated} inPage takeFocus={answered} buttonLabel="Get weekly email" />
      )}
    </section>
  )
}
