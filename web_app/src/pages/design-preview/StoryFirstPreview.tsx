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
  Stat,
  StateTileMap,
  StoryCard,
  StoryCardSkeleton,
  StoryMedia,
  TopicPills,
} from './parts'
import { useNoIndex } from './previewUtils'
import { usePreviewScope, usePreviewStateCounts, usePreviewStories, usePreviewUpcoming } from './previewData'

export default function StoryFirstPreview() {
  useNoIndex('C · Story first')
  const scope = usePreviewScope()
  const { stories, loading } = usePreviewStories(scope)
  const upcoming = usePreviewUpcoming(scope, 4)
  const map = usePreviewStateCounts('surveillance', scope)
  const [lead, ...rest] = stories

  return (
    <div className="c1 c1-c">
      <style>{CSS}</style>
      <PreviewStrip scope={scope} />
      <BrandBar scope={scope}>
        <Link to={`/stories${scope.query()}`} className="c1-btn c1-btn-secondary c1-btn-sm">
          All stories
        </Link>
      </BrandBar>

      <main id="main-content">
        <section className="c1-c-masthead" aria-labelledby="c-title">
          <div className="c1-wrap c1-c-masthead-inner">
            <div>
              <p className="c1-kicker">The decisions that shape your life</p>
              <h1 id="c-title" className="c1-c-title">
                Local stories, told from the public record.
              </h1>
            </div>
            <div className="c1-c-search">
              <AddressSearch scope={scope} label="Enter your address or city to personalize these stories" placeholder="Your address or city" cta="Make it local" />
              <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, flexWrap: 'wrap', marginTop: 4 }}>
                <ScopeBar scope={scope} prefix="Stories for" />
              </div>
            </div>
          </div>
        </section>

        <section className="c1-wrap c1-c-lead" aria-labelledby="c-lead">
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
                <h2 id="c-lead" className="c1-display-lg">
                  <Link to={lead.href} style={{ textDecoration: 'none' }}>
                    The data center boom is coming to America's towns.
                  </Link>
                </h2>
                <p className="c1-lead">
                  See where communities are debating new data centers, what residents said, and what local leaders decided.
                </p>
                <Stat story={lead} />
                {lead.quote && (
                  <figure style={{ margin: 0, display: 'grid', gap: 8 }}>
                    <blockquote className="c1-quote" style={{ fontFamily: 'var(--c1-display)', fontSize: 18 }}>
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
                  <Link to={`/stories${scope.query()}`} className="c1-btn c1-btn-secondary">
                    More stories
                  </Link>
                </div>
              </div>
            </article>
          )}
        </section>

        <div className="c1-wrap" style={{ padding: '8px 24px 0' }}>
          <TopicPills scope={scope} label="Trending topics" />
        </div>

        <section className="c1-wrap c1-section" aria-labelledby="c-more" style={{ paddingTop: 28 }}>
          <h2 id="c-more" className="c1-sr">
            More stories
          </h2>
          <div className="c1-c-three">
            {loading ? [0, 1, 2].map((i) => <StoryCardSkeleton key={i} />) : rest.map((s) => <StoryCard key={s.key} story={s} />)}
          </div>
        </section>

        <section className="c1-c-band" aria-labelledby="c-near">
          <div className="c1-wrap c1-c-band-grid">
            <div>
              <p className="c1-kicker">Near you</p>
              <h2 id="c-near" className="c1-h2" style={{ marginBottom: 4 }}>
                Coming up {scope.where}
              </h2>
              <p className="c1-small" style={{ margin: '0 0 16px' }}>
                Meetings with data centers or license plate cameras on the agenda.
              </p>
              <MeetingList
                meetings={upcoming.meetings}
                loading={upcoming.loading}
                empty={`No upcoming meetings on these topics ${scope.where} yet.`}
              />
            </div>
            <div className="c1-panel">
              <h2 className="c1-h3" style={{ marginBottom: 4 }}>
                Where license plate cameras came up
              </h2>
              <p className="c1-caption" style={{ margin: '0 0 12px' }}>
                Meetings by state{map.total ? `, ${map.total.toLocaleString('en-US')} in all` : ''}. Choose a state to re-scope this page.
              </p>
              {map.loading ? (
                <div className="c1-skel" style={{ aspectRatio: '12 / 8' }} />
              ) : (
                <StateTileMap
                  rows={map.rows}
                  selected={scope.state}
                  onSelect={(st) => scope.setPlace(st === scope.state ? null : st)}
                  title="Meetings that discussed license plate cameras, by state"
                  sample={map.sample}
                />
              )}
            </div>
          </div>
        </section>
      </main>
      <PreviewFooter asOf={upcoming.asOf} />
    </div>
  )
}

const CSS = `
.c1-c .c1-c-masthead { background: var(--c1-surface); border-bottom: 1px solid var(--c1-hairline); }
.c1-c .c1-c-masthead-inner { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 560px); gap: 32px; align-items: end; padding-top: 32px; padding-bottom: 24px; }
.c1-c .c1-c-title { font-family: var(--c1-display); font-weight: 700; font-size: clamp(26px, 2.6vw, 34px); line-height: 1.15; color: var(--c1-ink); margin: 6px 0 0; }
.c1-c .c1-c-lead { padding-top: 32px; padding-bottom: 24px; }
.c1-c .c1-c-lead-grid { display: grid; grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr); gap: 40px; align-items: center; }
.c1-c .c1-c-lead-media .c1-card-media { border-radius: var(--c1-r-lg); aspect-ratio: 16 / 10; }
.c1-c .c1-c-lead-media .c1-card-media .c1-media-icon svg { width: 96px; height: 96px; }
.c1-c .c1-c-lead-text { display: flex; flex-direction: column; gap: 16px; }
.c1-c .c1-c-three { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 24px; }
.c1-c .c1-c-band { background: var(--c1-sunken); border-top: 1px solid var(--c1-hairline); padding: 48px 0; }
.c1-c .c1-c-band-grid { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 40px; align-items: start; }
@media (max-width: 1000px) { .c1-c .c1-c-masthead-inner, .c1-c .c1-c-lead-grid, .c1-c .c1-c-band-grid { grid-template-columns: minmax(0, 1fr); gap: 24px; } .c1-c .c1-c-three { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 640px) { .c1-c .c1-c-three { grid-template-columns: minmax(0, 1fr); } .c1-c .c1-c-masthead-inner { padding-top: 20px; } .c1-c .c1-c-band { padding: 32px 0; } }
`
