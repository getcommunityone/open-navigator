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
    expect(h.replace(/<[^>]+>/g, '')).toBe('152 meetings where data centers came up · Texas')
    expect(renderToStaticMarkup(<MeetingCountTitle count={null} subject="data centers" place={null} />)).not.toContain('data-title-count')
  })
})
