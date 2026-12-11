import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import SpeakerTurnTranscript, {
  HELD_BACK_TEXT,
  activeBlockIndex,
  blockSegments,
  groupTurns,
  speakerLabel,
  type SpeakerTurn,
} from './SpeakerTurnTranscript'

// Shaped like GET /api/meeting/{id}/turns (#3090 part 2): already privacy-filtered, text null where held back.
const TURNS: SpeakerTurn[] = [
  { turn_id: 'T1', start_seconds: 34, end_seconds: 36, speaker_label: 's1:S1', speaker_role: 'official', speaker_display: 'Sam Smith', text: 'Good morning.' },
  { turn_id: 'T2', start_seconds: 36, end_seconds: 39, speaker_label: 's1:S1', speaker_role: 'official', speaker_display: 'Sam Smith', text: 'I call the meeting to order.' },
  { turn_id: 'T3', start_seconds: 70, end_seconds: 80, speaker_label: 's1:S4', speaker_role: 'public', speaker_display: 'Jane D.', text: null },
  { turn_id: 'T4', start_seconds: 80, end_seconds: 85, speaker_label: 's1:S4', speaker_role: 'public', speaker_display: 'Jane D.', text: null },
  { turn_id: 'T5', start_seconds: 85, end_seconds: 90, speaker_label: 's1:S4', speaker_role: 'public', speaker_display: 'Jane D.', text: 'The water worries me.' },
  { turn_id: 'T6', start_seconds: 90, end_seconds: 95, speaker_label: 's1:S5', speaker_role: 'public', speaker_display: null, text: 'I agree with her.' },
  { turn_id: 'T7', start_seconds: 3725, end_seconds: null, speaker_label: 's2:S2', speaker_role: 'staff', speaker_display: null, text: 'Item four.' },
]

describe('SpeakerTurnTranscript (#3090 part 2)', () => {
  it('reads consecutive turns by one speaker as one block, and tells two unnamed speakers apart', () => {
    const blocks = groupTurns(TURNS)
    expect(blocks.map((b) => [b.key, b.start, b.role, b.display, b.parts.length])).toEqual([
      ['T1', 34, 'official', 'Sam Smith', 2],
      ['T3', 70, 'public', 'Jane D.', 3],
      ['T6', 90, 'public', null, 1],
      ['T7', 3725, 'staff', null, 1],
    ])
  })

  it('names a speaker only as the API gives it, and by role otherwise', () => {
    expect(speakerLabel('official', 'Sam Smith')).toBe('Official · Sam Smith')
    expect(speakerLabel('public', 'Jane D.')).toBe('Public speaker · Jane D.')
    expect(speakerLabel('public', null)).toBe('Public speaker')
    expect(speakerLabel('staff', '  ')).toBe('Staff')
    expect(speakerLabel('unknown', undefined)).toBe('Speaker')
  })

  it('joins served turns and folds a run of held-back turns into one marker', () => {
    expect(blockSegments([null, null, 'The water worries me.'])).toEqual([null, 'The water worries me.'])
    expect(blockSegments(['a', null, 'b', null, null])).toEqual(['a', null, 'b', null])
    expect(blockSegments(['a', 'b', null, 'c', 'd'])).toEqual(['a b', null, 'c d'])
  })

  it('finds the block under the playhead', () => {
    const blocks = groupTurns(TURNS)
    expect(activeBlockIndex(blocks, 0)).toBe(-1)
    expect(activeBlockIndex(blocks, 40)).toBe(0)
    expect(activeBlockIndex(blocks, 89)).toBe(1)
    expect(activeBlockIndex(blocks, 5000)).toBe(3)
  })

  it('draws who spoke, when, what they said, and a held-back marker, never invented text', () => {
    const html = renderToStaticMarkup(<SpeakerTurnTranscript turns={TURNS} onSeek={() => {}} />)
    expect(html).toContain('data-testid="speaker-turn-transcript"')
    expect(html).toContain('4 speaker turns · click to jump')
    expect(html).toContain('Official · Sam Smith')
    expect(html).toContain('Good morning. I call the meeting to order.')
    expect(html).toContain('Public speaker · Jane D.')
    expect(html.split('data-testid="turn-held-back"').length - 1).toBe(1)
    expect(html).toContain(HELD_BACK_TEXT)
    expect(html).toContain('The water worries me.')
    expect(html).toContain('0:34')
    expect(html).toContain('1:02:05')
    // The ⓘ says how the transcript is made and what privacy leaves out.
    expect(html).toContain('aria-label="How this was calculated"')
  })

  it('shows a redacted name word as plain "[name]" in the served text (#3191)', () => {
    const turns: SpeakerTurn[] = [
      { turn_id: 'T1', start_seconds: 10, speaker_label: 's1:S3', speaker_role: 'public', speaker_display: null, text: 'My name is [name] and I live near the site.' },
    ]
    const html = renderToStaticMarkup(<SpeakerTurnTranscript turns={turns} onSeek={() => {}} />)
    expect(html).toContain('My name is [name] and I live near the site.')
    expect(html).not.toContain('data-testid="turn-held-back"')
  })
})
