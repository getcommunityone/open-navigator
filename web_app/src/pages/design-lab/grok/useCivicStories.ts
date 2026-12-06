import { useMemo } from 'react'
import { useQuery } from '@tanstack/react-query'
import { fetchTopicStates, fetchTopics, type TopicMeeting, type TopicSummary } from '../../../api/topics'
import api from '../../../lib/api'
import { STATE_CODE_TO_NAME } from '../../../utils/stateMapping'
import { formatDay } from './format'
import { cleanQuote, mentionsPlace } from './quotes'
import { PILL_TOPICS, type PillTopic } from './topics'

const FEW = 3

export interface LabStory {
  id: string
  label: string
  mode: PillTopic['mode']
  topicId: number | null
  count: number | null
  countNoun: string
  figureLabel: string
  widenNote: string | null
  quote: string | null
  speaker: string | null
  role: string | null
  sourceUrl: string | null
  sourceLabel: string
  when: string | null
  where: string | null
  pending: boolean
  error: boolean
}

interface DecisionHit {
  title: string
  subtitle: string
  description: string
  url?: string | null
}

interface DecisionResponse {
  type_totals?: { decisions?: number }
  results?: { decisions?: DecisionHit[] }
}

async function fetchDecisions(q: string, state: string | null, city: string | null) {
  const params: Record<string, string> = { q, types: 'decisions', limit: '8' }
  if (state) params.state = state
  if (state && city) params.city = city
  const res = await api.get<DecisionResponse>('/search/', { params })
  const items = res.data.results?.decisions ?? []
  return { total: res.data.type_totals?.decisions ?? items.length, items }
}

function meetingCount(rows: TopicSummary[] | undefined, topicId: number): number | null {
  const row = rows?.find((item) => item.topic_id === topicId)
  return row?.meeting_count ?? null
}

function passageOf(meeting: TopicMeeting | undefined): { quote: string; speaker: string | null; role: string | null; sourceUrl: string | null; when: string | null; where: string | null } | null {
  if (!meeting) return null
  const quote = cleanQuote(meeting.excerpt)
  if (!quote) return null
  const where = [meeting.jurisdiction_name || meeting.city, meeting.state].filter(Boolean).join(', ')
  return {
    quote,
    speaker: meeting.speaker_display_name ?? null,
    role: meeting.speaker_display_name ? meeting.speaker_role ?? null : null,
    sourceUrl: meeting.video_url,
    when: formatDay(meeting.date),
    where: where || null,
  }
}

function pickMeeting(meetings: TopicMeeting[] | undefined, stateCode: string | null, city: string | null): TopicMeeting | undefined {
  const rows = (meetings ?? []).filter((meeting) => {
    if (stateCode && meeting.state_code && meeting.state_code !== stateCode) return false
    if (city) {
      const hay = `${meeting.city ?? ''} ${meeting.jurisdiction_name ?? ''}`
      if (!mentionsPlace(hay, city)) return false
    }
    return Boolean(cleanQuote(meeting.excerpt))
  })
  return [...rows].sort((a, b) => (b.date ?? '').localeCompare(a.date ?? ''))[0]
}

function decisionPassage(hit: DecisionHit | undefined) {
  if (!hit) return null
  const quote = cleanQuote(hit.description)
  if (!quote) return null
  return {
    quote,
    speaker: null as string | null,
    role: null as string | null,
    sourceUrl: hit.url ?? null,
    when: null as string | null,
    where: hit.subtitle || hit.title,
    sourceLabel: 'Decision record',
  }
}

export function useCivicStories(stateCode: string | null, city: string | null) {
  const stateName = stateCode ? STATE_CODE_TO_NAME[stateCode] ?? stateCode : null
  const askedLabel = !stateCode ? 'National' : city ? `${city}, ${stateName}` : stateName!
  const catalog = useQuery({
    queryKey: ['lab-grok', 'topics', stateCode ?? '', city ?? ''],
    queryFn: () => fetchTopics(stateCode ?? undefined, city ?? undefined),
    staleTime: 5 * 60_000,
  })
  const parent = useQuery({
    queryKey: ['lab-grok', 'topics', stateCode ?? '', ''],
    queryFn: () => fetchTopics(stateCode ?? undefined),
    enabled: Boolean(stateCode && city),
    staleTime: 5 * 60_000,
  })
  const national = useQuery({
    queryKey: ['lab-grok', 'topics', '', ''],
    queryFn: () => fetchTopics(),
    enabled: Boolean(stateCode),
    staleTime: 5 * 60_000,
  })
  const dcStates = useQuery({
    queryKey: ['lab-grok', 'states', 100001, stateCode ?? ''],
    queryFn: () => fetchTopicStates(100001, { quotes_per_state: 1, ...(stateCode ? { state: stateCode } : {}) }),
    staleTime: 5 * 60_000,
  })
  const flockStates = useQuery({
    queryKey: ['lab-grok', 'states', 100004, stateCode ?? ''],
    queryFn: () => fetchTopicStates(100004, { quotes_per_state: 1, ...(stateCode ? { state: stateCode } : {}) }),
    staleTime: 5 * 60_000,
  })
  const taxAsked = useQuery({
    queryKey: ['lab-grok', 'decisions', 'property tax', stateCode ?? '', city ?? ''],
    queryFn: () => fetchDecisions('property tax', stateCode, city),
    staleTime: 5 * 60_000,
  })
  const taxParent = useQuery({
    queryKey: ['lab-grok', 'decisions', 'property tax', stateCode ?? '', ''],
    queryFn: () => fetchDecisions('property tax', stateCode, null),
    enabled: Boolean(city && (taxAsked.data?.total ?? FEW) < FEW),
    staleTime: 5 * 60_000,
  })
  const taxNation = useQuery({
    queryKey: ['lab-grok', 'decisions', 'property tax', '', ''],
    queryFn: () => fetchDecisions('property tax', null, null),
    enabled: Boolean(stateCode && !city && (taxAsked.data?.total ?? FEW) < FEW),
    staleTime: 5 * 60_000,
  })
  const healthAsked = useQuery({
    queryKey: ['lab-grok', 'decisions', 'healthcare', stateCode ?? '', city ?? ''],
    queryFn: () => fetchDecisions('healthcare', stateCode, city),
    staleTime: 5 * 60_000,
  })
  const healthParent = useQuery({
    queryKey: ['lab-grok', 'decisions', 'healthcare', stateCode ?? '', ''],
    queryFn: () => fetchDecisions('healthcare', stateCode, null),
    enabled: Boolean(city && (healthAsked.data?.total ?? FEW) < FEW),
    staleTime: 5 * 60_000,
  })
  const healthNation = useQuery({
    queryKey: ['lab-grok', 'decisions', 'healthcare', '', ''],
    queryFn: () => fetchDecisions('healthcare', null, null),
    enabled: Boolean(stateCode && !city && (healthAsked.data?.total ?? FEW) < FEW),
    staleTime: 5 * 60_000,
  })

  const stories = useMemo<LabStory[]>(() => {
    const meeting = (topic: PillTopic, states: typeof dcStates): LabStory => {
      const id = topic.topicId!
      const asked = meetingCount(catalog.data, id)
      const stateCount = meetingCount(parent.data, id)
      const nationCount = meetingCount(national.data, id)
      let count = asked
      let figureLabel = askedLabel
      let widenNote: string | null = null
      let quoteCity: string | null = city
      if (city && asked != null && asked < FEW) {
        count = stateCount
        figureLabel = stateName ?? 'the state'
        widenNote = `Counted for all of ${stateName}, because ${city} has ${asked} meeting${asked === 1 ? '' : 's'} on this topic.`
        quoteCity = null
      } else if (stateCode && !city && asked != null && asked < FEW) {
        count = nationCount
        figureLabel = 'National'
        widenNote = `Counted for the United States, because ${stateName} has ${asked} meeting${asked === 1 ? '' : 's'} on this topic.`
      }
      const chosen = pickMeeting(states.data?.newest, stateCode, quoteCity)
      const passage = passageOf(chosen)
      const pending = catalog.isPending || states.isPending || (Boolean(city) && parent.isPending && asked != null && asked < FEW)
      return {
        id: topic.id,
        label: topic.label,
        mode: 'meetings',
        topicId: id,
        count: pending ? null : count,
        countNoun: topic.id === 'data-centers' ? 'meetings that mention data centers' : 'meetings that mention Flock cameras',
        figureLabel,
        widenNote,
        quote: passage?.quote ?? null,
        speaker: passage?.speaker ?? null,
        role: passage?.role ?? null,
        sourceUrl: passage?.sourceUrl ?? null,
        sourceLabel: 'Meeting recording',
        when: passage?.when ?? null,
        where: passage?.where ?? null,
        pending,
        error: catalog.isError || states.isError,
      }
    }

    const decisions = (
      topic: PillTopic,
      askedQ: typeof taxAsked,
      parentQ: typeof taxParent,
      nationQ: typeof taxNation,
    ): LabStory => {
      const asked = askedQ.data
      let total = asked?.total ?? null
      let items = asked?.items ?? []
      let figureLabel = askedLabel
      let widenNote: string | null = null
      if (city && asked && asked.total < FEW && parentQ.data) {
        total = parentQ.data.total
        items = parentQ.data.items
        figureLabel = stateName ?? 'the state'
        widenNote = `Counted for all of ${stateName}, because ${city} has ${asked.total} decision${asked.total === 1 ? '' : 's'} matching these words.`
      } else if (stateCode && !city && asked && asked.total < FEW && nationQ.data) {
        total = nationQ.data.total
        items = nationQ.data.items
        figureLabel = 'National'
        widenNote = `Counted for the United States, because ${stateName} has ${asked.total} decision${asked.total === 1 ? '' : 's'} matching these words.`
      }
      const hit = items.find((item) => cleanQuote(item.description))
      const passage = decisionPassage(hit)
      const pending = askedQ.isPending || (Boolean(city && asked && asked.total < FEW) && parentQ.isPending)
      return {
        id: topic.id,
        label: topic.label,
        mode: 'decisions',
        topicId: null,
        count: pending ? null : total,
        countNoun: topic.id === 'property-tax' ? 'decisions that mention property tax' : 'decisions that mention healthcare',
        figureLabel,
        widenNote,
        quote: passage?.quote ?? null,
        speaker: null,
        role: null,
        sourceUrl: passage?.sourceUrl ?? null,
        sourceLabel: 'Decision record',
        when: null,
        where: passage?.where ?? null,
        pending,
        error: askedQ.isError,
      }
    }

    return [
      meeting(PILL_TOPICS[0]!, dcStates),
      meeting(PILL_TOPICS[1]!, flockStates),
      decisions(PILL_TOPICS[2]!, taxAsked, taxParent, taxNation),
      decisions(PILL_TOPICS[3]!, healthAsked, healthParent, healthNation),
    ]
  }, [
    askedLabel,
    catalog.data,
    catalog.isError,
    catalog.isPending,
    city,
    dcStates,
    flockStates,
    healthAsked,
    healthNation,
    healthParent,
    national.data,
    parent.data,
    parent.isPending,
    stateCode,
    stateName,
    taxAsked,
    taxNation,
    taxParent,
  ])

  return { stories, askedLabel, stateName }
}
