// The rows a story left out of its tabs (#1509), for the quality report. The queries use the same cache
// keys as the story, and the same omit rules, so the report lists exactly the screens the reader does not see.
import { useMemo } from 'react'
import { useInfiniteQuery, useQuery } from '@tanstack/react-query'
import api from '../lib/api'
import { fetchTopicCaptionFacts, fetchTopicDecisions, fetchTopicMeetings } from '../api/topics'
import { fetchTopicLegislation, fetchTopicLocalActions } from '../api/topicPolicy'
import { fetchTopicOrganizations } from '../api/topicOrganizations'
import { fetchTopicOutcomes } from '../api/topicOutcomes'
import { fetchTopicUpcoming } from '../api/topicUpcoming'
import { fetchSitesTimeline } from '../api/sitesTimeline'
import { useStoryData } from '../components/stance/useStoryData'
import { useTopicStories } from './useTopicStories'
import { DATA_CENTER_STORY, STORY_CHARTS, screenText, storyScopeLabel, type StoryScope } from '../utils/dataStory'
import { positionCounts } from '../utils/storyCaption'
import { dataCenterStoryPlan, actionsAvailability, billsAvailability, nonprofitsAvailability, outcomesAvailability, positionsAvailability, upcomingAvailability, type LeftOut, type LoadState } from '../utils/storyScreenOmit'
import { TOPIC_STORY_SCREENS, planTopicScreens } from '../utils/topicStoryScreens'
import { stateName } from '../utils/routeMeta'

const PAGE = 8

const loadOf = (q: { isPending: boolean; isError: boolean; fetchStatus?: string }, enabled: boolean): LoadState => {
  if (!enabled) return 'ready'
  if (q.isPending) return 'loading'
  if (q.isError) return 'error'
  return 'ready'
}

export interface StoryQualityReport {
  pending: boolean
  unknown: boolean
  title: string
  placeLabel: string
  /** Set when a city was asked on a topic story, which is counted by state. */
  cityNote: string | null
  rows: LeftOut[]
}

export function useStoryQualityReport(storyId: string, stateCode: string | undefined, city: string | null): StoryQualityReport {
  const topics = useTopicStories()
  const isDc = storyId === 'data-centers'
  const def = isDc ? undefined : topics.stories[storyId]
  const known = isDc || Boolean(def)
  const topicCity = isDc ? city : null

  const charts = useStoryData(stateCode, topicCity, isDc ? STORY_CHARTS : [])
  const upcoming = useQuery({
    queryKey: ['topic-upcoming', storyId, stateCode ?? '', (stateCode && topicCity) || ''],
    queryFn: () => fetchTopicUpcoming(storyId, stateCode, topicCity, 24),
    enabled: known,
    staleTime: 5 * 60_000,
    retry: 1,
  })
  const nonprofits = useQuery({
    queryKey: ['topic-organizations', storyId, stateCode ?? '', (stateCode && topicCity) || ''],
    queryFn: () => fetchTopicOrganizations(storyId, stateCode, topicCity, 20),
    enabled: known,
    staleTime: 5 * 60_000,
    retry: 1,
  })
  const outcomes = useQuery({
    queryKey: ['topic-outcomes', storyId, stateCode ?? '', (stateCode && topicCity) || ''],
    queryFn: () => fetchTopicOutcomes(storyId, stateCode, topicCity),
    enabled: known,
    staleTime: 5 * 60_000,
    retry: 1,
  })
  const timeline = useQuery({
    queryKey: ['data-centers', 'sites-timeline', stateCode ?? ''],
    queryFn: () => fetchSitesTimeline(stateCode),
    enabled: isDc,
    staleTime: 10 * 60_000,
    retry: 1,
  })

  const caption = useQuery({
    queryKey: ['caption-facts', storyId, stateCode ?? ''],
    queryFn: () => fetchTopicCaptionFacts(storyId, stateCode),
    enabled: Boolean(def),
    staleTime: 5 * 60_000,
    retry: 1,
  })
  const meetings = useInfiniteQuery({
    queryKey: ['topic-story', def?.topicId, 'meetings', stateCode ?? '', 'people'],
    queryFn: ({ pageParam }) => fetchTopicMeetings(def!.topicId, { state: stateCode, limit: PAGE, offset: pageParam, sort: 'people' }),
    enabled: Boolean(def),
    initialPageParam: 0,
    getNextPageParam: (last, pages) => {
      const seen = pages.reduce((sum, page) => sum + page.items.length, 0)
      return seen < last.total ? seen : undefined
    },
  })
  const decisions = useQuery({
    queryKey: ['topic-story', def?.topicId, 'decisions', stateCode ?? '', 'split'],
    queryFn: () => fetchTopicDecisions(def!.topicId, { state: stateCode, limit: 6 }),
    enabled: Boolean(def),
  })
  const companies = useQuery({
    queryKey: ['topic-story', def?.topicId, 'companies', stateCode ?? ''],
    queryFn: async () =>
      ((await api.get(def!.companiesPath!, { params: stateCode ? { state: stateCode } : {} })).data?.companies ?? []) as { meetings: number; decisions: number }[],
    enabled: Boolean(def?.companiesPath),
    staleTime: 5 * 60_000,
  })
  const legislation = useQuery({
    queryKey: ['topic-legislation', storyId],
    queryFn: () => fetchTopicLegislation(storyId),
    enabled: Boolean(def),
    staleTime: 10 * 60_000,
    retry: 1,
  })
  const localActions = useQuery({
    queryKey: ['topic-local-actions', storyId, stateCode ?? 'national'],
    queryFn: () => fetchTopicLocalActions(storyId, stateCode),
    enabled: Boolean(def),
    staleTime: 5 * 60_000,
    retry: 1,
  })

  const placeName = stateName(stateCode)
  const dcScope: StoryScope = { stateCode, stateName: placeName, city: topicCity }
  const placeLabel = isDc ? storyScopeLabel(dcScope) : placeName ?? 'National'

  const dc = useMemo(() => {
    if (!isDc) return null
    const texts = DATA_CENTER_STORY.map((screen) => screenText(screen, charts.data, charts.status, dcScope))
    return dataCenterStoryPlan({
      screens: DATA_CENTER_STORY,
      texts,
      data: charts.data,
      status: charts.status,
      place: placeName ? storyScopeLabel(dcScope) : null,
      upcoming: { load: loadOf(upcoming, true), data: upcoming.data },
      nonprofits: { load: loadOf(nonprofits, true), data: nonprofits.data },
      outcomes: { load: loadOf(outcomes, true), data: outcomes.data },
      timeline: { load: loadOf(timeline, true), data: timeline.data },
    })
    // The plan is keyed on the payloads, not the query objects.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isDc, charts.data, charts.status, upcoming.data, upcoming.isPending, upcoming.isError, nonprofits.data, nonprofits.isPending, nonprofits.isError, outcomes.data, outcomes.isPending, outcomes.isError, timeline.data, timeline.isPending, timeline.isError, stateCode, city, placeName])

  const topic = useMemo(() => {
    if (!def) return null
    const facts = caption.data
    const counts = positionCounts(facts, facts?.meetings)
    const named = (companies.data ?? []).filter((row) => row.meetings + row.decisions > 0)
    const total = meetings.data?.pages[0]?.total ?? 0
    const plan = planTopicScreens({
      upcoming: upcomingAvailability(loadOf(upcoming, true), upcoming.data),
      nonprofits: nonprofitsAvailability(loadOf(nonprofits, true), nonprofits.data),
      outcomes: outcomesAvailability(loadOf(outcomes, true), outcomes.data),
      timeline: loadOf(caption, true) === 'loading' ? 'loading' : loadOf(caption, true) === 'error' ? 'error' : (facts?.meetings ?? 0) > 0 ? 'ready' : 'empty',
      positions: positionsAvailability(loadOf(caption, true), counts),
      bills: billsAvailability(loadOf(legislation, true), legislation.data, stateCode),
      actions: actionsAvailability(loadOf(localActions, true), localActions.data),
      companies: def.companiesPath
        ? loadOf(companies, true) === 'loading'
          ? 'loading'
          : loadOf(companies, true) === 'error'
            ? 'error'
            : named.length > 0
              ? 'ready'
              : 'empty'
        : 'absent',
      said: loadOf(meetings, true) === 'loading' ? 'loading' : loadOf(meetings, true) === 'error' ? 'error' : total > 0 ? 'ready' : 'empty',
      decided: loadOf(decisions, true) === 'loading' ? 'loading' : loadOf(decisions, true) === 'error' ? 'error' : (decisions.data?.total ?? 0) > 0 ? 'ready' : 'empty',
    })
    const stillLoading = [upcoming, nonprofits, outcomes, caption, meetings, decisions, legislation, localActions, ...(def.companiesPath ? [companies] : [])].some(
      (q) => q.isPending,
    )
    const eyebrows = new Map(TOPIC_STORY_SCREENS.map((screen) => [screen.id, screen.eyebrow]))
    return {
      rows: plan.dropped.map((row) => ({ id: row.id, eyebrow: eyebrows.get(row.id) ?? row.id, kind: row.kind, why: row.why })),
      pending: stillLoading,
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [def, caption.data, caption.isPending, caption.isError, companies.data, companies.isPending, companies.isError, meetings.data, meetings.isPending, meetings.isError, decisions.data, decisions.isPending, decisions.isError, legislation.data, legislation.isPending, legislation.isError, localActions.data, localActions.isPending, localActions.isError, upcoming.data, upcoming.isPending, upcoming.isError, nonprofits.data, nonprofits.isPending, nonprofits.isError, outcomes.data, outcomes.isPending, outcomes.isError, stateCode])

  const dcPending = isDc && (dc == null || !dc.ready)
  const topicPending = !isDc && (topics.pending || Boolean(topic?.pending))

  return {
    pending: isDc ? dcPending : topicPending,
    unknown: !isDc && !topics.pending && !def,
    title: isDc ? 'Data centers' : (def?.title ?? storyId),
    placeLabel,
    cityNote: !isDc && city && placeName ? `Topic stories are counted by state, so this is all of ${placeName}.` : null,
    rows: isDc ? (dc?.left ?? []) : (topic?.rows ?? []),
  }
}
