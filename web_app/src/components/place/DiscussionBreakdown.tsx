import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { fetchMeetings } from '../../api/meetings'
import api from '../../lib/api'
import { isProcedural, outcomeTone } from '../../utils/decisionOutcome'

interface BreakdownRow {
  label: string
  count: number
  pct: number
}

interface BreakdownResult {
  topics: BreakdownRow[]
  totalDecisions: number
  meetingsRead: number
  approvedCount: number
  deniedCount: number
  heldCount: number
  otherCount: number
  yesVotes: number
  noVotes: number
}

interface MeetingDetailLite {
  decisions?: Array<{
    event_decision_id?: string
    headline?: string | null
    primary_theme?: string | null
    outcome?: string | null
  }>
}

interface DecisionVoteLite {
  vote_tally?: { yes?: number | null; no?: number | null } | null
}

/**
 * Editorial monospace "DISCUSSION BREAKDOWN — SHARE OF DECISIONS" horizontal bar chart
 * plus the 2-column outcomes & vote-tally summary strip.
 * Computed strictly from real recorded decisions in the place's most recent meetings.
 */
export function useDiscussionBreakdown(jurisdictionId: string | undefined) {
  return useQuery({
    queryKey: ['town', 'discussion-breakdown', jurisdictionId],
    enabled: Boolean(jurisdictionId),
    staleTime: 30 * 60_000,
    retry: 0,
    queryFn: async (): Promise<BreakdownResult> => {
      const list = await fetchMeetings({ jurisdictionId: jurisdictionId!, sort: 'recent', limit: 6 })
      const meetings = list.items ?? []
      if (meetings.length === 0) {
        return { topics: [], totalDecisions: 0, meetingsRead: 0, approvedCount: 0, deniedCount: 0, heldCount: 0, otherCount: 0, yesVotes: 0, noVotes: 0 }
      }
      const details = await Promise.all(
        // A listed meeting we haven't read has no record of its own to ask for (#5628).
        meetings.filter((m) => m.meeting_id != null).map(async (m) => {
          try {
            const res = await api.get<MeetingDetailLite>(`/meeting/${m.meeting_id}`)
            return res.data
          } catch {
            return null
          }
        }),
      )
      const counts = new Map<string, number>()
      const decisionIds: string[] = []
      let total = 0
      let read = 0
      let approvedCount = 0
      let deniedCount = 0
      let heldCount = 0
      let otherCount = 0
      for (const d of details) {
        if (!d) continue
        read += 1
        for (const dec of d.decisions ?? []) {
          if (isProcedural(dec.headline)) continue // agenda and minutes votes (#5093)
          const theme = (dec.primary_theme || 'Other').trim()
          counts.set(theme, (counts.get(theme) ?? 0) + 1)
          total += 1
          const tone = outcomeTone(dec.outcome)
          if (tone === 'approved') approvedCount += 1
          else if (tone === 'denied') deniedCount += 1
          else if (tone === 'held') heldCount += 1
          else otherCount += 1
          if (dec.event_decision_id) decisionIds.push(dec.event_decision_id)
        }
      }
      let yesVotes = 0
      let noVotes = 0
      await Promise.all(
        decisionIds.slice(0, 40).map(async (did) => {
          try {
            const res = await api.get<DecisionVoteLite>(`/decision/${encodeURIComponent(did)}`)
            const vt = res.data?.vote_tally
            if (vt?.yes != null) yesVotes += Number(vt.yes)
            if (vt?.no != null) noVotes += Number(vt.no)
          } catch {
            // Skip individual decision fetch failures quietly.
          }
        }),
      )
      const topics = Array.from(counts.entries())
        .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
        .slice(0, 9)
        .map(([label, count]) => ({
          label,
          count,
          pct: total > 0 ? Math.round((count / total) * 100) : 0,
        }))
      return { topics, totalDecisions: total, meetingsRead: read, approvedCount, deniedCount, heldCount, otherCount, yesVotes, noVotes }
    },
  })
}

export default function DiscussionBreakdown({
  jurisdictionId,
  placeName,
}: {
  jurisdictionId: string | undefined
  placeName: string
}) {
  const [mode, setMode] = useState<'topic' | 'person'>('topic')
  const { data, isPending } = useDiscussionBreakdown(jurisdictionId)

  if (isPending || !data || data.topics.length === 0) return null

  const maxPct = Math.max(...data.topics.map((r) => r.pct), 1)
  const totalVotes = data.yesVotes + data.noVotes
  const noVotePct = (data.noVotes / totalVotes) * 100
  const yesVotePct = (data.yesVotes / totalVotes) * 100

  return (
    <section
      aria-labelledby="discussion-breakdown-heading"
      data-testid="discussion-breakdown"
      className="mt-10 space-y-5"
    >
      {/* 2-column editorial outcomes & vote-tally summary strip */}
      <div
        className="grid overflow-hidden rounded-sm border border-stone-300 bg-white sm:grid-cols-2"
        data-testid="outcomes-summary-strip"
      >
        <div className="p-5 sm:border-r sm:border-stone-300 border-b sm:border-b-0 border-stone-300">
          <p className="font-mono text-xs tracking-[0.14em] text-stone-700">
            Recorded decisions
          </p>
          <p className="mt-1.5 font-serif text-2xl sm:text-[26px] leading-tight text-stone-900">
            <span className="text-[#b91c1c]">{data.deniedCount} denied</span>
            <span className="mx-2 text-stone-400">·</span>
            <span className="text-[#15803d]">{data.approvedCount} approved</span>
            {data.heldCount > 0 && (
              <>
                <span className="mx-2 text-stone-400">·</span>
                <span className="text-[#b45309]">{data.heldCount} on hold</span>
              </>
            )}
            {data.otherCount > 0 && (
              <>
                <span className="mx-2 text-stone-400">·</span>
                <span className="text-stone-600">{data.otherCount} other</span>
              </>
            )}
          </p>
          <div className="mt-3 flex flex-wrap gap-1" aria-hidden="true">
            {Array.from({ length: Math.min(data.deniedCount, 40) }).map((_, i) => (
              <span key={`d-${i}`} className="h-3.5 w-3.5 bg-[#dc2626]" />
            ))}
            {Array.from({ length: Math.min(data.approvedCount, 40) }).map((_, i) => (
              <span key={`a-${i}`} className="h-3.5 w-3.5 bg-[#16a34a]" />
            ))}
            {Array.from({ length: Math.min(data.heldCount, 40) }).map((_, i) => (
              <span key={`h-${i}`} className="h-3.5 w-3.5 bg-[#d97706]" />
            ))}
            {Array.from({ length: Math.min(data.otherCount, 40) }).map((_, i) => (
              <span key={`o-${i}`} className="h-3.5 w-3.5 bg-stone-400" />
            ))}
          </div>
        </div>

        <div className="p-5">
          <p className="font-mono text-xs tracking-[0.14em] text-stone-700">
            Recorded committee votes
          </p>
          {totalVotes > 0 ? (
            <>
              <p className="mt-1.5 font-serif text-2xl sm:text-[26px] leading-tight text-stone-900">
                <span className="text-[#b91c1c]">{data.noVotes.toLocaleString()} no</span>
                <span className="mx-2 text-stone-400">·</span>
                <span className="text-[#15803d]">{data.yesVotes.toLocaleString()} yes</span>
              </p>
              <div className="mt-3 flex h-3.5 w-full overflow-hidden bg-stone-200" aria-hidden="true">
                {noVotePct > 0 && (
                  <div className="h-full bg-[#dc2626]" style={{ width: `${noVotePct}%` }} />
                )}
                {yesVotePct > 0 && (
                  <div className="h-full bg-[#16a34a]" style={{ width: `${yesVotePct}%` }} />
                )}
              </div>
            </>
          ) : (
            // Nothing counted isn't a 0 to 0 vote (#5552).
            <p className="mt-1.5 text-base text-stone-700" data-testid="no-vote-counts">
              No vote counts on record for these decisions.
            </p>
          )}
        </div>
      </div>

      {/* Monospace horizontal bar chart */}
      <div className="rounded-xl border border-stone-300 bg-[#f6e8e1] p-5 sm:p-6 font-mono text-stone-900">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-stone-900 pb-2.5">
        <h2
          id="discussion-breakdown-heading"
          className="text-xs sm:text-sm font-semibold tracking-[0.14em] text-stone-900"
        >
          Discussion breakdown — share of {placeName} decisions
        </h2>
        <div className="inline-flex rounded border border-stone-700 bg-white/70 text-[11px] font-semibold tracking-wider" role="group" aria-label="Breakdown view">
          <button
            type="button"
            aria-pressed={mode === 'topic'}
            onClick={() => setMode('topic')}
            className={`px-2.5 py-1 ${mode === 'topic' ? 'bg-stone-900 text-white' : 'text-stone-800 hover:bg-stone-200/70'}`}
          >
            By topic
          </button>
          <button
            type="button"
            aria-pressed={mode === 'person'}
            onClick={() => setMode('person')}
            className={`px-2.5 py-1 ${mode === 'person' ? 'bg-stone-900 text-white' : 'text-stone-800 hover:bg-stone-200/70'}`}
          >
            By person
          </button>
        </div>
      </div>

      {mode === 'topic' ? (
        <ul className="mt-4 space-y-2.5" data-testid="discussion-breakdown-bars">
          {data.topics.map((row) => (
            <li key={row.label} className="grid grid-cols-[minmax(140px,1fr)_1fr] sm:grid-cols-[minmax(220px,360px)_1fr] items-center gap-3 sm:gap-5">
              <span
                className="truncate text-xs sm:text-[13px] tracking-[0.06em] text-stone-900"
                title={`${row.label} (${row.count} of ${data.totalDecisions} decisions)`}
              >
                {row.label}
              </span>
              <div className="flex items-center gap-2.5">
                <div
                  aria-hidden="true"
                  className="h-4 sm:h-[18px] bg-stone-900 transition-all duration-300"
                  style={{ width: `${Math.max((row.pct / maxPct) * 78, 3)}%` }}
                />
                <span className="shrink-0 text-xs sm:text-[13px] font-semibold tabular-nums text-stone-900">
                  {row.pct}%
                </span>
              </div>
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-4 text-xs sm:text-[13px] leading-relaxed text-stone-800" data-testid="discussion-breakdown-person-empty">
          Individual speaker time and named-official shares are not on record yet for {placeName}’s {data.meetingsRead} most recent meetings. Once speaker-diarized records are published, they will appear here automatically.
        </p>
      )}

      <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-stone-400/70 pt-2.5 text-[11px] tracking-[0.08em] text-stone-700">
        <span>
          Based on {data.totalDecisions} recorded decisions across the {data.meetingsRead} most recent {placeName} meetings. Votes on the agenda and minutes are left out.
        </span>
        <span
          className="cursor-help rounded-full border border-stone-500 px-1.5 py-0.5 text-[10px] font-semibold"
          title="For information and research only. CommunityOne is a nonprofit and takes no position on legislation, ballot measures, candidates, parties or religion."
        >
          ⓘ How calculated
        </span>
      </div>
      <p className="mt-2 font-sans text-[11px] text-stone-600">
        For information and research only. CommunityOne is a nonprofit and takes no position on legislation, ballot measures, candidates, parties or religion.
      </p>
      </div>
    </section>
  )
}
