import { useId, useRef, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import type { LocationData } from '../../contexts/LocationContext'
import { usePlacePick } from '../../hooks/usePlacePick'
import { track } from '../../lib/analytics'
import { answeredTown, findTown, typedZip, type TownAnswer, type TownChoice } from '../../utils/findMyTown'
import { townPath } from '../../utils/townPaths'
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

type Phase = { step: 'idle' } | { step: 'looking' } | { step: 'failed' } | { step: 'answer'; answer: Exclude<TownAnswer, { kind: 'found' }> }

/**
 * One box for an address, a city or a ZIP (#4138). It asks only when the button is pressed, keeps the town and drops what
 * was typed (#4258), and asks again only when a ZIP is split between places.
 */
export default function FindMyTown() {
  const navigate = useNavigate()
  const pickPlace = usePlacePick()
  const id = useId()
  const input = useRef<HTMLInputElement>(null)
  const [text, setText] = useState('')
  const [empty, setEmpty] = useState(false)
  const [phase, setPhase] = useState<Phase>({ step: 'idle' })
  const [answers, setAnswers] = useState<Record<string, string>>({})

  const open = (loc: LocationData) => {
    track('select_content', { content_type: 'find_my_town', item_id: loc.city ? 'city' : loc.county ? 'county' : 'state' })
    pickPlace(loc)
    navigate(townDoor(loc))
  }

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    if (phase.step === 'looking') return
    if (!text.trim()) {
      setEmpty(true)
      input.current?.focus()
      return
    }
    setPhase({ step: 'looking' })
    setAnswers({})
    try {
      const answer = await findTown(text)
      if (answer.kind === 'found') open(answer.loc)
      else setPhase({ step: 'answer', answer })
    } catch {
      setPhase({ step: 'failed' })
    }
  }

  const problem = empty
    ? 'Type an address, a city or a ZIP code.'
    : phase.step === 'failed'
      ? 'We couldn’t look that up right now. Please try again.'
      : phase.step === 'answer' && phase.answer.kind === 'none'
        ? typedZip(text)
          ? 'We couldn’t find that ZIP code. Try your city and state instead.'
          : 'We couldn’t find that place. Try a city and state, like “Tuscaloosa, AL”.'
        : null
  const answer = phase.step === 'answer' ? phase.answer : null

  return (
    <div>
      <form onSubmit={(e) => void submit(e)} noValidate data-testid="find-my-town">
        <label htmlFor={`${id}-place`} className="block text-base font-semibold text-gray-900">
          Enter your address, city or ZIP
        </label>
        <div className="mt-2 flex flex-col gap-3 sm:flex-row">
          <input
            ref={input}
            id={`${id}-place`}
            name="place"
            type="text"
            value={text}
            onChange={(e) => {
              setText(e.target.value)
              setEmpty(false)
              if (phase.step !== 'looking') setPhase({ step: 'idle' })
            }}
            autoComplete="off"
            aria-invalid={problem ? true : undefined}
            aria-describedby={`${problem ? `${id}-problem ` : ''}${id}-privacy`}
            className="min-h-[52px] w-full min-w-0 flex-1 rounded-xl border-2 border-gray-500 bg-white px-4 text-lg text-gray-900 focus:border-teal-700 focus:outline-none focus:ring-2 focus:ring-teal-700"
          />
          <button
            type="submit"
            aria-disabled={phase.step === 'looking' || undefined}
            className="min-h-[52px] shrink-0 rounded-xl bg-[#0f766e] px-7 text-lg font-bold text-white hover:bg-[#115e59] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-900"
          >
            {phase.step === 'looking' ? 'Finding…' : 'Find my town'}
          </button>
        </div>
        {problem && (
          <p id={`${id}-problem`} role="alert" className="mt-2 text-base font-semibold text-red-700">
            {problem}
          </p>
        )}
        <p id={`${id}-privacy`} className="mt-2 text-sm text-gray-700">
          We look this up once, through OpenStreetMap, to find your town. We don’t save it.
        </p>
      </form>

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
            <p className="mt-2 text-base text-gray-700">Not listed? Type your city or street address instead.</p>
          )}
        </div>
      )}
      {answer?.kind === 'ask' && (
        <div className="mt-4">
          <ZipSplitQuestions
            zip={answer.zip}
            questions={answer.lookup.questions}
            answers={answers}
            onAnswer={(layer, jurisdictionId) => {
              const next = { ...answers, [layer]: jurisdictionId }
              setAnswers(next)
              const loc = answeredTown(answer.lookup, next)
              if (loc) open(loc)
            }}
          />
        </div>
      )}
    </div>
  )
}
