import { useQuery } from '@tanstack/react-query'
import api from '../lib/api'
import { isProcedural, outcomeTone } from '../utils/decisionOutcome'

export interface MeetingHeadlineDecision {
  event_decision_id: string
  headline: string
  outcome: string | null
  primary_theme: string | null
  decision_statement?: string | null
  vote_tally?: { yes?: number | null; no?: number | null } | null
  leaders_for?: string[]
  leaders_against?: string[]
  approvedCount?: number
  deniedCount?: number
  heldCount?: number
  otherCount?: number
}

interface MeetingByVideo {
  event_meeting_id: number | null
}

interface MeetingDetailLite {
  event_meeting_id: number
  body_name?: string | null
  decisions?: Array<{
    event_decision_id: string
    headline: string
    outcome: string | null
    primary_theme: string | null
  }>
  summary?: { text?: string | null } | null
}

interface DecisionDetailLite {
  event_decision_id: string
  headline?: string | null
  decision_statement?: string | null
  outcome?: string | null
  primary_theme?: string | null
  vote_tally?: { yes?: number | null; no?: number | null } | null
  meeting_record?: Array<{
    speaker_name?: string | null
    name?: string | null
    position?: string | null
    vote?: string | null
  }> | null
}

function pickSubstantiveDecision(decisions: MeetingDetailLite['decisions']): NonNullable<MeetingDetailLite['decisions']>[number] | null {
  if (!decisions || decisions.length === 0) return null
  const substantive = decisions.filter((d) => d.headline && !isProcedural(d.headline))
  if (substantive.length === 0) return null
  // Prioritize conflict/denied/contested items first over routine unanimous approvals.
  const denied = substantive.find((d) => outcomeTone(d.outcome) === 'denied')
  if (denied) return denied
  const held = substantive.find((d) => outcomeTone(d.outcome) === 'held')
  if (held) return held
  const other = substantive.find((d) => outcomeTone(d.outcome) === 'neutral')
  if (other) return other
  return substantive[substantive.length - 1]
}

export function formatDecisionTooltip(decision: MeetingHeadlineDecision): string {
  const parts: string[] = []
  const yes = decision.vote_tally?.yes
  const no = decision.vote_tally?.no
  const tally = yes != null && no != null ? ` (${yes}–${no})` : ''
  if (decision.outcome) parts.push(`${decision.outcome}${tally}`)
  if (decision.leaders_for && decision.leaders_for.length > 0) {
    parts.push(`For: ${decision.leaders_for.join(', ')}`)
  }
  if (decision.leaders_against && decision.leaders_against.length > 0) {
    parts.push(`Against: ${decision.leaders_against.join(', ')}`)
  }
  if ((!decision.leaders_for || decision.leaders_for.length === 0) && (!decision.leaders_against || decision.leaders_against.length === 0)) {
    parts.push('Individual leader votes not on record for this item')
  }
  if (decision.decision_statement) parts.push(decision.decision_statement)
  return parts.join(' · ')
}

/** Fetches the substantive decision (plus outcome, vote tally, and any recorded leaders) for a meeting video (#5053). */
export function useMeetingHeadline(videoId: string | null | undefined, enabled: boolean) {
  return useQuery({
    queryKey: ['meeting-headline', videoId],
    enabled: Boolean(videoId) && enabled && !String(videoId).startsWith('openpublica:'),
    staleTime: 30 * 60_000,
    retry: 0,
    queryFn: async (): Promise<MeetingHeadlineDecision | null> => {
      const byVideo = await api.get<MeetingByVideo>(`/meeting/by-video/${encodeURIComponent(videoId!)}`)
      const id = byVideo.data?.event_meeting_id
      if (!id) return null
      const detail = await api.get<MeetingDetailLite>(`/meeting/${id}`)
      // Agenda and minutes votes would count as approvals no reader came for (#5093).
      const allDecisions = (detail.data?.decisions ?? []).filter((x) => !isProcedural(x.headline))
      let approvedCount = 0
      let deniedCount = 0
      let heldCount = 0
      let otherCount = 0
      for (const dec of allDecisions) {
        const tone = outcomeTone(dec.outcome)
        if (tone === 'approved') approvedCount += 1
        else if (tone === 'denied') deniedCount += 1
        else if (tone === 'held') heldCount += 1
        else otherCount += 1
      }
      const picked = pickSubstantiveDecision(allDecisions)
      if (!picked) return null
      try {
        const dRes = await api.get<DecisionDetailLite>(`/decision/${encodeURIComponent(picked.event_decision_id)}`)
        const d = dRes.data
        const leadersFor: string[] = []
        const leadersAgainst: string[] = []
        for (const r of d.meeting_record ?? []) {
          const person = (r.speaker_name || r.name || '').trim()
          if (!person) continue
          const stance = (r.vote || r.position || '').toLowerCase()
          if (/\b(yes|aye|for|support|favor)\b/.test(stance)) leadersFor.push(person)
          else if (/\b(no|nay|against|oppose)\b/.test(stance)) leadersAgainst.push(person)
        }
        return {
          event_decision_id: picked.event_decision_id,
          headline: d.headline || picked.headline,
          outcome: d.outcome ?? picked.outcome,
          primary_theme: d.primary_theme ?? picked.primary_theme,
          decision_statement: d.decision_statement ?? null,
          vote_tally: d.vote_tally ?? null,
          leaders_for: Array.from(new Set(leadersFor)),
          leaders_against: Array.from(new Set(leadersAgainst)),
          approvedCount,
          deniedCount,
          heldCount,
          otherCount,
        }
      } catch {
        return {
          event_decision_id: picked.event_decision_id,
          headline: picked.headline,
          outcome: picked.outcome,
          primary_theme: picked.primary_theme,
          approvedCount,
          deniedCount,
          heldCount,
          otherCount,
        }
      }
    },
  })
}
