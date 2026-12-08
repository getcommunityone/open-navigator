// Concept C — Story first (#2116): an editorial lead story, address search above the fold personalizing all below.
import { useSearchParams } from 'react-router-dom'
import { AddressSearch, LabShell, SectionHead, StoriesGrid, StoryCard, TakePart, TopicPills, UpcomingMeetings } from './shared'
import { lazy, Suspense } from 'react'
const LabStanceMap = lazy(() => import('./stance'))
const stanceFallback = <div className="mw-skel" style={{ minHeight: 320 }} aria-label="Loading map" />

import { STORY_DEFS, TOPICS, placePhrase , useLabScope } from './data'

export default function StoriesConcept() {
  const { state, city, label } = useLabScope()
  const [sp, setSp] = useSearchParams()
  const topicDef = TOPICS.find((x) => x.id === sp.get('topic')) ?? STORY_DEFS[0]!
  const lead = topicDef.topicId ? topicDef : STORY_DEFS[0]!
  return (
    <LabShell concept="stories">
      <section className="mw-wrap pt-10 pb-6">
        <p className="mw-eyebrow">CommunityOne · Story first</p>
        <h1 className="mw-display font-bold mt-2" style={{ fontSize: 'clamp(36px,6vw,62px)', lineHeight: 1.04, maxWidth: 900 }}>The meeting happened.<br />Here is what was actually said.</h1>
        <p className="text-lg mt-3" style={{ color: 'var(--mw-muted)', maxWidth: 680 }}>CommunityOne reads local meeting recordings for {placePhrase(state, city)} and shows the counts, the quotes and the source — so you can judge for yourself. Tell us your place and everything below is about home.</p>
        <div className="mt-5" style={{ maxWidth: 720 }}><AddressSearch /></div>
        <div className="mt-4"><TopicPills value={lead.id} onPick={(id) => { const n = new URLSearchParams(sp); n.set('topic', id); setSp(n, { preventScrollReset: true }) }} /></div>
        <form className="flex gap-2 mt-3" style={{ maxWidth: 720 }} role="search" aria-label="Search decisions" onSubmit={(e) => { e.preventDefault(); const v = new FormData(e.currentTarget).get('sq'); if (v) window.location.assign(`/design-lab/muse-wonder/search?q=${encodeURIComponent(String(v))}${state ? `&state=${state}` : ''}${state && city ? `&city=${encodeURIComponent(city)}` : ''}`) }}>
          <label className="sr-only" htmlFor="mw-story-q">Ask a specific question</label>
          <input id="mw-story-q" name="sq" type="search" placeholder="Ask a specific question — e.g. property tax" className="flex-1 rounded-full border px-5 py-3 bg-white" style={{ borderColor: 'var(--mw-line)', minHeight: 48 }} />
          <button type="submit" className="mw-btn mw-btn-ghost justify-center">Ask</button>
        </form>
      </section>

      <section className="mw-wrap py-4" aria-label="Lead story">
        <SectionHead eyebrow={`Lead story · ${label}`} title={lead.id === 'data-centers' ? "Data centers, in neighbours' own words" : `${lead.label}, in neighbours' own words`} note="The count, one verbatim quote and the map all use the same scope — the one in the bar above." />
        <div className="mw-hero-grid">
          <StoryCard def={lead} state={state} city={city} />
          <div className="mw-card p-3 sm:p-5">
            <Suspense fallback={stanceFallback}><LabStanceMap topicId={lead.topicId!} slug={lead.id === 'license-plate-readers' ? 'license-plate-readers' : 'data-centers'} state={state} city={city} concept="stories" /></Suspense>
          </div>
        </div>
      </section>

      <section className="mw-wrap py-8">
        <SectionHead eyebrow="More data stories" title="What else is being decided" note={`Surveillance cameras, local taxes and healthcare — for ${label}, with the evidence on every card.`} />
        <StoriesGrid state={state} city={city} exclude={lead.id} />
      </section>

      <section className="mw-wrap py-4 flex flex-col gap-4" id="mw-upcoming">
        <UpcomingMeetings state={state} city={city} />
        <TakePart state={state} city={city} />
      </section>
    </LabShell>
  )
}
