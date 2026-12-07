import { useMemo } from 'react'
import { useQuery } from '@tanstack/react-query'
import { fetchTopicUpcoming, type UpcomingItem } from '../../../api/topicUpcoming'
import { formatDay } from './format'
import { cleanQuote } from './quotes'

export interface LabMeeting {
  id: string
  date: string
  dateLabel: string
  title: string
  where: string
  sourceUrl: string
  sourceLabel: string
  quote: string | null
  topicLabel: string
  scopeNote: string | null
}

function toMeeting(item: UpcomingItem, topicLabel: string, scopeNote: string | null): LabMeeting | null {
  if (!item.source_url || !item.date) return null
  return {
    id: item.upcoming_id,
    date: item.date,
    dateLabel: formatDay(item.date) ?? item.date,
    title: item.title || item.body_name || 'Public meeting',
    where: [item.jurisdiction_name, item.state].filter(Boolean).join(', '),
    sourceUrl: item.source_url,
    sourceLabel: item.source_label || 'Official source',
    quote: cleanQuote(item.matched_text),
    topicLabel,
    scopeNote,
  }
}

export function useUpcoming(stateCode: string | null, city: string | null, stateName: string | null) {
  const dc = useQuery({
    queryKey: ['lab-grok', 'upcoming', 'data-centers', stateCode ?? '', city ?? ''],
    queryFn: () => fetchTopicUpcoming('data-centers', stateCode, city, 8),
    staleTime: 5 * 60_000,
  })
  const flock = useQuery({
    queryKey: ['lab-grok', 'upcoming', 'license-plate-readers', stateCode ?? '', city ?? ''],
    queryFn: () => fetchTopicUpcoming('license-plate-readers', stateCode, city, 8),
    staleTime: 5 * 60_000,
  })
  const askedEmpty = Boolean((city || stateCode) && dc.data && flock.data && dc.data.items.length + flock.data.items.length === 0)
  const dcWide = useQuery({
    queryKey: ['lab-grok', 'upcoming-wide', 'data-centers', stateCode ?? ''],
    queryFn: () => fetchTopicUpcoming('data-centers', stateCode, null, 6),
    enabled: Boolean(city && askedEmpty),
    staleTime: 5 * 60_000,
  })
  const flockWide = useQuery({
    queryKey: ['lab-grok', 'upcoming-wide', 'license-plate-readers', stateCode ?? ''],
    queryFn: () => fetchTopicUpcoming('license-plate-readers', stateCode, null, 6),
    enabled: Boolean(city && askedEmpty),
    staleTime: 5 * 60_000,
  })
  const stateEmpty = city
    ? Boolean(dcWide.data && flockWide.data && dcWide.data.items.length + flockWide.data.items.length === 0)
    : askedEmpty
  const showNational = Boolean(stateCode && askedEmpty && stateEmpty)
  const dcNation = useQuery({
    queryKey: ['lab-grok', 'upcoming-nation', 'data-centers'],
    queryFn: () => fetchTopicUpcoming('data-centers', null, null, 6),
    enabled: showNational,
    staleTime: 5 * 60_000,
  })
  const flockNation = useQuery({
    queryKey: ['lab-grok', 'upcoming-nation', 'license-plate-readers'],
    queryFn: () => fetchTopicUpcoming('license-plate-readers', null, null, 6),
    enabled: showNational,
    staleTime: 5 * 60_000,
  })

  const meetings = useMemo(() => {
    const note = showNational
      ? city
        ? `Nothing upcoming in ${city} or ${stateName}. These are the soonest in the United States.`
        : `Nothing upcoming in ${stateName}. These are the soonest in the United States.`
      : city && askedEmpty
        ? `Nothing upcoming in ${city}. These are the soonest in ${stateName}.`
        : null
    const source = showNational
      ? { dc: dcNation.data?.items ?? [], flock: flockNation.data?.items ?? [] }
      : city && askedEmpty
        ? { dc: dcWide.data?.items ?? [], flock: flockWide.data?.items ?? [] }
        : { dc: dc.data?.items ?? [], flock: flock.data?.items ?? [] }
    const rows = [
      { label: 'Data centers', items: source.dc },
      { label: 'Flock cameras', items: source.flock },
    ]
    const seen = new Set<string>()
    const out: LabMeeting[] = []
    for (const row of rows) {
      for (const item of row.items) {
        const meeting = toMeeting(item, row.label, note)
        if (!meeting) continue
        const key = `${meeting.date}|${meeting.title.toLowerCase()}|${meeting.where.toLowerCase()}`
        if (seen.has(meeting.id) || seen.has(key)) continue
        seen.add(meeting.id)
        seen.add(key)
        out.push(meeting)
      }
    }
    return out.sort((a, b) => a.date.localeCompare(b.date))
  }, [askedEmpty, city, dc.data, dcNation.data, dcWide.data, flock.data, flockNation.data, flockWide.data, showNational, stateName])

  const waitingForState = Boolean(city && askedEmpty && (dcWide.isPending || flockWide.isPending))
  const waitingForNation = showNational && (dcNation.isPending || flockNation.isPending)
  return {
    meetings,
    pending: dc.isPending || flock.isPending || waitingForState || waitingForNation,
    error: dc.isError && flock.isError,
    widenNote: meetings[0]?.scopeNote ?? null,
    scopeLabel: showNational ? 'National' : city && askedEmpty ? (stateName ?? 'the state') : null,
  }
}
