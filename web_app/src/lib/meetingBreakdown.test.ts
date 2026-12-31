import { describe, expect, it } from 'vitest'
import type { SpeakerRole, SpeakerTurn } from '../components/SpeakerTurnTranscript'
import { FIRST_TOPICS, firstTopics, leftOutText, pctText, pickTopic, pressTopic, speakerName, speakerShares, speakersTitle, speakingTime, topicShares, topicsTitle } from './meetingBreakdown'

// Test fixtures, not records.
const words = (seconds: number) => 'x'.repeat(seconds * 14)
type Spec = [role: SpeakerRole, name: string | null, seconds: number | null, text?: string | null, label?: string]
/** Left out for privacy, for so many seconds: the API serves no turn. */
const leftOut = (seconds: number): number => seconds
/** A meeting's turns as the API serves them: each ends where the next starts, and the last has no end. */
const meeting = (...specs: (Spec | number)[]): SpeakerTurn[] => {
  let at = 0
  return [...specs, ['official', null, null, 'Adjourned.'] as Spec].flatMap((spec, i) => {
    const start = at
    if (typeof spec === 'number') {
      at += spec
      return []
    }
    const [role, name, seconds, text = words(seconds ?? 1), label = 's1:S1'] = spec
    at += seconds ?? 0
    return [{ turn_id: `T${i + 1}`, start_seconds: start, end_seconds: seconds === null ? null : at, speaker_label: label, speaker_role: role, speaker_display: name, text }]
  })
}

describe('the topics shown first (#5945)', () => {
  const shares = topicShares(Array.from({ length: 12 }, (_, i) => ({ topic: `Topic ${i}`, conversation_percentage: 40 - i })))

  it('are the largest, with the one the page is filtered to added when it is further down', () => {
    expect(firstTopics(shares, null)).toEqual(shares.slice(0, FIRST_TOPICS))
    expect(firstTopics(shares, shares[2]!)).toEqual(shares.slice(0, FIRST_TOPICS))
    expect(firstTopics(shares, shares[10]!)).toEqual([...shares.slice(0, FIRST_TOPICS), shares[10]])
  })

  it('are all of them at a meeting with few', () => {
    expect(firstTopics(shares.slice(0, 3), null)).toHaveLength(3)
  })
})

describe('share of the meeting by topic (#5835)', () => {
  it('shows Open Publica’s shares as given, largest first, one row for a topic written two ways', () => {
    const shares = topicShares([
      { topic: 'Parks And Recreation', conversation_percentage: 5 },
      { topic: 'Zoning', conversation_percentage: 40 },
      { topic: 'Parks and Recreation', conversation_percentage: 10 },
    ])
    expect(shares.map((s) => [s.label, s.pct])).toEqual([['Zoning', 40], ['Parks and Recreation', 15]])
    expect(topicsTitle(shares)).toBe('Zoning: 40% of the conversation at this meeting')
  })

  it('never fills in a share the record doesn’t give', () => {
    expect(topicShares(null)).toEqual([])
    expect(topicShares([{ topic: 'Zoning', conversation_percentage: null }, { topic: 'Budget' }, { topic: 'Parks', conversation_percentage: 0 }])).toEqual([])
  })

  it('leads with a subject, not with how the meeting was run', () => {
    const run = { topic: 'Procedural', conversation_percentage: 60 }
    expect(topicsTitle(topicShares([run, { topic: 'Budget', conversation_percentage: 40 }]))).toBe('Budget: 40% of the conversation at this meeting')
    expect(topicsTitle(topicShares([run]))).toBe('What this meeting talked about')
  })

  it('reads the topic a link names, however it is written, and only one this meeting has', () => {
    const shares = topicShares([{ topic: 'Short Term Rentals', conversation_percentage: 12 }])
    expect(pickTopic('short-term-rentals', shares)?.label).toBe('Short Term Rentals')
    expect(pickTopic('data-centers', shares)).toBeNull()
    expect(pickTopic(null, shares)).toBeNull()
  })

  it('turns a topic on when pressed, off when pressed again, and leaves the rest of the address alone', () => {
    const [rentals, zoning] = topicShares([{ topic: 'Short Term Rentals', conversation_percentage: 12 }, { topic: 'Zoning', conversation_percentage: 5 }])
    const on = pressTopic(new URLSearchParams('t=90'), rentals)
    expect(on.toString()).toBe('t=90&topic=Short+Term+Rentals')
    expect(pressTopic(on, zoning).get('topic')).toBe('Zoning')
    expect(pressTopic(on, rentals).toString()).toBe('t=90')
    expect(pressTopic(new URLSearchParams('topic=short-term-rentals'), rentals).toString()).toBe('')
    expect(pressTopic(new URLSearchParams('topic=unknown'), null).toString()).toBe('')
  })
})

describe('share of the meeting by speaker (#5835)', () => {
  it('adds up the timed turns by the name the record serves', () => {
    const s = speakerShares(meeting(['official', 'Sam Smith', 30], ['public', 'Jane D.', 10], ['official', 'Sam Smith', 30], ['staff', null, 30]))
    expect(s?.rows.map((r) => [speakerName(r), r.role, Math.round(r.pct)])).toEqual([
      ['Sam Smith', 'official', 60],
      ['Staff not named', 'staff', 30],
      ['Jane D.', 'public', 10],
    ])
    expect(s && speakersTitle(s)).toBe('Officials spoke for 60% of the time, the public for 10%')
  })

  it('never shows a voice’s label: speakers with no name are one group for each role', () => {
    const s = speakerShares(meeting(['public', null, 20, undefined, 's1:S3'], ['public', null, 20, undefined, 's2:S4'], ['unknown', null, 5, undefined, 's1:S9']))
    expect(s?.rows.map(speakerName)).toEqual(['Public speakers not named', 'Unnamed speakers'])
    expect(JSON.stringify(s)).not.toMatch(/S\d/)
  })

  it('has nothing to show with no turns, or none with an end', () => {
    expect(speakerShares(null)).toBeNull()
    expect(speakerShares([])).toBeNull()
    expect(speakerShares(meeting())).toBeNull()
  })

  it('says how much is left out for privacy, and makes no claim about who spoke most when it matters', () => {
    const some = speakerShares(meeting(['official', null, 210], leftOut(250), ['public', null, 30], leftOut(47), ['official', null, 40]))
    expect(some).toMatchObject({ seconds: 280, leftOutSeconds: 297, leftOutUntimed: false })
    expect(some && speakersTitle(some)).toBe('Who spoke at this meeting')
    expect(some && leftOutText(some)).toBe('About 5 minutes of the recording is left out for privacy')

    // Under 1%, the title's figures can't be off by more than a point.
    const little = speakerShares(meeting(['official', null, 1500], leftOut(20), ['public', null, 500]))
    expect(little && speakersTitle(little)).toBe('Officials spoke for 75% of the time, the public for 25%')
    expect(little && leftOutText(little)).toBe('Less than a minute of the recording is left out for privacy')

    const none = speakerShares(meeting(['official', null, 40], ['public', null, 10]))
    expect(none && leftOutText(none)).toBeNull()
  })

  it('knows when the start or the end of the meeting is left out, which has no length on record', () => {
    const start = speakerShares(meeting(leftOut(41), ['official', null, 60]))
    const end = speakerShares(meeting(['official', null, 60], ['public', null, 30]).slice(0, 2))
    for (const s of [start, end]) {
      expect(s && speakersTitle(s)).toBe('Who spoke at this meeting')
      expect(s && leftOutText(s)).toBe('Part of the recording is left out for privacy')
    }
    const both = speakerShares(meeting(leftOut(41), ['official', null, 60], leftOut(130), ['public', null, 30]))
    expect(both && leftOutText(both)).toBe('At least 2 minutes of the recording is left out for privacy')
    // A recording that starts before anyone speaks has nothing left out.
    const late = meeting(['official', null, 60], ['public', null, 30]).map((t) => ({ ...t, start_seconds: t.start_seconds + 353, end_seconds: t.end_seconds == null ? null : t.end_seconds + 353 }))
    expect(speakerShares(late)).toMatchObject({ leftOutSeconds: 0, leftOutUntimed: false })
  })

  it('leaves out a recess timed as the last words before it, and keeps a held-back turn', () => {
    const s = speakerShares(meeting(['official', null, 30], ['official', null, 11000, 'We are in recess.'], ['public', null, 90, null]))
    expect(s?.seconds).toBe(120)
    expect(s && speakersTitle(s)).toBe('The public spoke for 75% of the time, officials for 25%')
  })

  it('shows nothing when many turns are near silent: the times are wrong', () => {
    expect(speakerShares(meeting(['official', null, 30], ['public', null, 700, 'Thank you.'], ['public', null, 800, 'I object.']))).toBeNull()
  })

  it('does not say who spoke most when it can’t tell their role', () => {
    const s = speakerShares(meeting(['unknown', null, 30], ['official', null, 10]))
    expect(s && speakersTitle(s)).toBe('Who spoke at this meeting')
  })

  it('writes small shares and times in plain words', () => {
    expect([pctText(0.2), pctText(0.6), pctText(27.4)]).toEqual(['<1%', '1%', '27%'])
    expect([speakingTime(20), speakingTime(3600), speakingTime(6120)]).toEqual(['1 minute', '1 hour', '1 hour 42 minutes'])
  })
})
