import { useEffect, useId, useRef, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import type { LocationData } from '../../contexts/LocationContext'
import { usePlacePick } from '../../hooks/usePlacePick'
import { track } from '../../lib/analytics'
import { answeredTown, findTown, type TownAnswer, type TownChoice } from '../../utils/findMyTown'
import type { ZipLookup } from '../../utils/zipLookup'
import { looksLikeStreetAddress, NO_STREET_ADDRESS } from '../../utils/resolvePlace'
import { townPath } from '../../utils/townPaths'
import { PLAIN_NAMES } from '../../utils/plainNames'
import ZipSplitQuestions from '../ZipSplitQuestions'

/** Where a found place opens: the town's own page, or the list of a state's places when only a state was typed. */
// eslint-disable-next-line react-refresh/only-export-components
export function townDoor(loc: LocationData): string {
  if (loc.jurisdiction_id) return townPath(loc.jurisdiction_id)
  const q = new URLSearchParams({ state: loc.state })
  const name = loc.city || loc.county
  if (!name) return `/jurisdictions?${q}`
  q.set('city', name)
  return `/your-town?${q}`
}

/** The question over the choices. A ZIP with no city we know is asked about honestly: many of its homes may be in one. */
// eslint-disable-next-line react-refresh/only-export-components
export function whichPlace(choices: TownChoice[], zip?: string): string {
  if (!zip) return 'Which one is yours?'
  if (choices.some((c) => c.loc.city)) return `ZIP code ${zip} can cover more than one place. Which one is home?`
  return `We don’t know which city ZIP code ${zip} is in. Type your city and state instead, or pick the county if you live outside a city.`
}

export type TownPhase =
  | { step: 'idle' }
  | { step: 'looking' }
  | { step: 'failed' }
  | { step: 'answer'; answer: Exclude<TownAnswer, { kind: 'found' }> }

/**
 * One lookup, kept apart from React so its rules are tested. The answer is used only while `current()` still holds: a
 * reader who has left the page, or asked again, is never moved to a town by an answer that came late.
 */
// eslint-disable-next-line react-refresh/only-export-components
export async function runTownLookup(
  text: string,
  on: {
    current: () => boolean
    found: (loc: LocationData) => void
    answer: (answer: Exclude<TownAnswer, { kind: 'found' }>) => void
    failed: () => void
  },
  find: typeof findTown = findTown,
): Promise<void> {
  let answer: TownAnswer
  try {
    answer = await find(text)
  } catch {
    if (on.current()) on.failed()
    return
  }
  if (!on.current()) return
  if (answer.kind === 'found') on.found(answer.loc)
  else on.answer(answer)
}

/**
 * The lookup behind the box, shared with the search box at the top of Home (#5484), so a ZIP typed in either one is
 * answered the same way: one town opens that town's page, and a split ZIP asks which side is home. `onFound` takes the town
 * in place of opening its page: the weekly email box beside the feed stays where it is and asks its next question (#5566).
 */
// eslint-disable-next-line react-refresh/only-export-components
export function useTownFinder(onFound?: (loc: LocationData) => void) {
  const navigate = useNavigate()
  const pickPlace = usePlacePick()
  const [phase, setPhase] = useState<TownPhase>({ step: 'idle' })
  const [answers, setAnswers] = useState<Record<string, string>>({})
  // Which lookup is the latest, and whether the box is still on the page.
  const latest = useRef(0)
  const mounted = useRef(true)
  useEffect(() => {
    mounted.current = true
    return () => {
      mounted.current = false
    }
  }, [])

  const open = (loc: LocationData) => {
    track('select_content', { content_type: 'find_my_town', item_id: loc.city ? 'city' : loc.county ? 'county' : 'state' })
    if (onFound) {
      setPhase({ step: 'idle' })
      onFound(loc)
      return
    }
    pickPlace(loc)
    navigate(townDoor(loc))
  }
  /**
   * Looks `text` up. It runs once per press: a second press while it is looking does nothing, and the answer says so
   * (`false`), so a caller never shows the second text beside the first one's answer.
   */
  const look = async (text: string): Promise<boolean> => {
    if (phase.step === 'looking') return false
    const mine = ++latest.current
    setPhase({ step: 'looking' })
    setAnswers({})
    await runTownLookup(text, {
      current: () => mounted.current && mine === latest.current,
      found: open,
      answer: (answer) => setPhase({ step: 'answer', answer }),
      failed: () => setPhase({ step: 'failed' }),
    })
    return true
  }
  /** The reader is typing again, so the last answer no longer fits. A lookup already running is left to finish. */
  const reset = () => setPhase((p) => (p.step === 'looking' || p.step === 'idle' ? p : { step: 'idle' }))
  /** One answer to a split ZIP's question; the town opens once every question has one. */
  const answer = (lookup: ZipLookup, layer: string, jurisdictionId: string) => {
    const next = { ...answers, [layer]: jurisdictionId }
    setAnswers(next)
    const loc = answeredTown(lookup, next)
    if (loc) open(loc)
  }
  return { phase, answers, look, open, reset, answer }
}

/** What went wrong with a lookup, in words; null when nothing did. `byZip`: the reader typed a ZIP. */
// eslint-disable-next-line react-refresh/only-export-components
export function townProblem(phase: TownPhase, byZip: boolean): string | null {
  if (phase.step === 'failed') return 'We couldn’t look that up right now. Please try again.'
  if (phase.step === 'answer' && phase.answer.kind === 'none') {
    return byZip
      ? 'We couldn’t find that ZIP code. Try your city and state instead.'
      : 'We couldn’t find that place. Try a city and state, like “Tuscaloosa, AL”.'
  }
  return null
}

/** The choices a lookup came back with: the towns a ZIP or a name fits, or the questions of a split ZIP. */
export function TownAnswerView({ id, finder }: { id: string; finder: ReturnType<typeof useTownFinder> }) {
  const { phase, answers, open, answer: onAnswer } = finder
  const answer = phase.step === 'answer' ? phase.answer : null
  return (
    <>
      {answer?.kind === 'choose' && (
        <div className="mt-4" role="group" aria-labelledby={`${id}-which`}>
          <p id={`${id}-which`} className="font-semibold text-gray-900" role="status">
            {whichPlace(answer.choices, answer.zip)}
          </p>
          <ul className="mt-2 flex flex-wrap gap-2">
            {answer.choices.map((c) => (
              <li key={c.label}>
                <button
                  type="button"
                  onClick={() => open(c.loc)}
                  className="min-h-[44px] rounded-full border border-gray-500 bg-white px-4 text-base font-semibold text-gray-900 hover:border-teal-700 hover:bg-teal-50"
                >
                  {c.label}
                </button>
              </li>
            ))}
          </ul>
          {answer.zip && answer.choices.some((c) => c.loc.city) && (
            <p className="mt-2 text-base text-gray-700">Not listed? Search by city or county instead.</p>
          )}
        </div>
      )}
      {answer?.kind === 'ask' && (
        <div className="mt-4">
          <ZipSplitQuestions
            zip={answer.zip}
            questions={answer.lookup.questions}
            answers={answers}
            onAnswer={(layer, jurisdictionId) => onAnswer(answer.lookup, layer, jurisdictionId)}
          />
        </div>
      )}
    </>
  )
}

/**
 * One box for a ZIP, or a city or county for a reader who doesn't know it (#4138). Never a street address: the town is all
 * we need (owner, #4306). It asks only when the button is pressed, and asks again only when a ZIP is split between places.
 */
export default function FindMyTown({ stacked = false }: { stacked?: boolean }) {
  const finder = useTownFinder()
  const { phase } = finder
  const id = useId()
  const input = useRef<HTMLInputElement>(null)
  const [by, setBy] = useState<'zip' | 'place'>('zip')
  const [text, setText] = useState('')
  const [mistake, setMistake] = useState<string | null>(null)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    if (phase.step === 'looking') return
    const wrong =
      by === 'zip'
        ? /^\d{5}$/.test(text) ? null : 'Type a 5-digit ZIP code.'
        : !text.trim() ? 'Type a city or county.' : looksLikeStreetAddress(text) ? NO_STREET_ADDRESS : null
    if (wrong) {
      setMistake(wrong)
      input.current?.focus()
      return
    }
    await finder.look(text)
  }

  const switchBy = () => {
    setBy(by === 'zip' ? 'place' : 'zip')
    setText('')
    setMistake(null)
    finder.reset()
    input.current?.focus()
  }

  const problem = mistake ?? townProblem(phase, by === 'zip')

  return (
    <div>
      <form onSubmit={(e) => void submit(e)} noValidate data-testid="find-my-town">
        <label htmlFor={`${id}-place`} className="block text-base font-semibold text-gray-900">
          {by === 'zip' ? 'Enter your ZIP code' : 'Enter your city or county'}
        </label>
        <div className={stacked ? 'mt-2 flex flex-col gap-3' : 'mt-2 flex flex-col gap-3 sm:flex-row'}>
          <input
            ref={input}
            id={`${id}-place`}
            name="place"
            type="text"
            value={text}
            onChange={(e) => {
              setText(by === 'zip' ? e.target.value.replace(/\D/g, '').slice(0, 5) : e.target.value)
              setMistake(null)
              finder.reset()
            }}
            inputMode={by === 'zip' ? 'numeric' : 'text'}
            autoComplete={by === 'zip' ? 'postal-code' : 'off'}
            aria-invalid={problem ? true : undefined}
            aria-describedby={`${problem ? `${id}-problem ` : ''}${id}-privacy`}
            className="min-h-[52px] w-full min-w-0 flex-1 rounded-xl border-2 border-gray-500 bg-white px-4 text-lg text-gray-900 focus:border-teal-700 focus:outline-none focus:ring-2 focus:ring-teal-700"
          />
          <button
            type="submit"
            aria-disabled={phase.step === 'looking' || undefined}
            className="min-h-[52px] shrink-0 rounded-xl bg-[#0f766e] px-7 text-lg font-bold text-white hover:bg-[#115e59] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-900"
          >
            {phase.step === 'looking' ? 'Finding…' : PLAIN_NAMES.findTown}
          </button>
        </div>
        {problem && (
          <p id={`${id}-problem`} role="alert" className="mt-2 text-base font-semibold text-red-700">
            {problem}
          </p>
        )}
        <p id={`${id}-privacy`} className="mt-2 text-sm text-gray-700">
          No street address needed. We only use this to find your town.
        </p>
        <button type="button" onClick={switchBy} disabled={phase.step === 'looking'} className="mt-1 min-h-[44px] text-left text-base font-semibold text-teal-800 underline underline-offset-4">
          {by === 'zip' ? 'Don’t know your ZIP? Search by city or county' : 'Use my ZIP code instead'}
        </button>
      </form>

      <TownAnswerView id={id} finder={finder} />
    </div>
  )
}
