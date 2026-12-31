import { describe, expect, it } from 'vitest'
import type { SpeakerRole, SpeakerTurn } from '../components/SpeakerTurnTranscript'
import { pctText, pickTopic, pressTopic, speakerName, speakerShares, speakersTitle, speakingTime, topicShares, topicsTitle } from './meetingBreakdown'

// Test fixtures, not records.
const words = (seconds: number) => 'x'.repeat(seconds * 14)
let at = 0
const turn = (role: SpeakerRole, name: string | null, seconds: number | null, text: string | null = words(seconds ?? 1), label = 's1:S1'): SpeakerTurn => {
  at += 1000
  return { turn_id: `T${at}`, start_seconds: at, end_seconds: seconds === null ? null : at + seconds, speaker_label: label, speaker_role: role, speaker_display: name, text }
}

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
    const s = speakerShares([turn('official', 'Sam Smith', 30), turn('public', 'Jane D.', 10), turn('official', 'Sam Smith', 30), turn('staff', null, 30)])
    expect(s?.rows.map((r) => [speakerName(r), r.role, Math.round(r.pct)])).toEqual([
      ['Sam Smith', 'official', 60],
      ['Staff not named', 'staff', 30],
      ['Jane D.', 'public', 10],
    ])
    expect(s && speakersTitle(s)).toBe('Officials spoke for 60% of the time, the public for 10%')
  })

  it('never shows a voice’s label: speakers with no name are one group for each role', () => {
    const s = speakerShares([turn('public', null, 20, undefined, 's1:S3'), turn('public', null, 20, undefined, 's2:S4'), turn('unknown', null, 5, undefined, 's1:S9')])
    expect(s?.rows.map(speakerName)).toEqual(['Public speakers not named', 'Unnamed speakers'])
    expect(JSON.stringify(s)).not.toMatch(/S\d/)
  })

  it('has nothing to show with no turns, or none with an end', () => {
    expect(speakerShares(null)).toBeNull()
    expect(speakerShares([])).toBeNull()
    expect(speakerShares([turn('official', 'Sam Smith', null)])).toBeNull()
  })

  it('leaves out a recess timed as the last words before it, and keeps a held-back turn', () => {
    const s = speakerShares([turn('official', null, 30), turn('official', null, 11000, 'We are in recess.'), turn('public', null, 90, null)])
    expect(s?.seconds).toBe(120)
    expect(s && speakersTitle(s)).toBe('The public spoke for 75% of the time, officials for 25%')
  })

  it('shows nothing when many turns are near silent: the times are wrong', () => {
    expect(speakerShares([turn('official', null, 30), turn('public', null, 700, 'Thank you.'), turn('public', null, 800, 'I object.')])).toBeNull()
  })

  it('does not say who spoke most when it can’t tell their role', () => {
    const s = speakerShares([turn('unknown', null, 30), turn('official', null, 10)])
    expect(s && speakersTitle(s)).toBe('Who spoke at this meeting')
  })

  it('writes small shares and times in plain words', () => {
    expect([pctText(0.2), pctText(0.6), pctText(27.4)]).toEqual(['<1%', '1%', '27%'])
    expect([speakingTime(20), speakingTime(3600), speakingTime(6120)]).toEqual(['1 minute', '1 hour', '1 hour 42 minutes'])
  })
})
