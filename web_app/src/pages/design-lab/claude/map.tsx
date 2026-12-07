// Concept B, Map first: the live stance map with location cards and topic filters ("What's being decided"), and the
// place explorer ("Facts about my place"). Pattern sources: design-md/airbnb (search pill, category row, cards beside
// a map) and design-md/nerdwallet (label-above-value figures, ranked rows).
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { fetchTopicPlaces, fetchTopicStates } from '../../../api/topics'
import { AddressSearch, LAB, LabFooter, LabHeader, MeetingRows, ScopeBar, StatePicker, StoryCard, TakePart, TopicPills } from './ui'
import { scopeQuery, useLabScope, type LabScope } from './scope'
import { LabStanceMap, StorySlot } from './topics'
import { hasStanceMap, useLabStory, useLabTopics } from './topicHooks'
import { CORE_STORIES, type LabStoryDef } from './data'
import { fmtInt, placeName, plural } from './text'
import PlaceExplorer from './PlaceExplorer'

function LocationCards({ def, scope, onPlace }: { def: Extract<LabStoryDef, { kind: 'meetings' }>; scope: LabScope; onPlace: (st: string | null, c: string | null) => void }) {
  const states = useQuery({
    queryKey: ['lab-claude', 'loc-states', def.topicId],
    queryFn: () => fetchTopicStates(def.topicId, { quotes_per_state: 1 }),
    enabled: !scope.stateCode,
    staleTime: 5 * 60_000,
    retry: 1,
  })
  const places = useQuery({
    queryKey: ['lab-claude', 'loc-places', def.topicId, scope.stateCode],
    queryFn: () => fetchTopicPlaces(def.topicId, scope.stateCode!),
    enabled: Boolean(scope.stateCode),
    staleTime: 5 * 60_000,
    retry: 1,
  })
  const q = scope.stateCode ? places : states
  const rows = scope.stateCode
    ? [...(places.data?.by_place ?? [])].sort((a, b) => b.meetings - a.meetings).map((p) => ({ key: p.jurisdiction_id, name: placeName(p.jurisdiction_name), kind: p.jurisdiction_type === 'school_district' ? 'School district' : p.jurisdiction_type ? p.jurisdiction_type.replace(/_/g, ' ') : 'Government', meetings: p.meetings, pick: () => onPlace(scope.stateCode, placeName(p.jurisdiction_name)), on: scope.city ? placeName(p.jurisdiction_name).toLowerCase() === scope.city.toLowerCase() : false }))
    : [...(states.data?.states ?? [])].sort((a, b) => b.meetings - a.meetings).map((s) => ({ key: s.state_code, name: s.state ?? s.state_code, kind: 'State', meetings: s.meetings, pick: () => onPlace(s.state_code, null), on: false }))
  const [more, setMore] = useState(false)
  const shown = more ? rows : rows.slice(0, 6)
  return (
    <section className="c1-loc" aria-labelledby="loc-h">
      <h2 id="loc-h" className="c1-h3">
        {scope.stateCode ? `Governments in ${scope.stateName} that discussed ${def.label.toLowerCase()}` : `States where ${def.label.toLowerCase()} came up most`}
      </h2>
      {q.isPending ? (
        <div className="c1-skel" aria-hidden="true">
          <span />
          <span />
          <span />
        </div>
      ) : q.isError ? (
        <p className="c1-empty">These places couldn’t be loaded right now.</p>
      ) : !rows.length ? (
        <p className="c1-empty">No government in {scope.stateName ?? 'the country'} has a meeting on record that mentions this yet.</p>
      ) : (
        <>
          <ul className="c1-loc-list">
            {shown.map((r) => (
              <li key={r.key}>
                <button type="button" className="c1-loc-card" onClick={r.pick} aria-current={r.on ? 'true' : undefined}>
                  <span className="c1-loc-name">{r.name}</span>
                  <span className="c1-loc-kind">{r.kind}</span>
                  <span className="c1-loc-count">{plural(r.meetings, 'meeting')}</span>
                </button>
              </li>
            ))}
          </ul>
          {rows.length > 6 ? (
            <button type="button" className="c1-link-btn" onClick={() => setMore((m) => !m)} aria-expanded={more}>
              {more ? 'Show fewer' : `Show all ${fmtInt(rows.length)}`}
            </button>
          ) : null}
        </>
      )}
    </section>
  )
}

function TopicStory({ def, scope }: { def: LabStoryDef; scope: LabScope }) {
  const s = useLabStory(def, scope)
  return <StoryCard story={s} variant="row" />
}

export default function MapFirst() {
  const { scope, sp, setPlace, setParam } = useLabScope()
  const topics = useLabTopics()
  const view = sp.get('view') === 'numbers' ? 'numbers' : 'decided'
  const def = topics.byId(sp.get('topic')) ?? topics.defs[0]!
  const [cardSlot, setCardSlot] = useState<HTMLDivElement | null>(null)
  const mapped = hasStanceMap(def.id, topics.topicStories)
  const stateHref = (code: string) => `${LAB}/map${scopeQuery({ stateCode: code, city: null }, { topic: def.id })}`
  const setView = (v: 'decided' | 'numbers') => setParam('view', v === 'decided' ? null : v)

  return (
    <div className="lab-claude c1 is-map">
      <a href="#main" className="c1-skip">
        Skip to content
      </a>
      <LabHeader concept="map" scope={scope} />
      <main id="main">
        <div className="c1-mapbar">
          <div className="c1-wrap c1-mapbar-inner">
            <div className="c1-mapbar-title">
              <h1 className="c1-h1">
                {view === 'numbers' ? 'Facts about your place' : 'What’s being decided'}
                {view === 'decided' ? (
                  <>
                    {' '}
                    in <span className="c1-h1-place">{scope.label === 'National' ? 'the country' : scope.label}</span>
                  </>
                ) : null}
              </h1>
              <p className="c1-note">
                {view === 'numbers'
                  ? 'Census figures for every state, county and town. Pick a measure, then a place on the map or in the list.'
                  : 'Each square is a meeting record. Pick a topic, then a state or town, to read what was said there.'}
              </p>
            </div>
            {view === 'decided' ? <AddressSearch onPlace={(hit) => setPlace(hit.stateCode, hit.city)} size="md" cta="Go" placeholder="Address or city" label="Find a place" /> : null}
          </div>
        </div>
        <div className="c1-wrap">
          <div className="c1-viewbar">
            <div className="c1-segment" role="group" aria-label="View">
              <button type="button" aria-pressed={view === 'decided'} onClick={() => setView('decided')}>
                What’s being decided
              </button>
              <button type="button" aria-pressed={view === 'numbers'} onClick={() => setView('numbers')}>
                Facts about my place
              </button>
            </div>
            {view === 'decided' ? <ScopeBar scope={scope} onPlace={(st, c) => setPlace(st, c)} /> : null}
          </div>

          {view === 'decided' ? (
            <>
              <TopicPills pills={topics.pills} active={def.id} onPick={(id) => setParam('topic', id)} label="Topic shown on the map" />
              <div className="c1-mapgrid">
                <div className="c1-mapcol">
                  {mapped ? (
                    <LabStanceMap key={def.id} topicId={def.id} scope={scope} stateHref={stateHref} onPlace={(st, c) => setPlace(st, c)} cardSlot={cardSlot} />
                  ) : (
                    <div className="c1-nomap">
                      <p className="c1-eyebrow">{def.label}</p>
                      <p>
                        There’s no stance map for {def.label.toLowerCase()} yet: decisions about it aren’t read for who spoke for or against. The decisions on record are in the
                        card beside this.
                      </p>
                    </div>
                  )}
                  {mapped ? <StatePicker scope={scope} onPick={(code) => setPlace(code, null)} label="Or pick a state from the list" /> : null}
                </div>
                <aside className="c1-mapside" aria-label="Places and story">
                  <div className="map-card-slot c1-cardslot" ref={setCardSlot}>
                    <p className="map-card-slot-hint c1-note">{mapped ? (scope.stateCode ? 'Pick a county or town on the map to narrow the page to it.' : 'Pick a state on the map, or a card below.') : ''}</p>
                  </div>
                  <TopicStory def={def} scope={scope} />
                  {def.kind === 'meetings' ? <LocationCards def={def} scope={scope} onPlace={(st, c) => setPlace(st, c)} /> : null}
                </aside>
              </div>
              <section className="c1-stories-sec" aria-labelledby="other-h">
                <div className="c1-section-head">
                  <h2 id="other-h" className="c1-h2">
                    The other stories {scope.level === 'national' ? 'across the country' : `for ${scope.label}`}
                  </h2>
                  <p className="c1-section-sub">Pick one to put it on the map.</p>
                </div>
                <div className="c1-story-grid is-three">
                  {CORE_STORIES.filter((d) => d.id !== def.id)
                    .slice(0, 3)
                    .map((d) => (
                      <StorySlot key={d.id} def={d} scope={scope}>
                        {(s) => <StoryCard story={s} onPick={() => setParam('topic', d.id)} pickLabel={hasStanceMap(d.id, topics.topicStories) ? `Show ${d.label.toLowerCase()} on the map` : `Show ${d.label.toLowerCase()} decisions here`} />}
                      </StorySlot>
                    ))}
                </div>
              </section>
            </>
          ) : (
            <PlaceExplorer scope={scope} sp={sp} setParam={setParam} onPlace={setPlace} />
          )}
        </div>
        <div className="c1-wrap c1-two is-after-map">
          <MeetingRows scope={scope} />
          <TakePart scope={scope} variant="stack" />
        </div>
      </main>
      <LabFooter />
    </div>
  )
}
