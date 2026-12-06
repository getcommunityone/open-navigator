// Concept C: Story first, with address search above the fold (#2034). An editorial lead story and three more, and an
// address box that re-scopes every story, count and meeting below it. Patterns: Ghost's kicker → headline → lead and
// three-up story cards; Perplexity's sources row; NerdWallet's label-above-figure stats; Airbnb's search pill.
// Spec: web_docs/docs/development/design-system.md.
import { Link } from 'react-router-dom'
import { ArrowRight } from 'lucide-react'
import { highlightSnippet } from '../../lib/highlight'
import {
  AddressSearch,
  BrandBar,
  Citation,
  MeetingList,
  PreviewFooter,
  PreviewStrip,
  SampleBadge,
  ScopeBar,
  ScopeSummary,
  Stat,
  StoryCard,
  StoryCardSkeleton,
  StoryMedia,
  TopicPills,
} from './parts'
import { useNoIndex } from './previewUtils'
import { usePreviewScope, usePreviewStories, usePreviewUpcoming } from './previewData'
import PlaceExplorer from './PlaceExplorer'

export default function StoryFirstPreview() {
  useNoIndex('C · Story first')
  const scope = usePreviewScope()
  const { stories, loading } = usePreviewStories(scope)
  const upcoming = usePreviewUpcoming(scope, 6)
  const [lead, ...rest] = stories

  return (
    <div className="c1 c1-c">
      <style>{CSS}</style>
      <PreviewStrip scope={scope} />
      <BrandBar scope={scope} />

      <main id="main-content">
        <section className="c1-c-masthead" aria-labelledby="c-title">
          <div className="c1-wrap c1-c-masthead-inner">
            <p className="c1-kicker">Stories from public meetings</p>
            <h1 id="c-title" className="c1-c-title">
              What's being decided near you?
            </h1>
            <p className="c1-lead c1-c-sub">
              {scope.state
                ? `Showing what's on local agendas ${scope.where}, with links to each meeting record. Change the place any time.`
                : 'Enter your address to see what your local council and county are discussing, with links to the meeting record.'}
            </p>
            <div className="c1-c-search">
              <AddressSearch scope={scope} hero label="Your address, city or ZIP code" placeholder="Address, city or ZIP code" cta="Show my area" />
              <p className="c1-search-note">We use your address once to find your area, and don't store it.</p>
              <ScopeBar scope={scope} prefix="Showing" />
            </div>
            <TopicPills scope={scope} label="Browse topics" />
          </div>
        </section>

        <section className="c1-wrap c1-c-lead" aria-labelledby="c-lead">
          {!loading && <ScopeSummary scope={scope} stories={stories} />}
          {loading || !lead ? (
            <div className="c1-c-lead-grid">
              <div className="c1-skel" style={{ aspectRatio: '16 / 10' }} />
              <div className="c1-skel" style={{ height: 320 }} />
            </div>
          ) : (
            <article className="c1-c-lead-grid">
              <Link to={lead.href} className="c1-c-lead-media" tabIndex={-1} aria-hidden="true">
                <StoryMedia story={lead} />
              </Link>
              <div className="c1-c-lead-text">
                <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
                  <p className="c1-kicker">Lead story · {lead.eyebrow}</p>
                  {lead.sample && <SampleBadge />}
                </div>
                <h2 id="c-lead" className="c1-c-lead-title">
                  <Link to={lead.href} style={{ textDecoration: 'none' }}>
                    {scope.stateLabel ? `Data centers are on the agenda across ${scope.stateLabel}.` : 'Data centers are on local agendas across the country.'}
                  </Link>
                </h2>
                <p style={{ margin: 0, fontSize: 17, lineHeight: 1.5, color: "var(--c1-body)" }}>
                  Where communities are debating new data centers, what residents said, and what local leaders decided.
                </p>
                <Stat story={lead} />
                {lead.quote && (
                  <figure style={{ margin: 0, display: 'grid', gap: 8 }}>
                    <blockquote className="c1-quote" style={{ fontSize: 17 }}>
                      <p>{highlightSnippet(lead.quote.text)}</p>
                    </blockquote>
                    <figcaption>
                      <Citation quote={lead.quote} />
                    </figcaption>
                  </figure>
                )}
                <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
                  <Link to={lead.href} className="c1-btn c1-btn-primary">
                    Explore the story <ArrowRight size={16} aria-hidden="true" />
                  </Link>
                </div>
              </div>
            </article>
          )}
        </section>

        <section className="c1-wrap c1-section" aria-labelledby="c-more" style={{ paddingTop: 28 }}>
          <h2 id="c-more" className="c1-sr">
            More stories
          </h2>
          <div className="c1-c-three">
            {loading ? [0, 1, 2].map((i) => <StoryCardSkeleton key={i} />) : rest.map((s) => <StoryCard key={s.key} story={s} />)}
          </div>
          <Link to={`/stories${scope.query()}`} className="c1-btn c1-btn-secondary c1-c-more">
            More stories <ArrowRight size={16} aria-hidden="true" />
          </Link>
        </section>

        <section className="c1-wrap c1-section" aria-labelledby="c-near">
          <div className="c1-section-head">
            <div>
              <p className="c1-kicker">Coming up</p>
              <h2 id="c-near" className="c1-h2">
                Upcoming meetings {scope.where.replace(/, /g, ',\u00a0')}
              </h2>
              <p className="c1-small" style={{ margin: '4px 0 0' }}>
                Topics: data centers and license plate cameras. Each meeting links to its official agenda.
              </p>
            </div>
            <Link to={`/search${scope.query({ type: 'meetings' })}`} className="c1-btn c1-btn-secondary c1-btn-sm">
              All upcoming meetings <ArrowRight size={14} aria-hidden="true" />
            </Link>
          </div>
          <div className="c1-panel c1-c-meetings">
            <MeetingList
              meetings={upcoming.meetings}
              loading={upcoming.loading}
              widened={upcoming.widened}
              empty={`No upcoming meetings on these topics ${scope.where} yet.`}
            />
          </div>
        </section>
        <section className="c1-c-band" aria-labelledby="c-numbers">
          <div className="c1-wrap">
            <div className="c1-section-head">
              <div>
                <p className="c1-kicker">Your place by the numbers</p>
                <h2 id="c-numbers" className="c1-h2">
                  How does {scope.city ?? scope.stateLabel ?? 'your community'} compare?
                </h2>
                <p className="c1-small" style={{ margin: '4px 0 0', maxWidth: '44em' }}>
                  Pick a measure and a year, then drill from the country to your state, county and town.
                </p>
              </div>
            </div>
            <PlaceExplorer scope={scope} />
          </div>
        </section>

      </main>
      <PreviewFooter asOf={upcoming.asOf} />
    </div>
  )
}

const CSS = `
.c1-c .c1-c-masthead { background: var(--c1-surface); border-bottom: 1px solid var(--c1-hairline); }
.c1-c .c1-c-masthead-inner { display: flex; flex-direction: column; align-items: center; text-align: center; gap: 12px; padding-top: 48px; padding-bottom: 32px; }
.c1-c .c1-c-masthead-inner > * { max-width: 760px; width: 100%; }
.c1-c .c1-c-title { text-wrap: balance; }
.c1-c .c1-c-sub { margin-inline: auto; }
.c1-c .c1-c-masthead .c1-scope, .c1-c .c1-c-masthead .c1-pills, .c1-c .c1-c-masthead .c1-pills ul { justify-content: center; }
.c1-c .c1-c-masthead .c1-pills { flex-wrap: wrap; row-gap: 6px; } .c1-c .c1-c-masthead .c1-pills-label { flex-basis: 100%; }
.c1-c .c1-c-title { font-family: var(--c1-display); font-weight: 700; font-size: clamp(30px, 4vw, 46px); line-height: 1.1; color: var(--c1-ink); margin: 0; }
.c1-c .c1-c-sub { margin: 0; max-width: 40em; }
.c1-c .c1-c-search { display: grid; gap: 8px; margin: 8px 0 4px; }
.c1-c .c1-c-lead-title { font-family: var(--c1-display); font-weight: 700; font-size: clamp(24px, 2.4vw, 32px); line-height: 1.2; margin: 0; color: var(--c1-ink); }
.c1-c .c1-c-lead { padding-top: 32px; padding-bottom: 24px; }
.c1-c .c1-c-lead-grid { display: grid; grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr); gap: 40px; align-items: start; }
.c1-c .c1-c-place { white-space: nowrap; }
.c1-c .c1-c-more { display: none; margin-top: 16px; }
.c1-c .c1-card .c1-cite-meta { flex-basis: 100%; }
.c1-c .c1-c-lead-grid { align-items: stretch; }
.c1-c .c1-c-lead-media { display: flex; }
.c1-c .c1-c-lead-media .c1-card-media { aspect-ratio: auto; min-height: 320px; max-height: 440px; width: 100%; height: 100%; }
.c1-c .c1-c-lead-media .c1-card-media { border-radius: var(--c1-r-lg); aspect-ratio: 16 / 10; }
.c1-c .c1-c-lead-media .c1-card-media .c1-media-icon svg { width: 96px; height: 96px; }
.c1-c .c1-c-lead-text { display: flex; flex-direction: column; gap: 16px; }
.c1-c .c1-c-three { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 24px; }
.c1-c .c1-c-band { background: var(--c1-sunken); border-top: 1px solid var(--c1-hairline); padding: 48px 0; }
.c1-c .c1-c-meetings .c1-meetings { align-items: start; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); column-gap: 32px; }
.c1-c .c1-c-meetings .c1-meeting:first-child { padding-top: 14px; }
@media (max-width: 760px) { .c1-c .c1-c-meetings .c1-meetings { grid-template-columns: minmax(0, 1fr); } }
@media (max-width: 1000px) { .c1-c .c1-c-masthead-inner, .c1-c .c1-c-lead-grid { grid-template-columns: minmax(0, 1fr); gap: 24px; } .c1-c .c1-c-three { gap: 16px; grid-template-columns: repeat(2, minmax(0, 1fr)); } .c1-c .c1-c-three > :last-child:nth-child(odd) { grid-column: 1 / -1; } .c1-c .c1-c-three .c1-card-media { display: none; } .c1-c .c1-c-lead-media .c1-card-media { min-height: 0; aspect-ratio: 21 / 9; height: auto; } }
@media (max-width: 640px) {
  .c1-c .c1-c-three { grid-template-columns: minmax(0, 1fr); }
  .c1-c .c1-c-three > :nth-child(n+3) { display: none; }
  .c1-c .c1-c-more { display: inline-flex; }
  .c1-c .c1-c-lead-media .c1-card-media { min-height: 0; aspect-ratio: 16 / 9; height: auto; }
  .c1-c .c1-c-meetings .c1-meeting:nth-child(n+3) { display: none; }
  .c1-c .c1-c-masthead-inner { text-align: left; align-items: stretch; gap: 10px; padding-top: 24px; }
  .c1-c .c1-c-sub { display: none; }
  .c1-c .c1-c-masthead .c1-pills { flex-wrap: nowrap; }
  .c1-c .c1-c-masthead .c1-pills-label { display: none; }
  .c1-c .c1-c-masthead .c1-pills ul { flex-wrap: nowrap !important; overflow-x: auto !important; justify-content: flex-start; -webkit-mask-image: linear-gradient(to right, #000 80%, transparent) !important; mask-image: linear-gradient(to right, #000 80%, transparent) !important; padding-right: 32px !important; }
  .c1-c .c1-c-masthead .c1-scope, .c1-c .c1-c-masthead .c1-pills, .c1-c .c1-c-masthead .c1-pills ul { justify-content: flex-start; }
  .c1-c .c1-c-lead-media .c1-card-media { aspect-ratio: 16 / 9; }
  .c1-c .c1-c-lead-media .c1-card-media.is-placeholder { display: none; } .c1-c .c1-c-masthead-inner { padding-bottom: 20px; } .c1-c .c1-c-three .c1-card-media { display: none; } .c1-c .c1-c-masthead-inner { padding-top: 20px; } .c1-c .c1-c-band { padding: 32px 0; } }
`
