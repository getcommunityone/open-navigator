// Concept A, Search first: one question and an address box, then an answer with numbered sources, the stories behind it,
// what's coming up and how to take part. Pattern sources: design-md/perplexity (composer, answer + sources, filter pills).
import { Link } from 'react-router-dom'
import { AddressSearch, Cite, LabFooter, LabHeader, Marked, MeetingRows, ScopeBar, TakePart, TopicPills } from './ui'
import { useLabScope } from './scope'
import { useLabStory, useLabTopics } from './topicHooks'
import { CORE_STORIES, type LabStory, type LabStoryDef } from './data'
import { fmtDate, fmtInt } from './text'
import PlaceFacts from './PlaceFacts'

interface Source {
  n: number
  href: string
  internal: boolean
  title: string
  meta: string
}

function where(s: LabStory) {
  return s.shown.level === 'national' ? 'across the United States' : s.shown.level === 'state' ? `in ${s.shown.label}` : `in ${s.shown.city}`
}

function AnswerLine({ s, sources }: { s: LabStory; sources: Source[] }) {
  if (s.status === 'loading') return <li className="c1-answer-line is-loading" aria-hidden="true" />
  if (s.status === 'error') return <li className="c1-answer-line">{s.def.label}: couldn’t be loaded right now.</li>
  const list = sources.find((x) => x.title.startsWith(s.def.label))
  const rec = s.quote ? sources.find((x) => x.href === s.quote!.href) : null
  return (
    <li className="c1-answer-line">
      <span className="c1-answer-topic">{s.def.label}</span>
      {s.count ? (
        <>
          <strong>
            {s.atLeast ? 'At least ' : ''}
            {fmtInt(s.count)}
          </strong>{' '}
          {s.countLabel} {where(s)}.{list ? <Cite n={list.n} href={list.href} label={list.title} internal={list.internal} /> : null}
          {s.widened ? <span className="c1-answer-wider"> {s.widened}.</span> : null}
          {s.quote ? (
            <span className="c1-answer-quote">
              {' '}
              In {s.quote.place.split(',')[0]}
              {s.quote.speaker ? `, ${s.quote.speaker} said` : ''}: “<Marked html={s.quote.html} />”
              {rec ? <Cite n={rec.n} href={rec.href} label={rec.title} internal={rec.internal} /> : null}
            </span>
          ) : null}
        </>
      ) : (
        <>Nothing on record {where(s)} yet.</>
      )}
      <Link className="c1-answer-more" to={s.href}>
        {s.def.kind === 'meetings' ? `Open the ${s.def.label.toLowerCase()} story` : `See the ${s.def.label.toLowerCase()} decisions`} <span aria-hidden="true">→</span>
      </Link>
    </li>
  )
}

function buildSources(stories: LabStory[]): Source[] {
  const out: Source[] = []
  for (const s of stories) {
    if (s.status !== 'ready' || !s.count) continue
    const records = s.count === 1 ? 'the 1 record' : `${s.atLeast ? 'the' : 'all'} ${fmtInt(s.count)} records`
    out.push({ n: out.length + 1, href: s.href, internal: true, title: `${s.def.label}: ${records} ${where(s)}`, meta: s.def.kind === 'meetings' ? 'CommunityOne story, from meeting transcripts' : 'CommunityOne decision search' })
    if (s.quote?.href) out.push({ n: out.length + 1, href: s.quote.href, internal: s.quote.internal, title: `${s.quote.place}${s.quote.date ? `, ${fmtDate(s.quote.date)}` : ''}`, meta: s.quote.internal ? 'Decision record' : 'Meeting recording' })
  }
  return out
}

export default function SearchFirst() {
  const { scope, sp, setPlace, setParam } = useLabScope()
  const topics = useLabTopics()
  const active = topics.byId(sp.get('topic'))
  const extra: LabStoryDef = active && !CORE_STORIES.includes(active) ? active : CORE_STORIES[0]!
  const s0 = useLabStory(CORE_STORIES[0]!, scope)
  const s1 = useLabStory(CORE_STORIES[1]!, scope)
  const s2 = useLabStory(CORE_STORIES[2]!, scope)
  const s3 = useLabStory(CORE_STORIES[3]!, scope)
  const sx = useLabStory(extra, scope)
  const core = [s0, s1, s2, s3]
  const stories = extra === CORE_STORIES[0] ? core : [sx, ...core]
  const ordered = active ? [...stories].sort((a, b) => Number(b.def.id === active.id) - Number(a.def.id === active.id)) : stories
  const sources = buildSources(ordered)
  const loading = ordered.some((s) => s.status === 'loading')
  const heading = scope.level === 'national' ? 'Across the United States' : `In ${scope.label}`

  return (
    <div className="lab-claude c1 is-search">
      <a href="#main" className="c1-skip">
        Skip to content
      </a>
      <LabHeader concept="search" scope={scope} />
      <main id="main">
        <section className="c1-hero c1-wrap is-narrow" aria-labelledby="hero-h">
          <h1 id="hero-h" className="c1-display">
            What is your local government deciding?
          </h1>
          <p className="c1-lede">Enter your address to see what came up at your council, county and school board meetings, in the words said there, with a source for every number.</p>
          <AddressSearch onPlace={(hit) => setPlace(hit.stateCode, hit.city)} />
          <TopicPills pills={topics.pills} active={active?.id ?? null} onPick={(id) => setParam('topic', active?.id === id ? null : id)} label="Jump to a topic" />
        </section>

        <section className="c1-answer c1-wrap" aria-labelledby="answer-h" aria-busy={loading || undefined}>
          <div className="c1-answer-head">
            <h2 id="answer-h" className="c1-h2">
              {heading}: what’s on the record
            </h2>
            <ScopeBar scope={scope} onPlace={(st, c) => setPlace(st, c)} />
          </div>
          <div className="c1-answer-grid">
            <ol className="c1-answer-body">
              {ordered.map((s) => (
                <AnswerLine key={s.def.id} s={s} sources={sources} />
              ))}
            </ol>
            <aside className="c1-sources" aria-labelledby="sources-h">
              <h3 id="sources-h" className="c1-h3">
                Sources
              </h3>
              {sources.length ? (
                <ol>
                  {sources.map((x) => (
                    <li key={x.n}>
                      <span className="c1-cite is-static" aria-hidden="true">
                        {x.n}
                      </span>
                      <div>
                        {x.internal ? <Link to={x.href}>{x.title}</Link> : <a href={x.href} target="_blank" rel="noreferrer">{x.title}<span className="c1-sr"> (opens in a new tab)</span></a>}
                        <p>{x.meta}</p>
                      </div>
                    </li>
                  ))}
                </ol>
              ) : (
                <p className="c1-note">{loading ? 'Gathering sources…' : 'No sources for this place yet.'}</p>
              )}
            </aside>
          </div>
        </section>

        <div className="c1-wrap c1-two">
          <MeetingRows scope={scope} />
          <PlaceFacts scope={scope} />
        </div>
        <div className="c1-wrap">
          <TakePart scope={scope} />
        </div>
      </main>
      <LabFooter />
    </div>
  )
}
