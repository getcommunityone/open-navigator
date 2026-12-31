// The share of a meeting by topic and by speaker (#5835), only from what the record holds: Open Publica's topic shares, and
// the timed speaker turns. Nothing is estimated: with no shares or no usable times there is nothing to show.
import type { SpeakerRole, SpeakerTurn } from '../components/SpeakerTurnTranscript'
import { topicKey, topicName } from './topicWords'

export interface TopicShare {
  key: string
  label: string
  pct: number
}

/** "27%", or "<1%" for a share that isn't zero but rounds to it. */
export function pctText(pct: number): string {
  return pct > 0 && pct < 0.5 ? '<1%' : `${Math.round(pct)}%`
}

/** Open Publica's topics with a share on record, largest first. One written two ways is one topic. */
export function topicShares(topics: readonly { topic: string; conversation_percentage?: number | null }[] | null | undefined): TopicShare[] {
  const byKey = new Map<string, TopicShare>()
  for (const t of topics ?? []) {
    const pct = t.conversation_percentage
    if (!t.topic?.trim() || typeof pct !== 'number' || !(pct > 0)) continue
    const key = topicKey(t.topic)
    const seen = byKey.get(key)
    if (seen) seen.pct += pct
    else byKey.set(key, { key, label: topicName(t.topic), pct })
  }
  return [...byKey.values()].sort((a, b) => b.pct - a.pct || a.label.localeCompare(b.label))
}

/** Two rows of four on a computer, four rows of two on a phone: a typical meeting has 8 topics, and the most is 37 (#5945). */
export const FIRST_TOPICS = 8

/** The topics shown before "Show all": the largest, and the one the page is filtered to when it is further down. */
export function firstTopics(shares: readonly TopicShare[], picked: TopicShare | null): readonly TopicShare[] {
  const first = shares.slice(0, FIRST_TOPICS)
  return !picked || first.some((s) => s.key === picked.key) ? first : [...first, picked]
}

/** The topic a link names, if this meeting has it. */
export function pickTopic(asked: string | null | undefined, shares: readonly TopicShare[]): TopicShare | null {
  const key = topicKey(asked ?? '')
  return shares.find((s) => s.key === key) ?? null
}

/** The address after a topic is pressed: that topic, or none when it was already on. The rest of the address stays. */
export function pressTopic(params: URLSearchParams, topic: TopicShare | null): URLSearchParams {
  const next = new URLSearchParams(params)
  if (topic && topicKey(next.get('topic') ?? '') !== topic.key) next.set('topic', topic.label)
  else next.delete('topic')
  return next
}

/** Not a subject: how the meeting was run, or what fitted nowhere. */
const NO_SUBJECT = /^(?:procedural|miscellaneous|other|general)$/

/** What the bars say: the subject with the largest share. Running the meeting is a topic too, but never the title. */
export function topicsTitle(shares: readonly TopicShare[]): string {
  const lead = shares.find((s) => !NO_SUBJECT.test(s.key))
  return lead ? `${lead.label}: ${pctText(lead.pct)} of the conversation at this meeting` : 'What this meeting talked about'
}

export interface SpeakerShare {
  key: string
  role: SpeakerRole
  /** The name the record serves, or null for everyone in this role it doesn't name. */
  name: string | null
  seconds: number
  pct: number
}

export interface SpeakerShares {
  rows: SpeakerShare[]
  roles: { role: SpeakerRole; pct: number }[]
  /** The speaking time the shares are of. */
  seconds: number
  /** The recording between the turns we serve: what was said there is left out for privacy. */
  leftOutSeconds: number
  /** Turns before the first or after the last one served are left out too, and the record doesn't say for how long. */
  leftOutUntimed: boolean
}

const ROLES: readonly SpeakerRole[] = ['official', 'staff', 'public', 'unknown']

/** A turn runs to the start of the next one, so a recess is timed as the last words before it. */
const LONG_TURN = 30
const LONG_HELD_BACK_TURN = 300
/** Speech runs at about 14 characters a second in our transcripts; under 2 over a long turn is silence. */
const SILENT = 2
/** With more silences than this among the turns, the times themselves are wrong. */
const MOST_SILENCES = 0.1

/**
 * Each speaker's share of the timed speaking. Null when there is none, or when the times can't be trusted. Speakers the
 * record doesn't name are one group for each role: a voice's label in the transcript is not a name, and the same person can
 * have several.
 */
export function speakerShares(turns: readonly SpeakerTurn[] | null | undefined): SpeakerShares | null {
  const by = new Map<string, SpeakerShare>()
  let total = 0
  let timed = 0
  let silences = 0
  let leftOutSeconds = 0
  // A turn ends where the next one starts, served or not. The first turn of a transcript is T1, and only its last has no end.
  let end: number | null = null
  for (const t of turns ?? []) {
    if (end !== null) leftOutSeconds += Math.max(0, t.start_seconds - end)
    end = t.end_seconds ?? null
    const secs = t.end_seconds == null ? 0 : t.end_seconds - t.start_seconds
    if (!(secs > 0)) continue
    timed += 1
    const said = (t.text ?? '').trim()
    if (said ? secs > LONG_TURN && said.length / secs < SILENT : secs > LONG_HELD_BACK_TURN) {
      silences += 1
      continue
    }
    const role = ROLES.includes(t.speaker_role) ? t.speaker_role : 'unknown'
    const name = (t.speaker_display ?? '').trim() || null
    const key = `${role}|${name ?? ''}`
    const row = by.get(key) ?? { key, role, name, seconds: 0, pct: 0 }
    row.seconds += secs
    total += secs
    by.set(key, row)
  }
  if (total === 0 || silences > Math.max(1, timed * MOST_SILENCES)) return null
  const share = (seconds: number) => (seconds / total) * 100
  const rows = [...by.values()].map((r) => ({ ...r, pct: share(r.seconds) })).sort((a, b) => b.seconds - a.seconds || a.key.localeCompare(b.key))
  const roles = ROLES.map((role) => ({ role, pct: share(rows.reduce((n, r) => (r.role === role ? n + r.seconds : n), 0)) })).filter((r) => r.pct > 0)
  const leftOutUntimed = end !== null || /^T(?!1$)\d+$/.test(turns?.[0]?.turn_id ?? '')
  return { rows, roles, seconds: total, leftOutSeconds, leftOutUntimed }
}

const UNNAMED: Record<SpeakerRole, string> = {
  official: 'Officials not named',
  staff: 'Staff not named',
  public: 'Public speakers not named',
  unknown: 'Unnamed speakers',
}

export function speakerName(row: Pick<SpeakerShare, 'role' | 'name'>): string {
  return row.name ?? UNNAMED[row.role]
}

const WHO: Partial<Record<SpeakerRole, string>> = { official: 'officials', staff: 'staff', public: 'the public' }

/** With less than 1% left out, no share can be off by more than a point. */
const LITTLE_LEFT_OUT = 0.01

/** Enough is left out for privacy to change the shares: more of it is residents speaking than officials. */
export function muchLeftOut({ seconds, leftOutSeconds, leftOutUntimed }: SpeakerShares): boolean {
  return leftOutUntimed || leftOutSeconds > (seconds + leftOutSeconds) * LITTLE_LEFT_OUT
}

/** "About 5 minutes of the recording is left out for privacy", or null when nothing is. */
export function leftOutText({ leftOutSeconds: s, leftOutUntimed }: SpeakerShares): string | null {
  if (s <= 0 && !leftOutUntimed) return null
  const amount = leftOutUntimed
    ? s < 60 ? 'Part' : `At least ${speakingTime(Math.floor(s / 60) * 60)}`
    : s < 60 ? 'Less than a minute' : `About ${speakingTime(s)}`
  return `${amount} of the recording is left out for privacy`
}

/** "Officials spoke for 78% of the time, the public for 9%". A plain title when too much is left out, or we can't tell who
 *  spoke most. */
export function speakersTitle(shares: SpeakerShares): string {
  const { roles } = shares
  if (muchLeftOut(shares)) return 'Who spoke at this meeting'
  const pct = (role: SpeakerRole) => roles.find((r) => r.role === role)?.pct ?? 0
  const lead = [...roles].sort((a, b) => b.pct - a.pct)[0]
  const who = WHO[lead.role]
  if (!who) return 'Who spoke at this meeting'
  const second = (['public', 'official', 'staff'] as const).find((r) => r !== lead.role && pct(r) > 0)
  const say = (p: number) => pctText(p).replace('<1%', 'less than 1%')
  return `${who[0].toUpperCase()}${who.slice(1)} spoke for ${say(lead.pct)} of the time${second ? `, ${WHO[second]} for ${say(pct(second))}` : ''}`
}

/** "1 hour 42 minutes" of speaking, for the note behind the ⓘ. */
export function speakingTime(seconds: number): string {
  const mins = Math.max(1, Math.round(seconds / 60))
  const h = Math.floor(mins / 60)
  const m = mins % 60
  const one = (n: number, unit: string) => (n > 0 ? [`${n} ${unit}${n === 1 ? '' : 's'}`] : [])
  return [...one(h, 'hour'), ...one(m, 'minute')].join(' ')
}
