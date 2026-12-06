import { useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { fetchDataCenterMeetingMentions, fetchDataCenterPositions } from '../../../api/dataCenters'
import { fetchTopicStates } from '../../../api/topics'
import StoryStatesMap, { type StateQuote } from '../../../components/home/StoryStatesMap'
import TopicCountyMap from '../../../components/stance/TopicCountyMap'
import { useTopicReading } from '../../../hooks/useTopicReading'
import { STATE_CODE_TO_NAME } from '../../../utils/stateMapping'
import { dataCenterQuoteNote, quoteStanceNote, topicPositions } from '../../../utils/topicPositions'
import { stanceFromPublicLean } from '../../../utils/mapQuote'
import { storyScopeLabel } from '../../../utils/dataStory'
import type { LabConcept } from './place'
import { useLabPlace } from './place'
import { isMeetingTopic, PILL_TOPICS, pillById } from './topics'

function pushQuote(out: Map<string, StateQuote[]>, code: string, quote: StateQuote) {
  const list = out.get(code)
  if (!list) out.set(code, [quote])
  else if (list.length < 8) list.push(quote)
}

export default function LabStanceMap({ concept }: { concept: LabConcept }) {
  const place = useLabPlace()
  const picked = pillById(place.topic)
  const meeting = isMeetingTopic(picked) ? picked : PILL_TOPICS[0]!
  const topicId = meeting.topicId ?? 100001
  const showNote = !isMeetingTopic(picked)
  const [cardSlot, setCardSlot] = useState<HTMLDivElement | null>(null)
  const reading = useTopicReading({
    topicId,
    sp: place.sp,
    setSp: place.setSp,
    scope: { stateCode: place.stateCode, city: place.city },
  })
  const states = useQuery({
    queryKey: ['lab-grok', 'map-states', meeting.topicId],
    queryFn: () => fetchTopicStates(topicId, { quotes_per_state: 1 }),
    staleTime: 5 * 60_000,
  })
  const speakers = useQuery({
    queryKey: ['lab-grok', 'dc-positions'],
    queryFn: () => fetchDataCenterPositions({ limit: 10, perState: 1 }),
    enabled: meeting.id === 'data-centers',
    staleTime: 5 * 60_000,
  })
  const mentions = useQuery({
    queryKey: ['lab-grok', 'dc-mentions', place.stateCode ?? ''],
    queryFn: () =>
      fetchDataCenterMeetingMentions(
        place.stateCode ? { state: place.stateCode, limit: 200 } : { quotesPerState: 1 },
      ),
    enabled: meeting.id === 'data-centers',
    staleTime: 5 * 60_000,
  })
  const label = storyScopeLabel({
    stateCode: place.stateCode ?? undefined,
    stateName: place.stateName,
    city: place.city,
  })
  const quotes = useMemo(() => {
    const out = new Map<string, StateQuote[]>()
    if (meeting.id === 'data-centers') {
      for (const side of ['against', 'for', 'question'] as const) {
        for (const sq of speakers.data?.quotes[side] ?? []) {
          if (!sq.state_code || !sq.quote) continue
          pushQuote(out, sq.state_code, {
            place: [sq.jurisdiction_name, sq.state_code].filter(Boolean).join(', '),
            side,
            speakerName: sq.speaker_display_name ?? null,
            role: sq.speaker_role ?? null,
            text: sq.quote,
            date: sq.meeting_date ?? null,
            meeting: null,
            url: sq.jump_url ?? sq.video_url ?? null,
            startSeconds: sq.start_seconds ?? null,
          })
        }
      }
      for (const item of mentions.data?.items ?? []) {
        if (!item.state_code || !item.evidence) continue
        pushQuote(out, item.state_code, {
          place: [item.jurisdiction_name, item.state_code].filter(Boolean).join(', '),
          text: item.evidence,
          date: item.meeting_date ?? null,
          meeting: item.meeting_title ?? null,
          stanceNote: dataCenterQuoteNote(item.ai_public_lean, item.ai_official_action),
          url: item.jump_url ?? item.video_url ?? null,
          videoId: item.video_id ?? null,
          startSeconds: item.start_seconds ?? null,
          speakerName: item.speaker_display_name ?? null,
          role: item.speaker_display_name ? item.speaker_role ?? null : null,
        })
      }
    } else {
      for (const item of states.data?.newest ?? []) {
        if (!item.state_code || !item.excerpt) continue
        pushQuote(out, item.state_code, {
          place: [item.jurisdiction_name ?? item.city, item.state_code].filter(Boolean).join(', '),
          band: stanceFromPublicLean(item.public_stance),
          text: item.excerpt,
          date: item.date ?? null,
          meeting: item.title ?? null,
          stanceNote: quoteStanceNote(meeting.id, meeting.label.toLowerCase(), item.public_stance),
          url: item.video_url ?? null,
          videoId: item.video_id ?? null,
          speakerName: item.speaker_display_name ?? null,
          role: item.speaker_display_name ? item.speaker_role ?? null : null,
        })
      }
    }
    if (place.city && place.stateCode) {
      const city = place.city.toLowerCase()
      out.set(
        place.stateCode,
        (out.get(place.stateCode) ?? []).filter((quote) => quote.place.toLowerCase().startsWith(city)),
      )
    }
    return out
  }, [meeting.id, meeting.label, mentions.data, place.city, place.stateCode, speakers.data, states.data])

  const hrefFor = (code: string) => {
    const next = new URLSearchParams(place.sp)
    next.set('state', code)
    next.delete('city')
    next.delete('county')
    return `/design-lab/grok/${concept}?${next.toString()}`
  }
  const positions = topicPositions(meeting.id)
  const subject = meeting.id === 'data-centers' ? 'data centers' : 'license plate readers'
  const statesMap = (
    <StoryStatesMap
      revealFullGrid
      phoneStateRow
      byState={states.data?.states}
      quotes={quotes}
      stance={reading.stance && reading.stance.length > 0 ? reading.stance : undefined}
      stanceLoading={reading.stanceQ.isLoading}
      stanceUnit="meetings"
      positions={positions}
      positionReading={reading.positionReading}
      compareControl={reading.compareControl}
      readingNotes={reading.readingNotes}
      highlight={place.stateCode}
      href={hrefFor}
      subject={subject}
      cardSlot={cardSlot}
    />
  )
  const choices = Object.entries(STATE_CODE_TO_NAME).filter(([code]) => code !== 'PR')
  choices.sort((a, b) => a[1].localeCompare(b[1]))

  return (
    <section id="where" aria-labelledby="where-title" className="mx-auto mt-14 max-w-6xl px-4">
      <h2 id="where-title" className="font-display text-3xl">
        Where people spoke about {subject}
      </h2>
      <p className="mt-1 text-sm font-semibold text-stone-800">
        Scope: {place.city ? `${place.stateName}. ${place.city} is marked. Counties are counted for all of ${place.stateName}.` : label}
      </p>
      {showNote && (
        <p className="mt-2 max-w-2xl text-sm text-stone-700">
          {picked.label} is counted from decisions, which have no for-or-against map. This map is {subject}.
        </p>
      )}
      <div ref={setCardSlot} className="mt-3 min-h-8 text-sm text-stone-700">
        <p>{place.stateCode ? 'Choose a county or a town on the map, or use the list.' : 'Choose a state on the map, or use the list.'}</p>
      </div>
      <label className="mt-3 block max-w-sm lg:hidden">
        <span className="font-mono text-xs uppercase tracking-wide text-stone-700">Choose a state</span>
        <select
          className="mt-1 h-12 w-full rounded-lg border border-stone-300 bg-white px-3"
          value={place.stateCode ?? ''}
          onChange={(event) => place.setPlace(event.target.value || null, null)}
        >
          <option value="">National</option>
          {choices.map(([code, name]) => (
            <option key={code} value={code}>
              {name}
            </option>
          ))}
        </select>
      </label>
      <div className="mt-4 overflow-hidden rounded-2xl border border-stone-200 bg-white p-2">
        {states.isError ? (
          <p className="p-4 text-sm">The map could not be loaded.</p>
        ) : place.stateCode ? (
          <TopicCountyMap
            topicId={topicId}
            topicSlug={meeting.id}
            stateCode={place.stateCode}
            scopeCity={place.city}
            scopeLabel={label}
            subject={subject}
            positions={positions}
            passages={meeting.id === 'data-centers' ? mentions.data?.items : undefined}
            cardSlot={cardSlot}
            onPickState={(code) => place.setPlace(code, null)}
            onDrill={(city) => place.setPlace(place.stateCode, city)}
            chrome={false}
            side={reading.side}
            compare={reading.compare}
            neutral={reading.choice.neutral}
            compareControl={reading.compareControl}
            readingNotes={reading.readingNotes}
            proposition={reading.propositionParam}
            fallback={statesMap}
          />
        ) : (
          statesMap
        )}
      </div>
      <p className="mt-2 text-sm text-stone-700">
        Darker grey means more meetings. Red, green, and purple show up only when the record has a for-or-against reading.
      </p>
    </section>
  )
}
