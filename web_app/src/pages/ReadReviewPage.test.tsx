// #3106: the read-review page builds the right PUT body from Y/N/U keys and hides the AI value on blind items.
import { describe, expect, it } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import {
  allAnswered,
  applyKey,
  buildPutBody,
  initialState,
  ItemView,
  submitText,
} from './ReadReviewPage'
import type { ReadReviewItem } from '../api/readReview'

const item = (blind: boolean): ReadReviewItem => ({
  item_kind: 'side',
  item_id: 'abc:1',
  is_blind: blind,
  video_url: 'https://youtu.be/x?t=5s',
  start_seconds: 5,
  jurisdiction_name: null,
  state_code: null,
  meeting_date: null,
  text: 'I oppose the data center.',
  context_before: ['earlier one', 'earlier two'],
  fields: [
    { field: 'side', ai_value: blind ? null : 'against', choices: ['for', 'against', 'unclear'] },
    { field: 'speaker_group', ai_value: blind ? null : 'public', choices: ['public', 'official'] },
    { field: 'quote_supports_side', ai_value: blind ? null : 'yes', choices: ['yes', 'no'] },
  ],
})

describe('keyboard flow', () => {
  it('Y, N then a number, and U build the PUT body', () => {
    const it0 = item(false)
    let s = initialState()
    s = applyKey(it0.fields, false, s, 'y')
    s = applyKey(it0.fields, false, s, 'n')
    expect(s.picking).toBe(true)
    s = applyKey(it0.fields, false, s, '2')
    expect(allAnswered(it0.fields, s)).toBe(false)
    s = applyKey(it0.fields, false, s, 'u')
    expect(allAnswered(it0.fields, s)).toBe(true)
    expect(buildPutBody(it0.fields, s, 12.34)).toEqual({
      fields: [
        { field: 'side', verdict: 'right' },
        { field: 'speaker_group', verdict: 'wrong', owner_value: 'official' },
        { field: 'quote_supports_side', verdict: 'unsure' },
      ],
      seconds_on_item: 12.3,
    })
  })

  it('N on a yes/no field answers the other value without a pick step', () => {
    const f = item(false).fields
    let s = { ...initialState(), focus: 2 }
    s = applyKey(f, false, s, 'n')
    expect(s.answers.quote_supports_side).toEqual({ verdict: 'wrong', owner_value: 'no' })
  })

  it('blind items take the number keys directly and send right with the owner value', () => {
    const f = item(true).fields
    let s = initialState()
    s = applyKey(f, true, s, 'y')
    expect(s.answers).toEqual({})
    s = applyKey(f, true, s, '1')
    expect(s.answers.side).toEqual({ verdict: 'right', owner_value: 'for' })
  })

  it('free text answers go in as the owner value', () => {
    const f = [{ field: 'motion_by', ai_value: 'Smith', choices: [] }]
    const s = submitText(f, initialState(), ' Jones ', false)
    expect(buildPutBody(f, s, 3).fields).toEqual([{ field: 'motion_by', verdict: 'wrong', owner_value: 'Jones' }])
  })
})

describe('ItemView', () => {
  it('shows the AI value and dashes for a missing place and date', () => {
    const html = renderToStaticMarkup(<ItemView item={item(false)} state={initialState()} />)
    expect(html).toContain('against')
    expect(html).toContain('—')
    expect(html).toContain('Open video at this moment')
  })
  it('hides the AI value on a blind item', () => {
    const html = renderToStaticMarkup(<ItemView item={item(true)} state={initialState()} />)
    expect(html).toContain('Hidden — your answer')
    expect(html).not.toContain('>against<')
    expect(html).toContain('1 for')
  })
})
