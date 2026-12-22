import ScreenBoxes from './ScreenBoxes'
import { verdictBoxes } from '../../utils/screenBoxes'
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { useColumnFit } from './useColumnFit'
import { useScreenActive } from './ActiveScreen'
import { Link } from 'react-router-dom'
import type { ChoiceMoment, ChoiceResults, ChoiceScopes, StanceQuestion } from '../../api/stance'
import { PAUSE_NOTE, storyScopeLabel, type ScreenText, type StoryScope, type StoryScreen } from '../../utils/dataStory'
import { answerChange, optionLabel, optionTone, questionText } from '../../utils/storyQuestion'
import ChoiceBars from './ChoiceBars'
import KineticText from './KineticText'
import ScreenNav from './ScreenNav'
import PanelSkeleton from '../loading/PanelSkeleton'

/** What the three vote screens share: the question, the reader's answers and how an answer is stored. */
export interface VoteState {
  question: StanceQuestion | null
  /** The pack is still loading (no question yet). */
  loading: boolean
  /** The pack could not be loaded. */
  failed: boolean
  onRetryLoad: () => void
  /** The reader's stored answers (option ids), or null. */
  before: string | null
  after: string | null
  /** The answer being stored right now. */
  pending: { moment: ChoiceMoment; choice: string } | null
  /** The last answer that could not be stored. */
  error: { moment: ChoiceMoment; choice: string; message: string } | null
  onAnswer: (moment: ChoiceMoment, choice: string) => void
}

interface ScreenProps {
  screen: StoryScreen
  index: number
  text: ScreenText
  scope: StoryScope
  vote: VoteState
  /** The screen is the one in view (when no ActiveScreenContext says so). */
  active?: boolean
  nextLabel: string | null
  onPrev?: () => void
  onNext: () => void
}

/** A column taller than its frame scrolls on its own: Lenis must leave wheel and touch over it alone, but only then. */
function useOwnScroll() {
  const ref = useRef<HTMLDivElement>(null)
  const ref2 = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const els = [ref.current, ref2.current].filter((e): e is HTMLDivElement => e != null)
    const mark = () => els.forEach((e) => e.toggleAttribute('data-lenis-prevent', e.scrollHeight > e.clientHeight + 1))
    mark()
    if (typeof ResizeObserver === 'undefined') return
    const ro = new ResizeObserver(mark)
    els.forEach((e) => ro.observe(e))
    return () => ro.disconnect()
  })
  return [ref, ref2] as const
}

/** The answers to the story's question. An answer that is stored stays pressed, and another can still be picked. */
function Answers({ vote, moment, label, primary, describedBy }: { vote: VoteState; moment: ChoiceMoment; label: string; primary: boolean; describedBy?: string }) {
  const q = vote.question
  if (!q) return null
  const stored = moment === 'before' ? vote.before : vote.after
  const pending = vote.pending?.moment === moment ? vote.pending.choice : null
  const busy = vote.pending != null
  const error = vote.error?.moment === moment ? vote.error : null
  return (
    <>
      <div className="stance-answers stance-choices" role="group" aria-label={label} data-primary={primary ? '' : undefined}>
        {q.options.map((o, i) => (
          <button
            key={o.id}
            type="button"
            style={{ ['--i' as string]: i }}
            className={`stance-answer stance-answer-${optionTone(i)}${pending === o.id ? ' is-locked' : pending ? ' is-dim' : ''}`}
            disabled={busy}
            aria-pressed={(pending ?? stored) === o.id}
            aria-describedby={describedBy}
            data-choice={o.id}
            onClick={() => vote.onAnswer(moment, o.id)}
          >
            <span>{o.label}</span>
          </button>
        ))}
      </div>
      <p className="stance-note">{PAUSE_NOTE}</p>
      {pending && (
        <p className="folio-muted" role="status">
          Saving your answer…
        </p>
      )}
      {error && (
        <div className="stance-error" role="alert">
          <span>{error.message}</span>
          <button type="button" className="folio-btn" onClick={() => vote.onAnswer(moment, error.choice)} disabled={busy}>
            Retry
          </button>
        </div>
      )}
    </>
  )
}

/** Shown in place of the answers while the question is loading, or when it could not be loaded. The story can still be read. */
function QuestionUnavailable({ vote }: { vote: VoteState }) {
  if (vote.loading) {
    return <PanelSkeleton what="the question" minHeight={64} lines={1} />
  }
  return (
    <div className="stance-error" role="alert">
      <span>The question could not be loaded right now. You can still read on.</span>
      <button type="button" className="folio-btn" onClick={vote.onRetryLoad}>
        Try again
      </button>
    </div>
  )
}

/** The vote screens' text column on a short desktop window (#1940): what doesn't fit waits behind "More on this screen". The
 *  answers never wait. */
function useVoteColumnFit(leftRef: React.RefObject<HTMLDivElement | null>, screenId: string, activeProp: boolean | undefined) {
  const active = useScreenActive(screenId, activeProp ?? false)
  const [more, setMore] = useState(false)
  const hasMore = useColumnFit(leftRef, active, more, null)
  useEffect(() => {
    if (!active) setMore(false)
  }, [active])
  return (
    <button type="button" className="folio-link-btn stance-left-more" data-on={hasMore || more ? '' : undefined} aria-expanded={more} onClick={() => setMore((m) => !m)}>
      {more ? 'Less' : 'More on this screen'} {more ? '↑' : '↓'}
    </button>
  )
}

function Frame(p: { screen: StoryScreen; index: number; active?: boolean; single: boolean; className?: string; children: ReactNode }) {
  const active = useScreenActive(p.screen.id, p.active ?? false)
  return (
    <section
      className={`stance-panel stance-act stance-vote${p.className ? ` ${p.className}` : ''}`}
      data-panel={p.index}
      data-screen={p.screen.id}
      data-live={active ? '' : undefined}
      aria-labelledby={`story-h-${p.screen.id}`}
      aria-roledescription="screen"
      tabIndex={-1}
    >
      <span className="stance-word" aria-hidden="true">
        {p.screen.eyebrow}
      </span>
      <div className={`stance-grid${p.single ? ' is-single' : ''}`}>{p.children}</div>
    </section>
  )
}

/** The story's first screen: the question, large, with its answers. Nothing is explained first, and the reader may skip. */
export function QuestionScreen(p: ScreenProps) {
  const { vote } = p
  const [leftRef] = useOwnScroll()
  const said = optionLabel(vote.question, vote.before)
  const moreButton = useVoteColumnFit(leftRef, p.screen.id, p.active)
  return (
    <Frame screen={p.screen} index={p.index} active={p.active} single className="stance-vote-question">
      <div className="stance-left" ref={leftRef}>
        <div className="stance-card">
          <p className="stance-card-eyebrow">Before you read</p>
        </div>
        <div className="stance-head">
          <h2 className="stance-headline stance-bigq" id={`story-h-${p.screen.id}`}>
            <KineticText text={p.text.headline} />
          </h2>
        </div>
        <div className="stance-qblock">
          {vote.question ? <Answers vote={vote} moment="before" label="Your answer before reading" primary={!said} describedBy={`story-h-${p.screen.id}`} /> : <QuestionUnavailable vote={vote} />}
          {said && !vote.pending && (
            <p className="stance-yours" role="status">
              You said <b>{said}</b>. Pick another to change it.
            </p>
          )}
        </div>
        {moreButton}
        {/* #1138: the same nav as every screen; until an answer is given, "Skip" takes Next's spot. */}
        <ScreenNav
          nextLabel={p.nextLabel ?? 'Next'}
          onNext={p.onNext}
          onPrev={p.onPrev}
          primary={
            said || !vote.question ? undefined : (
              <button type="button" className="folio-link-btn stance-skip stance-next-end" onClick={p.onNext} data-nav="next">
                Skip, I'd rather read first
              </button>
            )
          }
        />
      </div>
    </Frame>
  )
}

interface VerdictProps extends ScreenProps {
  results: ChoiceResults | undefined
  resultsFailed: boolean
  /** The answer after reading was given on this visit: the results land one after another. */
  fresh: boolean
  links: { dataCenters: string; decisions: string }
}

/**
 * The last screen: the same question again. Once the reader answers, it says whether their answer changed and shows how
 * readers answered before and after, for the country, the state and the place, each withheld below the minimum sample.
 */
export function VerdictScreen(p: VerdictProps) {
  const { vote, scope } = p
  const [leftRef, rightRef] = useOwnScroll()
  const moreButton = useVoteColumnFit(leftRef, p.screen.id, p.active)
  const q = vote.question
  const answered = q != null && optionLabel(q, vote.after) != null
  const change = q ? answerChange(q, vote.before, vote.after) : null
  const label = storyScopeLabel(scope)
  const rows: Array<{ key: keyof ChoiceScopes; title: string; missing: string }> = [
    { key: 'national', title: 'Across the country', missing: '' },
    { key: 'state', title: scope.stateName ? `In ${scope.stateName}` : 'In your state', missing: 'Pick a place to see your state.' },
    {
      key: 'place',
      title: scope.city && scope.stateName ? `In ${scope.city}, ${scope.stateName}` : 'In your community',
      missing: scope.stateName ? 'Pick a city or county to see your community.' : 'Pick a place to see your community.',
    },
  ]

  return (
    <Frame screen={p.screen} index={p.index} active={p.active} single={!answered} className="stance-vote-verdict">
      <div className="stance-left" ref={leftRef}>
        <div className="stance-card">
          <p className="stance-card-eyebrow">After you read</p>
        </div>
        <div className="stance-head">
          <h2 className="stance-headline" id={`story-h-${p.screen.id}`}>
            <KineticText text={p.text.headline} />
          </h2>
        </div>
        <ScreenBoxes spec={verdictBoxes([p.results?.after.national], q?.options, vote.after, 'Across the country')} />
        <div className="stance-qblock">
          {q ? (
            <>
              <p className="stance-statement" id={`story-q-${p.screen.id}`} data-testid="verdict-question">
                {questionText(q, scope)}
              </p>
              <Answers vote={vote} moment="after" label="Your answer after reading" primary={!answered} describedBy={`story-q-${p.screen.id}`} />
            </>
          ) : (
            <QuestionUnavailable vote={vote} />
          )}
          {answered && change?.sentence && !vote.pending && (
            <p className="stance-yours stance-change" role="status" data-testid="verdict-change">
              {change.sentence}
            </p>
          )}
        </div>
        {moreButton}
        {/* #981: the statements are asked in the story itself, so the story ends here, not at a separate challenge.
            #1138: the same nav as every screen; the link to the records takes Next's spot once answered. */}
        <ScreenNav
          nextLabel={null}
          onNext={() => {}}
          onPrev={p.onPrev}
          primary={
            answered || !q ? (
              <Link className="folio-btn stance-next stance-next-end" to={p.links.dataCenters} data-primary data-nav="next">
                See every data center record <span aria-hidden="true">→</span>
              </Link>
            ) : undefined
          }
        />
        {answered && (
          <p className="stance-note stance-after-links">
            Or see <Link to={p.links.decisions}>local decisions</Link> for{' '}
            {label === 'National' ? 'the country' : label}.
          </p>
        )}
      </div>
      {answered && q && (
        <div className={`stance-right stance-reveal${p.fresh ? ' is-fresh' : ''}`} ref={rightRef} aria-live="polite" aria-atomic="false">
          {p.results ? (
            <div className="stance-reveal-body" data-testid="verdict-results">
              <p className="stance-reveal-head">How readers answered · showing {label}</p>
              {rows.map((r, k) => {
                const b = p.results!.before[r.key]
                const a = p.results!.after[r.key]
                return (
                  <div className="stance-scopeblock" key={r.key} data-scope={r.key}>
                    <p className="stance-scopeblock-title">{r.title}</p>
                    {b == null && a == null ? (
                      <p className="stance-result-none">{r.missing}</p>
                    ) : (
                      <>
                        <ChoiceBars title="Before reading" group={b} options={q.options} minSample={p.results!.min_sample} yours={vote.before} landIndex={k * 2} />
                        <ChoiceBars title="After reading" group={a} options={q.options} minSample={p.results!.min_sample} yours={vote.after} landIndex={k * 2 + 1} />
                      </>
                    )}
                  </div>
                )
              })}
              <p className="stance-note">This is how readers of this story answered. It is not a poll.</p>
            </div>
          ) : (
            <p className="folio-muted" role="status">
              {p.resultsFailed ? 'The answers could not be loaded right now.' : 'Loading how readers answered…'}
            </p>
          )}
        </div>
      )}
    </Frame>
  )
}
