import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import MeetingCountTitle, { meetingCountTitleText } from './MeetingCountTitle'

// #2592: the map title leads with the scope's meeting count, large, the same number as the panel's Meetings row.
describe('MeetingCountTitle', () => {
  it('names the state with its count', () => {
    expect(meetingCountTitleText(89, 'data centers', 'Alabama')).toBe('89 meetings where data centers came up · Alabama')
    expect(meetingCountTitleText(1, 'data centers', 'Alabama')).toBe('1 meeting where data centers came up · Alabama')
  })
  it('says nationwide for the country, with a thousands separator', () => {
    expect(meetingCountTitleText(2493, 'data centers', null)).toBe('2,493 meetings where data centers came up nationwide')
  })
  it('keeps the old words with no count (never an invented number)', () => {
    expect(meetingCountTitleText(null, 'data centers', 'Alabama')).toBe('Meetings where data centers came up · Alabama')
    expect(meetingCountTitleText(0, 'data centers', null)).toBe('Meetings where data centers came up, by state')
  })
  it('draws the number in large type', () => {
    const h = renderToStaticMarkup(<MeetingCountTitle count={152} subject="data centers" place="Texas" />)
    expect(h).toMatch(/<span class="text-3xl font-bold[^"]*" data-title-count="">152<\/span>/)
    expect(h).toContain('meetings where data centers came up</span>')
    expect(h).toContain('· Texas</span>')
    expect(renderToStaticMarkup(<MeetingCountTitle count={null} subject="data centers" place={null} />)).not.toContain('data-title-count')
  })
  it('stays on one line: only the middle phrase shortens, the count and place stay whole (#2706)', () => {
    const h = renderToStaticMarkup(<MeetingCountTitle count={128} subject="data centers" place="North Carolina" />)
    expect(h).toMatch(/class="[^"]*whitespace-nowrap[^"]*" data-title-count-line=""/)
    expect(h).toMatch(/class="[^"]*min-w-0 truncate[^"]*" data-title-middle="">meetings where data centers came up<\/span>/)
    expect(h).toMatch(/class="[^"]*shrink-0[^"]*" data-title-place="">· North Carolina<\/span>/)
    expect(h).toContain('title="128 meetings where data centers came up · North Carolina"')
    expect(renderToStaticMarkup(<MeetingCountTitle count={null} subject="data centers" place="Alabama" />)).toMatch(/class="[^"]*truncate/)
  })
})
