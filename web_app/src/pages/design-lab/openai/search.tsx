// Concept A, Search first (#2115): an address leads to an answer about the place, every line with its numbered source.
import { Link, useSearchParams } from 'react-router-dom'
import Shell from './Shell'
import { AddressSearch, Marked, ScopeChip, SectionHead, Skeleton, TopicPills } from './parts'
import { countedFor, scopeName, scopeQuery, useLabScope } from './scope'
import { storyDef, useDecisionList, useStoryFigure, useTopicRecords, type StoryDef, type StoryFigure } from './data'
import { countLabel, storyHref, useStoryFigures } from './figures'
import { Evidence, ScopeLine, StoryCard, TakePart, UpcomingMeetings } from './sections'
import PlaceFacts from './PlaceFacts'
import { fmtDate, plural } from './text'

export default function SearchConcept() {
  const { scope, setScope } = useLabScope()
  const [sp, setSp] = useSearchParams()
  const topic = storyDef(sp.get('topic'))
  const figures = useStoryFigures(scope)
  const setTopic = (k: string) =>
    setSp(
      (prev) => {
        const n = new URLSearchParams(prev)
        if (n.get('topic') === k) n.delete('topic')
        else n.set('topic', k)
        return n
      },
      { preventScrollReset: true },
    )
  const numbersHref = `/design-lab/openai/map${scopeQuery(scope, { view: 'numbers' })}`
  const place = scope.level === 'national' ? 'the United States' : scopeName(scope)
  return (
    <Shell concept="search" scope={scope} title="Search first">
      <section className="border-b border-stone-200 bg-white">
        <div className="lo-wrap py-10 md:py-14">
          <div className="mx-auto max-w-[720px]">
            <h1 className="lo-display m-0 text-center text-4xl font-bold leading-tight md:text-5xl">What is your local government deciding?</h1>
            <p className="m-0 mx-auto mt-3 max-w-[560px] text-center text-lg text-stone-700">
              Type an address or a city. We answer from meeting recordings, decision records and the Census, and show every source.
            </p>
            <div className="mt-6">
              <AddressSearch size="lg" label="Search by address or city" onFound={(p) => setScope(p.stateCode, p.city)} />
            </div>
            <div className="mt-4 flex flex-wrap items-center justify-center gap-3">
              <ScopeChip scope={scope} onChange={setScope} prefix="Answering for" />
            </div>
            <div className="mt-4">
              <p className="lo-eyebrow m-0 mb-2 text-center">Or ask about a topic</p>
              <TopicPills active={topic?.key ?? null} onPick={setTopic} label="Ask about a topic" />
            </div>
          </div>
        </div>
      </section>

      <div className="lo-wrap mt-10 grid gap-12">
        {topic ? <TopicAnswer def={topic} scope={scope} onClear={() => setTopic(topic.key)} /> : <Overview figures={figures} place={place} />}
        <UpcomingMeetings scope={scope} />
        <PlaceFacts scope={scope} explorerHref={numbersHref} />
        <TakePart scope={scope} numbersHref={numbersHref} />
      </div>
    </Shell>
  )
}

/** The answer for a place with no topic asked: one line per story, each numbered to its source. */
function Overview({ figures, place }: { figures: StoryFigure[]; place: string }) {
  const sourced = figures.filter((f) => f.evidence)
  return (
    <section aria-labelledby="lo-answer-h" className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_320px]">
      <div className="min-w-0">
        <SectionHead eyebrow="The answer" title={`What’s on the record ${figures.some((f) => f.shown.level !== f.asked.level) ? 'near' : 'for'} ${place}`} id="lo-answer-h" />
        <ol className="m-0 grid list-none gap-6 p-0">
          {figures.map((f) => {
            const n = sourced.indexOf(f) + 1
            const c = countLabel(f)
            return (
              <li key={f.def.key} className="border-t border-stone-200 pt-5">
                <h3 className="lo-eyebrow m-0">{f.def.title}</h3>
                {f.status === 'loading' ? (
                  <div className="mt-2 grid gap-2" aria-busy="true">
                    <Skeleton h={22} w="70%" />
                    <Skeleton h={48} />
                  </div>
                ) : f.status === 'error' || f.count == null ? (
                  <p className="lo-empty mt-2">This count isn’t available right now.</p>
                ) : (
                  <div className="mt-2 grid gap-3">
                    <p className="m-0 text-xl leading-snug">
                      <strong className="lo-count">{c.n}</strong> {c.label}.
                      {n > 0 && (
                        <a href={`#lo-src-${n}`} className="lo-cite-n ml-2 align-middle no-underline" aria-label={`Source ${n}`}>
                          {n}
                        </a>
                      )}
                    </p>
                    <ScopeLine f={f} />
                    <Evidence f={f} />
                    <p className="m-0">
                      <Link to={storyHref(f)} className="lo-link text-sm font-semibold">
                        {f.def.kind === 'topic' ? `Open the ${f.def.title.toLowerCase()} story` : `See every ${f.def.noun} decision`} <span aria-hidden="true">→</span>
                      </Link>
                    </p>
                  </div>
                )}
              </li>
            )
          })}
        </ol>
      </div>
      <aside aria-labelledby="lo-src-h" className="lg:sticky lg:top-24 lg:self-start">
        <div className="lo-card p-4">
          <h3 id="lo-src-h" className="m-0 text-base font-bold">
            Sources
          </h3>
          {sourced.length === 0 ? (
            <p className="m-0 mt-2 text-sm text-stone-600">Sources appear here as the answer loads.</p>
          ) : (
            <ol className="m-0 mt-3 grid list-none gap-3 p-0">
              {sourced.map((f, i) => (
                <li key={f.def.key} id={`lo-src-${i + 1}`} className="grid grid-cols-[24px_1fr] gap-2 text-sm">
                  <span className="lo-cite-n" aria-hidden="true">
                    {i + 1}
                  </span>
                  <span>
                    <a className="lo-link font-semibold" href={f.evidence!.href} target={f.evidence!.href.startsWith('http') ? '_blank' : undefined} rel="noreferrer">
                      {f.evidence!.sourceLabel}, {f.evidence!.place}
                      {f.evidence!.href.startsWith('http') && <span className="lo-sr"> (opens in a new tab)</span>}
                    </a>
                    <span className="block text-stone-600">
                      {f.def.title}
                      {f.evidence!.date ? ` · ${fmtDate(f.evidence!.date, true)}` : ''}
                    </span>
                  </span>
                </li>
              ))}
            </ol>
          )}
          <p className="m-0 mt-4 border-t border-stone-200 pt-3 text-xs text-stone-600">
            Counts are records we hold, not every meeting held. Quotes are verbatim, with filler words like “um” removed.
          </p>
        </div>
      </aside>
    </section>
  )
}

/** A topic asked: its figure, then each matching record with its highlighted passage. */
function TopicAnswer({ def, scope, onClear }: { def: StoryDef; scope: ReturnType<typeof useLabScope>['scope']; onClear: () => void }) {
  const f = useStoryFigure(def, scope)
  return (
    <section aria-labelledby="lo-topic-h" className="grid gap-8 lg:grid-cols-[360px_minmax(0,1fr)]">
      <div>
        <SectionHead
          eyebrow="The answer"
          title={def.title}
          id="lo-topic-h"
          aside={
            <button type="button" className="lo-btn lo-btn-quiet lo-btn-sm" onClick={onClear}>
              All topics
            </button>
          }
        />
        <StoryCard f={f} />
      </div>
      <div className="min-w-0">
        <h3 className="m-0 text-lg font-bold">Where it came up</h3>
        <p className="m-0 mt-1 text-sm text-stone-600">{countedFor(f.shown)}. Each record shows the passage that matched, with the matched words highlighted.</p>
        {def.kind === 'topic' ? <MeetingRecords def={def} f={f} /> : <DecisionRecords def={def} f={f} />}
      </div>
    </section>
  )
}

function MeetingRecords({ def, f }: { def: StoryDef; f: StoryFigure }) {
  const q = useTopicRecords(def, f.shown)
  if (q.isPending) return <Skeleton h={200} className="mt-4" />
  if (q.isError) return <p className="lo-empty mt-4">These records aren’t available right now.</p>
  const rows = q.data ?? []
  if (!rows.length) return <p className="lo-empty mt-4">No meeting passages on {def.noun} are on record for this place yet.</p>
  return (
    <ol className="m-0 mt-3 grid list-none gap-0 p-0">
      {rows.map((r) => (
        <li key={r.id} className="border-t border-stone-200 py-4">
          <p className="m-0 text-sm text-stone-600">
            {r.place}
            {r.date ? ` · ${fmtDate(r.date, true)}` : ''}
            {r.speaker ? ` · ${r.speaker}` : ''}
          </p>
          <p className="m-0 mt-1 text-stone-900">
            “{r.quote.midStart ? '…' : ''}
            <Marked text={r.quote.text} />”
          </p>
          <a className="lo-cite mt-2" href={r.href} target="_blank" rel="noreferrer">
            Meeting recording <span aria-hidden="true">↗</span>
            <span className="lo-sr"> (opens in a new tab)</span>
          </a>
        </li>
      ))}
    </ol>
  )
}

function DecisionRecords({ def, f }: { def: StoryDef; f: StoryFigure }) {
  const d = useDecisionList(def.query!, f.asked)
  if (d.status === 'loading') return <Skeleton h={200} className="mt-4" />
  if (d.status === 'error') return <p className="lo-empty mt-4">These records aren’t available right now.</p>
  if (!d.rows.length) return <p className="lo-empty mt-4">No decision record mentions {def.noun} here yet.</p>
  return (
    <>
      <p className="m-0 mt-2 text-sm text-stone-600">Showing {plural(d.rows.length, 'decision')} whose text matches “{def.query}” as whole words.</p>
      <ol className="m-0 mt-2 grid list-none gap-0 p-0">
        {d.rows.map((r) => (
          <li key={r.href} className="border-t border-stone-200 py-4">
            <p className="m-0 text-sm text-stone-600">
              {r.place}
              {r.date ? ` · ${fmtDate(r.date, true)}` : ''}
            </p>
            <h4 className="m-0 mt-0.5 text-base font-semibold">{r.title}</h4>
            <p className="m-0 mt-1 text-stone-800">
              <Marked text={r.snippet} />
            </p>
            <div className="mt-2 flex flex-wrap gap-2">
              <Link className="lo-cite" to={r.href}>
                Decision record <span aria-hidden="true">→</span>
              </Link>
              {r.videoHref && (
                <a className="lo-cite" href={r.videoHref} target="_blank" rel="noreferrer">
                  Meeting recording <span aria-hidden="true">↗</span>
                  <span className="lo-sr"> (opens in a new tab)</span>
                </a>
              )}
            </div>
          </li>
        ))}
      </ol>
    </>
  )
}

