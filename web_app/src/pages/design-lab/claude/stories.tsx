// Concept C, Story first: an editorial front page. The address box sits above the fold and personalizes everything
// under it; a lead data story with its live map, three more stories, what's coming up, facts and how to take part.
// Pattern sources: design-md/ghost (kicker + headline hierarchy, story cards, closing band) and design-md/linear.app
// (dense meeting rows).
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { AddressSearch, LAB, LabFooter, LabHeader, Marked, MeetingRows, QuoteCite, ScopeBar, SourceLink, StatePicker, StoryCard, TakePart, TopicPills, FigureScope } from './ui'
import { scopeQuery, useLabScope, type LabScope } from './scope'
import { LabStanceMap, StorySlot } from './topics'
import { hasStanceMap, useLabStory, useLabTopics } from './topicHooks'
import type { LabStory } from './data'
import { fmtInt } from './text'
import PlaceFacts from './PlaceFacts'

function where(s: LabStory) {
  return s.shown.level === 'national' ? 'across the country' : s.shown.level === 'state' ? `in ${s.shown.label}` : `in ${s.shown.city}`
}

function headline(s: LabStory): string {
  if (!s.count) return `No meetings ${where(s)} have taken up ${s.def.label.toLowerCase()} yet`
  return s.def.kind === 'meetings'
    ? `${s.def.label} came up at ${fmtInt(s.count)} local ${s.count === 1 ? 'meeting' : 'meetings'} ${where(s)}`
    : `${s.atLeast ? 'At least ' : ''}${fmtInt(s.count)} local ${s.count === 1 ? 'decision' : 'decisions'} ${where(s)} ${s.count === 1 ? 'mentions' : 'mention'} “${s.def.kind === 'decisions' ? s.def.q : ''}”`
}

function Lead({ story, scope, mapped, onPlace }: { story: LabStory; scope: LabScope; mapped: boolean; onPlace: (st: string | null, c: string | null) => void }) {
  const [slot, setSlot] = useState<HTMLDivElement | null>(null)
  const { def, quote } = story
  return (
    <article className="c1-lead" aria-labelledby="lead-h" aria-busy={story.status === 'loading' || undefined}>
      <div className="c1-lead-text">
        <p className="c1-kicker">Lead story · {def.label}</p>
        {story.status === 'loading' ? (
          <div className="c1-skel is-lead" aria-hidden="true">
            <span />
            <span />
            <span style={{ width: '60%' }} />
          </div>
        ) : story.status === 'error' ? (
          <p className="c1-empty">This story couldn’t be loaded right now.</p>
        ) : (
          <>
            <h2 id="lead-h" className="c1-lead-h">
              {headline(story)}
            </h2>
            <FigureScope story={story} />
            {quote ? (
              <figure className="c1-pull">
                <blockquote>
                  <p>
                    “<Marked html={quote.html} />”
                  </p>
                </blockquote>
                <figcaption>
                  <QuoteCite q={quote} />
                  {quote.href ? (
                    <SourceLink href={quote.href} internal={quote.internal}>
                      {quote.hrefLabel}
                    </SourceLink>
                  ) : null}
                </figcaption>
              </figure>
            ) : null}
            <div className="c1-lead-actions">
              <Link className="c1-btn" to={story.href}>
                Read the full story <span aria-hidden="true">→</span>
              </Link>
              {mapped ? (
                <Link className="c1-btn is-quiet" to={`${LAB}/map${scopeQuery(scope, { topic: def.id })}`}>
                  Explore the map
                </Link>
              ) : null}
            </div>
            {mapped ? (
              <div className="map-card-slot c1-cardslot" ref={setSlot}>
                <p className="map-card-slot-hint c1-note">{scope.stateCode ? 'Pick a county or town on the map to narrow these stories to it.' : 'Pick a state on the map to narrow these stories to it.'}</p>
              </div>
            ) : null}
          </>
        )}
      </div>
      {mapped ? (
        <div className="c1-lead-map">
          <LabStanceMap topicId={def.id} scope={scope} stateHref={(code) => `${LAB}/stories${scopeQuery({ stateCode: code, city: null }, { topic: def.id })}`} onPlace={onPlace} cardSlot={slot} />
          <StatePicker scope={scope} onPick={(code) => onPlace(code, null)} label="Or pick a state from the list" />
        </div>
      ) : null}
    </article>
  )
}

export default function StoryFirst() {
  const { scope, sp, setPlace, setParam } = useLabScope()
  const topics = useLabTopics()
  const leadDef = topics.byId(sp.get('topic')) ?? topics.defs[0]!
  const lead = useLabStory(leadDef, scope)
  const rest = topics.defs
    .slice(0, 4)
    .filter((d) => d.id !== leadDef.id)
    .slice(0, 3)
  const today = new Date().toLocaleDateString('en-US', { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' })

  return (
    <div className="lab-claude c1 is-stories">
      <a href="#main" className="c1-skip">
        Skip to content
      </a>
      <LabHeader concept="stories" scope={scope} />
      <main id="main">
        <section className="c1-masthead c1-wrap" aria-labelledby="mast-h">
          <p className="c1-kicker">
            <span>{today} · </span>From public meeting records
          </p>
          <h1 id="mast-h" className="c1-display">
            What {scope.level === 'national' ? 'towns across the country are' : `${scope.place} is`} deciding, in the words said at the meeting.
          </h1>
          <div className="c1-personalize">
            <AddressSearch onPlace={(hit) => setPlace(hit.stateCode, hit.city)} size="md" label="Make these stories about your area" placeholder="Your address or city" cta="Personalize" />
            <ScopeBar scope={scope} onPlace={(st, c) => setPlace(st, c)} />
          </div>
          <TopicPills pills={topics.pills} active={leadDef.id} onPick={(id) => setParam('topic', id)} label="Lead story topic" />
        </section>

        <div className="c1-wrap">
          <Lead story={lead} scope={scope} mapped={hasStanceMap(leadDef.id, topics.topicStories)} onPlace={(st, c) => setPlace(st, c)} />
        </div>

        <section className="c1-wrap c1-stories-sec" aria-labelledby="more-h">
          <div className="c1-section-head">
            <h2 id="more-h" className="c1-h2">
              More data stories
            </h2>
            <p className="c1-section-sub">Each count is for the place named under it.</p>
          </div>
          <div className="c1-story-grid is-three">
            {rest.map((d) => (
              <StorySlot key={d.id} def={d} scope={scope}>
                {(s) => <StoryCard story={s} />}
              </StorySlot>
            ))}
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
