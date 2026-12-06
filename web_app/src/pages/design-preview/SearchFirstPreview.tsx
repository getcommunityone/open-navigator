// Concept A: Search first (#2034). One question, one address box, then an answer column with its sources beside it.
// Patterns: Perplexity's centred composer, tonal pill row, feed column + side column; Linear's compact bar and
// hairline rows. Spec: web_docs/docs/development/design-system.md.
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
  StoryMedia,
  TopicPills,
} from './parts'
import { useNoIndex } from './previewUtils'
import { usePreviewScope, usePreviewStateCounts, usePreviewStories, usePreviewUpcoming, type PreviewStory } from './previewData'

function AnswerRow({ story }: { story: PreviewStory }) {
  return (
    <article className="c1-answer">
      <div className="c1-answer-text">
        <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
          <p className="c1-kicker">{story.eyebrow}</p>
          {story.sample && <SampleBadge />}
        </div>
        <h3 className="c1-h2" style={{ fontSize: 24 }}>
          <Link to={story.href} style={{ textDecoration: 'none' }}>
            {story.headline}
          </Link>
        </h3>
        <p className="c1-small" style={{ margin: 0 }}>
          {story.dek}
        </p>
        <Stat story={story} />
        {story.quote && (
          <figure style={{ margin: 0, display: 'grid', gap: 8 }}>
            <blockquote className="c1-quote">
              <p>{highlightSnippet(story.quote.text)}</p>
            </blockquote>
            <figcaption>
              <Citation quote={story.quote} />
            </figcaption>
          </figure>
        )}
        <Link to={story.href} className="c1-btn c1-btn-quiet" style={{ alignSelf: 'flex-start' }}>
          Explore the story <ArrowRight size={16} aria-hidden="true" />
        </Link>
      </div>
      <div className="c1-answer-media">
        <StoryMedia story={story} />
      </div>
    </article>
  )
}

export default function SearchFirstPreview() {
  useNoIndex('A · Search first')
  const scope = usePreviewScope()
  const { stories, loading } = usePreviewStories(scope)
  const upcoming = usePreviewUpcoming(scope, 5)
  const map = usePreviewStateCounts('data-centers', scope)

  return (
    <div className="c1 c1-a">
      <style>{CSS}</style>
      <PreviewStrip scope={scope} />
      <BrandBar scope={scope}>
        <Link to={`/search${scope.query()}`} className="c1-btn c1-btn-secondary c1-btn-sm">
          Search records
        </Link>
      </BrandBar>

      <main id="main-content">
        <section className="c1-a-hero" aria-labelledby="a-title">
          <div className="c1-wrap c1-a-hero-inner">
            <h1 id="a-title" className="c1-display-xl">
              What's being decided near your home?
            </h1>
            <p className="c1-lead">Your community. Your money. Your voice.</p>
            <div style={{ width: '100%', maxWidth: 680 }}>
              <AddressSearch scope={scope} hero />
              <p className="c1-search-note">We use your address once to find your city and state. We don't store it.</p>
            </div>
            <div style={{ width: '100%', maxWidth: 760 }}>
              <TopicPills scope={scope} />
            </div>
          </div>
        </section>

        <section className="c1-wrap c1-a-body" aria-labelledby="a-answers">
          <div className="c1-a-main">
            <div className="c1-section-head" style={{ marginBottom: 8 }}>
              <h2 id="a-answers" className="c1-h2">
                What local leaders are deciding
              </h2>
              <ScopeBar scope={scope} />
            </div>
            <div aria-busy={loading}>
              {stories.map((s) => (
                <AnswerRow key={s.key} story={s} />
              ))}
            </div>
          </div>

          <aside className="c1-a-side" aria-label="Upcoming meetings and places">
            <section className="c1-panel" aria-labelledby="a-upcoming">
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8, marginBottom: 12 }}>
                <h2 id="a-upcoming" className="c1-h3">
                  Upcoming meetings
                </h2>
                <span className="c1-caption">{scope.label}</span>
              </div>
              <MeetingList
                meetings={upcoming.meetings}
                loading={upcoming.loading}
                empty={`No upcoming meetings on these topics ${scope.where} yet.`}
              />
              <Link to={`/search${scope.query({ type: 'meetings' })}`} className="c1-btn c1-btn-quiet" style={{ marginTop: 8 }}>
                All meetings <ArrowRight size={16} aria-hidden="true" />
              </Link>
            </section>

            <section className="c1-panel" aria-labelledby="a-places">
              <h2 id="a-places" className="c1-h3" style={{ marginBottom: 4 }}>
                Explore by state
              </h2>
              <p className="c1-caption" style={{ margin: '0 0 12px' }}>
                Meetings that discussed data centers{map.total ? `, ${map.total.toLocaleString('en-US')} in all` : ''}.
              </p>
              {map.loading ? (
                <div className="c1-skel" style={{ height: 180 }} />
              ) : (
                <StateTileMap
                  rows={map.rows}
                  selected={scope.state}
                  onSelect={(st) => scope.setPlace(st === scope.state ? null : st)}
                  title="Meetings that discussed data centers, by state"
                  sample={map.sample}
                  compact
                />
              )}
            </section>
          </aside>
        </section>
      </main>
      <PreviewFooter asOf={upcoming.asOf} />
    </div>
  )
}

const CSS = `
.c1-a .c1-a-hero { background: radial-gradient(1200px 400px at 50% 0%, var(--c1-primary-wash), transparent 70%), var(--c1-canvas); border-bottom: 1px solid var(--c1-hairline); }
.c1-a .c1-a-hero-inner { display: flex; flex-direction: column; align-items: center; text-align: center; gap: 18px; padding-top: 72px; padding-bottom: 40px; }
.c1-a .c1-a-hero .c1-search-note { text-align: left; }
.c1-a .c1-a-hero .c1-pills { justify-content: center; }
.c1-a .c1-a-body { display: grid; grid-template-columns: minmax(0, 1fr) 360px; gap: 40px; padding-top: 40px; padding-bottom: 56px; align-items: start; }
.c1-a .c1-a-side { display: flex; flex-direction: column; gap: 20px; position: sticky; top: 72px; }
.c1-a .c1-answer { display: grid; grid-template-columns: minmax(0, 1fr) 240px; gap: 28px; padding: 28px 0; border-bottom: 1px solid var(--c1-hairline); }
.c1-a .c1-answer-text { display: flex; flex-direction: column; gap: 12px; min-width: 0; }
.c1-a .c1-answer-media .c1-card-media { border-radius: var(--c1-r-md); }
@media (max-width: 1080px) { .c1-a .c1-a-body { grid-template-columns: minmax(0, 1fr); } .c1-a .c1-a-side { position: static; display: grid; grid-template-columns: 1fr 1fr; } }
@media (max-width: 760px) { .c1-a .c1-a-side { grid-template-columns: minmax(0, 1fr); } .c1-a .c1-answer { grid-template-columns: minmax(0, 1fr); gap: 14px; } .c1-a .c1-answer-media { order: -1; } .c1-a .c1-a-hero-inner { padding-top: 44px; } }
`
