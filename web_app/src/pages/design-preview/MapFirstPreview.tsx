// Concept B: Map first (#2034). A topic filter row drives a state map; picking a state turns the side column into
// that place's cards. Patterns: Airbnb's split search bar, category row and photo-first location cards; NerdWallet's
// label-above-figure stats; Linear's hairline rows. Spec: web_docs/docs/development/design-system.md.
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import PlaceExplorer from './PlaceExplorer'
import { ArrowRight, ChevronRight, MapPin } from 'lucide-react'
import {
  AddressSearch,
  BrandBar,
  MeetingList,
  PreviewFooter,
  PreviewStrip,
  ScopeBar,
  StateTileMap,
  StoryCard,
  StoryCardSkeleton,
  TopicPills,
} from './parts'
import { useNoIndex } from './previewUtils'
import { topicDef, usePreviewScope, usePreviewStateCounts, usePreviewStories, usePreviewUpcoming, type TopicKey } from './previewData'

export default function MapFirstPreview() {
  useNoIndex('B · Map first')
  const scope = usePreviewScope()
  const [topic, setTopic] = useState<TopicKey | 'all'>('data-centers')
  const mapTopic: TopicKey = topic === 'all' ? 'data-centers' : topic
  const map = usePreviewStateCounts(mapTopic, scope)
  const { stories, loading } = usePreviewStories(scope)
  const upcoming = usePreviewUpcoming(scope, 6)
  const shown = topic === 'all' ? stories : stories.filter((s) => s.key === topic)
  const others = topic === 'all' ? [] : stories.filter((s) => s.key !== topic)
  const def = topicDef(mapTopic)
  const selectedRow = scope.state ? map.rows.find((r) => r.state_code === scope.state) : null
  const [params, setParams] = useSearchParams()
  const view = params.get('view') === 'numbers' ? 'numbers' : 'topics'
  const setView = (v: 'topics' | 'numbers') =>
    setParams((prev) => {
      const p = new URLSearchParams(prev)
      if (v === 'numbers') p.set('view', 'numbers')
      else p.delete('view')
      return p
    })

  return (
    <div className="c1 c1-b">
      <style>{CSS}</style>
      <PreviewStrip scope={scope} />
      <BrandBar scope={scope} />

      <main id="main-content">
        <section className="c1-b-top" aria-labelledby="b-title">
          <div className="c1-wrap c1-b-top-inner">
            <div>
              <h1 id="b-title" className="c1-display-lg">
                Explore decisions near you
              </h1>
              <p className="c1-small" style={{ margin: '6px 0 0' }}>
                See where communities are talking about the issues you care about.
              </p>
            </div>
            <div className="c1-b-search">
              <AddressSearch scope={scope} label="Search a city or ZIP code" placeholder="City or ZIP code" cta="Show my area" />
            </div>
          </div>
          <div className="c1-wrap c1-b-modes">
            <div className="c1-seg" role="group" aria-label="What the map shows">
              <button type="button" aria-pressed={view === 'topics'} onClick={() => setView('topics')}>
                What's being decided
              </button>
              <button type="button" aria-pressed={view === 'numbers'} onClick={() => setView('numbers')}>
                Facts about my place
              </button>
            </div>
            {view === 'topics' && (
              <div className="c1-b-pillrow">
                <TopicPills scope={scope} label="Topics" active={topic} onSelect={setTopic} allLabel="All topics" />
              </div>
            )}
          </div>
        </section>

        {view === 'numbers' ? (
          <section className="c1-wrap" style={{ paddingTop: 24, paddingBottom: 24 }} aria-label="Census numbers by place">
            <PlaceExplorer scope={scope} />
          </section>
        ) : (
        <section className="c1-wrap c1-b-split" aria-label="Map and local cards">
          <div className="c1-b-left">
          <div className="c1-b-map c1-panel">
            <div className="c1-section-head" style={{ marginBottom: 12 }}>
              <div>
                <p className="c1-kicker">{topic === 'all' ? 'All topics · map shows data centers' : def.pill}</p>
                <h2 className="c1-h2">Where communities are debating {topic === 'all' ? 'data centers' : def.pill.toLowerCase()}</h2>
                <p className="c1-px-hint" style={{ margin: '4px 0 0' }}>
                  {selectedRow ? `Counts here are ${selectedRow.state ?? selectedRow.state_code} totals. Use "National" to see the whole country.` : 'Choose a state to see its stories and meetings.'}
                </p>
              </div>
              <ScopeBar scope={scope} />
            </div>
            {!map.available ? (
              <div className="c1-empty" style={{ padding: 40 }}>
                <MapPin aria-hidden="true" style={{ margin: '0 auto 8px' }} />
                <p style={{ margin: 0, fontWeight: 700, color: 'var(--c1-ink)' }}>No state-by-state counts for {def.pill.toLowerCase()} yet.</p>
                <p style={{ margin: '4px 0 0' }}>The cards beside the map still show the latest decisions {scope.where}.</p>
              </div>
            ) : map.loading ? (
              <div className="c1-skel" style={{ aspectRatio: '12 / 8' }} />
            ) : (
              <StateTileMap
                rows={map.rows}
                selected={scope.state}
                onSelect={(st) => scope.setPlace(st === scope.state ? null : st)}
                title={`Meetings that discussed ${def.pill.toLowerCase()}, by state`}
                sample={map.sample}
              />
            )}
            {map.available && !map.loading && (
              <p className="c1-caption" style={{ margin: '10px 0 0' }}>
                {selectedRow
                  ? `${selectedRow.state ?? selectedRow.state_code}: ${selectedRow.meetings.toLocaleString('en-US')} meetings discussed ${def.pill.toLowerCase()}.`
                  : 'Counts are meetings whose record mentions the topic.'}
              </p>
            )}
          </div>

          <section className="c1-panel c1-b-upcoming" aria-labelledby="b-upcoming">
            <div className="c1-section-head" style={{ marginBottom: 4 }}>
              <div>
                <h2 id="b-upcoming" className="c1-h3">
                  Upcoming meetings · {scope.label}
                </h2>
                <p className="c1-caption" style={{ margin: '4px 0 0' }}>Upcoming meetings exist for data centers and license plate cameras; this list covers both.</p>
              </div>
              <Link to={`/search${scope.query({ type: 'meetings' })}`} className="c1-btn c1-btn-quiet c1-btn-sm">
                All meetings <ArrowRight size={14} aria-hidden="true" />
              </Link>
            </div>
            <MeetingList
              meetings={upcoming.meetings}
              loading={upcoming.loading}
              widened={upcoming.widened}
              empty={`No upcoming meetings on these topics ${scope.where} yet.`}
            />
          </section>
          </div>

          <div className="c1-b-cards" aria-busy={loading}>
            {loading
              ? [0, 1].map((i) => <StoryCardSkeleton key={i} media={false} />)
              : shown.map((s) => <StoryCard key={s.key} story={s} media={topic !== 'all'} />)}
            {others.length > 0 && (
              <div className="c1-panel" style={{ padding: 16 }}>
                <h3 className="c1-h3" style={{ fontSize: 15, marginBottom: 8 }}>
                  Other topics
                </h3>
                <ul style={{ listStyle: 'none', margin: 0, padding: 0 }}>
                  {others.map((s) => (
                    <li key={s.key} style={{ borderTop: '1px solid var(--c1-hairline)' }}>
                      <Link to={s.href} className="c1-b-other">
                        <span>{s.headline}</span>
                        <span className="c1-b-other-end">
                          <span className="c1-caption c1-nowrap">{s.stat == null ? '—' : `${s.stat.toLocaleString("en-US")} ${s.stat === 1 ? s.statLabel.split(" ")[0].replace(/s$/, "") : s.statLabel.split(" ")[0]}${s.scopeNote ? ` · all of ${scope.state}` : scope.city ? ` · ${scope.city}` : ""}`}</span>
                          <ChevronRight size={16} aria-hidden="true" />
                        </span>
                      </Link>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </section>
        )}

      </main>
      <PreviewFooter asOf={upcoming.asOf} />
    </div>
  )
}

const CSS = `
.c1-b .c1-b-modes { display: flex; flex-wrap: wrap; align-items: center; gap: 12px 20px; padding-bottom: 14px; }
.c1-b .c1-b-pillrow { flex-basis: 100%; min-width: 0; }
.c1-b .c1-b-cards .c1-card-media.is-placeholder { display: none; }
.c1-b .c1-b-left { display: contents; }
.c1-b .c1-b-split { grid-template-areas: 'map cards' 'meet meet'; }
.c1-b .c1-b-map { grid-area: map; }
.c1-b .c1-b-cards { grid-area: cards; }
.c1-b .c1-b-upcoming { grid-area: meet; }
.c1-b .c1-b-upcoming .c1-meetings { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); column-gap: 32px; align-items: start; }
.c1-b .c1-b-upcoming .c1-meeting:nth-child(-n+2) { padding-top: 14px; border-top: 0; }
.c1-b .c1-b-other-end { display: inline-flex; align-items: center; gap: 6px; color: var(--c1-muted); }
.c1-b .c1-b-other { align-items: center; min-height: 44px; }
.c1-b .c1-b-top { background: var(--c1-surface); border-bottom: 1px solid var(--c1-hairline); }
.c1-b .c1-b-top-inner { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 520px); gap: 24px; align-items: center; padding-top: 28px; padding-bottom: 16px; }
.c1-b .c1-b-split { display: grid; grid-template-columns: minmax(0, 1.5fr) minmax(0, 1fr); gap: 24px; padding-top: 24px; padding-bottom: 24px; align-items: start; }
.c1-b .c1-b-cards { display: flex; flex-direction: column; gap: 16px; position: sticky; top: 16px; }
.c1-b .c1-b-other { display: flex; justify-content: space-between; gap: 12px; padding: 10px 0; text-decoration: none; font-size: 14px; font-weight: 600; color: var(--c1-ink); }
.c1-b .c1-b-other:hover span:first-child { text-decoration: underline; }
@media (max-width: 960px) { .c1-b .c1-b-top-inner, .c1-b .c1-b-split { grid-template-columns: minmax(0, 1fr); } .c1-b .c1-b-split { grid-template-areas: 'map' 'cards' 'meet'; } .c1-b .c1-b-cards { position: static; } .c1-b .c1-b-upcoming .c1-meetings { grid-template-columns: minmax(0, 1fr); } .c1-b .c1-b-cards .c1-card-media { aspect-ratio: 21 / 9; } }
`
