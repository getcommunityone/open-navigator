// Concept C, Story first (#2115): an editorial lead story with its live stance map, then data stories, all personalized by
// the address search above the fold.
import { Link } from 'react-router-dom'
import Shell from './Shell'
import StanceMap from './StanceMap'
import PlaceFacts from './PlaceFacts'
import { AddressSearch, ScopeChip, SectionHead, Skeleton, TopicPills } from './parts'
import { scopeName, scopeQuery, useLabScope } from './scope'
import { storyHref, useStoryFigures } from './figures'
import { Evidence, ScopeLine, StoryCard, TakePart, UpcomingMeetings } from './sections'
import { fmtInt } from './text'
import type { StoryFigure } from './data'

const MAP_SLUG: Record<string, string> = { 'data-centers': 'data-centers', flock: 'license-plate-readers' }

/** The lead: of the two topics with a stance map, the one with more meetings in the scope shown. */
function pickLead(figures: StoryFigure[]): StoryFigure | null {
  const topics = figures.filter((f) => f.def.kind === 'topic')
  if (topics.some((f) => f.status === 'loading')) return null
  return [...topics].sort((a, b) => (b.count ?? -1) - (a.count ?? -1))[0] ?? null
}

export default function StoriesConcept() {
  const { scope, setScope } = useLabScope()
  const figures = useStoryFigures(scope)
  const lead = pickLead(figures)
  const rest = lead ? figures.filter((f) => f !== lead) : figures.slice(1)
  const numbersHref = `/design-lab/openai/map${scopeQuery(scope, { view: 'numbers' })}`
  const place = scope.level === 'national' ? 'the United States' : scopeName(scope)
  return (
    <Shell concept="stories" scope={scope} title="Story first">
      <section aria-label="Personalize" className="border-b border-stone-200 bg-white">
        <p className="lo-wrap m-0 pt-5 text-base text-stone-700">
          <span className="lo-display text-lg font-bold text-stone-900">What your local government is deciding,</span> told from the public record:
          meeting transcripts, decision records and official agendas.
        </p>
        <div className="lo-wrap grid gap-3 py-4 md:grid-cols-[minmax(0,1fr)_auto] md:items-center">
          <AddressSearch label="Make these stories about your area" placeholder="Your address or city" onFound={(p) => setScope(p.stateCode, p.city)} />
          <div className="md:pt-1">
            <ScopeChip scope={scope} onChange={setScope} prefix="Stories for" />
          </div>
        </div>
        <div className="lo-wrap pb-5">
          <TopicPills label="Topics" hrefFor={(k) => (MAP_SLUG[k] || ['short-term-rentals', 'guns', 'water-fluoridation', 'pickleball'].includes(k) ? `/stories/${MAP_SLUG[k] ?? k}${scopeQuery(scope)}` : `/search${scopeQuery(scope, { q: k === 'taxes' ? 'property tax' : 'healthcare' })}`)} />
        </div>
      </section>

      <article aria-labelledby="lo-lead-h" className="border-b border-stone-200 bg-white">
        <div className="lo-wrap grid gap-8 py-10 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
          {!lead ? (
            <div className="grid gap-4" aria-busy="true">
              <Skeleton h={14} w="30%" />
              <Skeleton h={96} />
              <Skeleton h={120} />
              <h1 id="lo-lead-h" className="lo-sr">
                Lead story, loading
              </h1>
            </div>
          ) : (
            <div className="grid content-start gap-5">
              <p className="lo-eyebrow m-0">Lead story · {lead.def.title}</p>
              <h1 id="lo-lead-h" className="lo-display m-0 text-4xl font-bold leading-[1.1] md:text-[44px]">
                {lead.count != null
                  ? `${lead.def.title} came up at ${fmtInt(lead.count)} public ${lead.count === 1 ? 'meeting' : 'meetings'}${lead.shown.level === 'national' ? '' : ` in ${scopeName(lead.shown)}`}`
                  : `${lead.def.title} at public meetings`}
              </h1>
              <ScopeLine f={lead} />
              <Evidence f={lead} size="lg" />
              <div className="flex flex-wrap gap-3">
                <Link to={storyHref(lead)} className="lo-btn lo-btn-primary">
                  Read the full story <span aria-hidden="true">→</span>
                </Link>
                <a href="#meetings" className="lo-btn lo-btn-quiet">
                  Meetings coming up
                </a>
              </div>
            </div>
          )}
          <div className="min-w-0">
            <p className="lo-eyebrow m-0 mb-2">Where people spoke, read from meeting transcripts</p>
            {lead ? (
              <StanceMap
                key={lead.def.key}
                topic={MAP_SLUG[lead.def.key]!}
                stateCode={scope.stateCode}
                city={scope.city}
                hrefForState={(code) => `/design-lab/openai/stories?state=${encodeURIComponent(code)}`}
                onPickState={(code) => setScope(code, null)}
                onPickCity={(c) => setScope(scope.stateCode, c)}
                stacked
              />
            ) : (
              <Skeleton h={360} />
            )}
          </div>
        </div>
      </article>

      <div className="lo-wrap mt-10 grid gap-12">
        <section aria-labelledby="lo-more-h">
          <SectionHead eyebrow="Data stories" title={`More on the record ${rest.some((f) => f.shown.level !== scope.level) ? 'near' : 'for'} ${place}`} id="lo-more-h" />
          <div className="grid gap-4 md:grid-cols-3">
            {rest.map((f) => (
              <StoryCard key={f.def.key} f={f} />
            ))}
          </div>
          <p className="m-0 mt-3 text-sm text-stone-600">
            Each figure says where it was counted. Counts are the records we hold, not every meeting held.
          </p>
        </section>
        <UpcomingMeetings scope={scope} />
        <PlaceFacts scope={scope} explorerHref={numbersHref} />
        <TakePart scope={scope} numbersHref={numbersHref} />
      </div>
    </Shell>
  )
}
