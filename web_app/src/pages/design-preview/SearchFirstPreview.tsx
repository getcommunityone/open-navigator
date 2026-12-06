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
  ScopeSummary,
  Stat,
  StoryMedia,
  TopicPills,
} from './parts'
import { useNoIndex } from './previewUtils'
import PlaceExplorer from './PlaceExplorer'
import { usePreviewScope, usePreviewStories, usePreviewUpcoming, type PreviewStory } from './previewData'

function AnswerRow({ story, compact }: { story: PreviewStory; compact?: boolean }) {
  return (
    <article className={`c1-answer${compact ? ' is-compact' : ''}`}>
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

  return (
    <div className="c1 c1-a">
      <style>{CSS}</style>
      <PreviewStrip scope={scope} />
      <BrandBar scope={scope} />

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
            {!loading && <ScopeSummary scope={scope} stories={stories} />}
            <div aria-busy={loading}>
              {stories.map((s, i) => (
                <AnswerRow key={s.key} story={s} compact={i > 0} />
              ))}
            </div>
            <Link to={`/stories${scope.query()}`} className="c1-btn c1-btn-secondary c1-a-more">
              More stories <ArrowRight size={16} aria-hidden="true" />
            </Link>
          </div>

          <aside className="c1-a-side" aria-label="Upcoming meetings and ways to take part">
            <section className="c1-panel" aria-labelledby="a-upcoming">
              <h2 id="a-upcoming" className="c1-h3">
                Upcoming meetings · {scope.label}
              </h2>
              <p className="c1-caption" style={{ margin: '4px 0 12px' }}>
                Soonest first: meetings with data centers or license plate cameras on the agenda.
              </p>
              <MeetingList
                meetings={upcoming.meetings}
                loading={upcoming.loading}
                widened={upcoming.widened}
                empty={`No upcoming meetings on these topics ${scope.where} yet.`}
              />
              <Link to={`/search${scope.query({ type: 'meetings' })}`} className="c1-btn c1-btn-quiet" style={{ marginTop: 8 }}>
                All meetings <ArrowRight size={16} aria-hidden="true" />
              </Link>
            </section>

            <section className="c1-panel" aria-labelledby="a-act" style={{ order: upcoming.sample ? -1 : 0 }}>
              <h2 id="a-act" className="c1-h3">
                Take part
              </h2>
              <ul className="c1-a-act">
                <li>
                  <Link to={`/search${scope.query({ type: 'meetings' })}`}>
                    <strong>Find a meeting to attend</strong>
                    <span>Agendas and livestreams {scope.where}</span>
                  </Link>
                </li>
                <li>
                  <Link to={`/topics${scope.query()}`}>
                    <strong>Follow a topic</strong>
                    <span>See every decision on an issue you care about</span>
                  </Link>
                </li>
                <li>
                  <a href="#a-numbers">
                    <strong>Check your place's numbers</strong>
                    <span>Income, housing and more, by county and town</span>
                  </a>
                </li>
              </ul>
            </section>
          </aside>
        </section>

        <section className="c1-a-numbers" aria-labelledby="a-numbers">
          <div className="c1-wrap">
            <div className="c1-section-head">
              <div>
                <p className="c1-kicker">Your place by the numbers</p>
                <h2 id="a-numbers" className="c1-h2">
                  How does {scope.city ?? scope.stateLabel ?? 'your community'} compare?
                </h2>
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
.c1-a .c1-a-numbers { background: var(--c1-sunken); border-top: 1px solid var(--c1-hairline); padding: 48px 0; }
.c1-a .c1-a-hero { background: radial-gradient(1200px 400px at 50% 0%, var(--c1-primary-wash), transparent 70%), var(--c1-canvas); border-bottom: 1px solid var(--c1-hairline); }
.c1-a .c1-a-hero-inner { display: flex; flex-direction: column; align-items: center; text-align: center; gap: 18px; padding-top: 72px; padding-bottom: 40px; }
.c1-a .c1-a-hero .c1-search-note { text-align: left; }
.c1-a .c1-a-hero .c1-pills { justify-content: center; }
.c1-a .c1-a-body { display: grid; grid-template-columns: minmax(0, 1fr) 360px; gap: 40px; padding-top: 40px; padding-bottom: 56px; align-items: start; }
.c1-a .c1-a-side { display: flex; flex-direction: column; gap: 20px; position: sticky; top: 72px; }
.c1-a .c1-answer { display: grid; grid-template-columns: minmax(0, 1fr) 240px; gap: 28px; padding: 28px 0; border-bottom: 1px solid var(--c1-hairline); }
.c1-a .c1-a-more { display: none; margin-top: 16px; }
.c1-a .c1-answer-text { display: flex; flex-direction: column; gap: 12px; min-width: 0; }
.c1-a .c1-answer-media .c1-card-media { border-radius: var(--c1-r-md); }
.c1-a .c1-a-act { list-style: none; margin: 8px 0 0; padding: 0; }
.c1-a .c1-a-act li + li { border-top: 1px solid var(--c1-hairline); }
.c1-a .c1-a-act a { display: grid; gap: 2px; padding: 12px 0; min-height: 44px; text-decoration: none; color: var(--c1-ink); }
.c1-a .c1-a-act a:hover strong { text-decoration: underline; }
.c1-a .c1-a-act span { font-size: 14px; color: var(--c1-muted); }
@media (max-width: 1080px) { .c1-a .c1-answer:nth-child(n+3) { display: none; } .c1-a .c1-a-more { display: inline-flex; } .c1-a section[aria-labelledby='a-act'] { display: none; } .c1-a .c1-answer.is-compact .c1-answer-media { display: none; } .c1-a .c1-answer.is-compact { grid-template-columns: minmax(0, 1fr); } .c1-a .c1-a-body { grid-template-columns: minmax(0, 1fr); } .c1-a .c1-a-side { position: static; } }
@media (max-width: 760px) { .c1-a .c1-answer.is-compact .c1-answer-media, .c1-a .c1-answer.is-compact figure, .c1-a .c1-answer.is-compact .c1-btn-quiet { display: none; } .c1-a .c1-answer.is-compact { padding: 18px 0; }  .c1-a .c1-answer.is-compact h3 { font-size: 20px !important; } .c1-a .c1-answer { grid-template-columns: minmax(0, 1fr); gap: 14px; } .c1-a .c1-answer-media { order: -1; } .c1-a .c1-a-hero-inner { padding-top: 44px; } }
`
