// #5632: how a town's officials voted. Every name, place and vote here is made up.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { actionWords, OfficialVotesView, resultWords } from './OfficialVotes'
import type { OfficialVoteItem, OfficialVotesResponse } from '../../api/officialVotes'
import { NEUTRAL_LINE } from '../../utils/neutralLine'

const vote = (over: Partial<OfficialVoteItem> = {}): OfficialVoteItem => ({
  id: 'a',
  title: 'Adopted a test rule on cameras',
  result: 'passed',
  action: null,
  meeting_date: '2026-09-01',
  body_name: 'City Council',
  yes: 2,
  no: 1,
  is_split: true,
  names_known: true,
  members: [
    { name: 'Alder', vote: 'yes' },
    { name: 'Birch', vote: 'no' },
    { name: 'Cedar', vote: 'yes' },
    { name: 'Elm', vote: 'absent' },
  ],
  topics: [{ query_id: 'license-plate-readers', title: 'License plate readers' }],
  meeting_href: '/meetings/video/abcdefghijk',
  source_label: 'The clerk’s meeting record',
  source_url: 'https://testville.example.gov/record.pdf',
  ...over,
})
const answer = (items: OfficialVoteItem[], over: Partial<OfficialVotesResponse> = {}): OfficialVotesResponse => ({
  jurisdiction_id: 'testville_0100001',
  topic: null,
  topics: [{ query_id: 'license-plate-readers', title: 'License plate readers', votes: 3, split: 1 }],
  items,
  total: items.length,
  split_total: items.filter((i) => i.is_split).length,
  ...over,
})
const draw = (data: OfficialVotesResponse, props: Partial<Parameters<typeof OfficialVotesView>[0]> = {}) =>
  renderToStaticMarkup(
    <MemoryRouter>
      <OfficialVotesView placeName="Testville" data={data} topic={null} allTopics={false} onTopic={() => {}} onAllTopics={() => {}} onMore={() => {}} {...props} />
    </MemoryRouter>,
  )
const side = (html: string, v: string) => [...(html.split(`data-vote="${v}"`)[1]?.split('</ul>')[0] ?? '').matchAll(/<li[^>]*>([^<]+)/g)].map((m) => m[1])

describe('how your officials voted', () => {
  it('puts each member under the vote the record gives them, and says who was absent', () => {
    const html = draw(answer([vote()]))
    expect(side(html, 'yes')).toEqual(['Alder', 'Cedar'])
    expect(side(html, 'no')).toEqual(['Birch'])
    expect(html).toContain('Absent: Elm')
    expect(html).toContain('Passed 2–1')
  })
  it('names no one when the record gives only the result', () => {
    const html = draw(answer([vote({ names_known: false, yes: null, no: null, is_split: false, members: [] })]))
    expect(html).toContain('The record gives the result, not how each member voted.')
    expect(html).not.toContain('data-vote=')
    expect(html).toMatch(/>Passed</)
  })
  it('says how many votes were split, and that they come first', () => {
    expect(draw(answer([vote(), vote({ id: 'b', is_split: false, no: 0 })]))).toContain('2 recorded votes. Members split on 1, shown first.')
    expect(draw(answer([vote({ is_split: false })]))).toContain('1 recorded vote. Members didn’t split on any.')
  })
  it('opens our own meeting page from the headline, and the record from its own link', () => {
    const html = draw(answer([vote()]))
    expect(html).toMatch(/<h3[^>]*><a[^>]*href="\/meetings\/video\/abcdefghijk"/)
    expect(html).toMatch(/href="https:\/\/testville\.example\.gov\/record\.pdf"[^>]*>The clerk’s meeting record</)
    const bare = draw(answer([vote({ meeting_href: null })]))
    expect(bare).not.toMatch(/<h3[^>]*><a/)
    expect(bare).not.toContain('Open the meeting')
  })
  it('gives no official a total, score or rank, and carries the neutral line', () => {
    const html = draw(answer([vote()]))
    expect(html).toContain(NEUTRAL_LINE)
    expect(html).not.toMatch(/score|rank|grade|record of \d|%|most often/i)
  })
  it('says in one line when we hold no votes by name', () => {
    const html = draw(answer([], { topics: [] }))
    expect(html).toContain('We don’t have a record of how each official in Testville voted yet.')
    expect(html).not.toContain('<ul')
  })
  it('shows six topics, the picked one always, and the rest on request', () => {
    const topics = Array.from({ length: 9 }, (_, i) => ({ query_id: `t${i}`, title: `Topic ${i}`, votes: 9 - i, split: 0 }))
    const html = draw(answer([vote()], { topics }), { topic: 't8' })
    expect(html).toContain('Topic 5 (4)')
    expect(html).not.toContain('Topic 6 (')
    expect(html).toMatch(/aria-pressed="true"[^>]*>Topic 8/)
    expect(html).toContain('More topics')
    expect(draw(answer([vote()], { topics }), { allTopics: true })).toContain('Topic 6 (3)')
  })
  it('offers more only while there are more', () => {
    expect(draw(answer([vote()], { total: 9 }))).toContain('Show more votes')
    expect(draw(answer([vote()]))).not.toContain('Show more votes')
  })
})

describe('the words for a result', () => {
  it('says what the record says', () => {
    expect(resultWords({ result: 'failed', yes: 1, no: 6 })).toBe('Failed 1–6')
    expect(resultWords({ result: null, yes: 3, no: 2 })).toBe('Voted 3–2')
  })
  it('gives the action only when a Yes meant something else', () => {
    for (const same of ['approved', 'ADOPTED', 'Pass', null, '']) expect(actionWords(same)).toBeNull()
    expect(actionWords('Tabled')).toBe('Tabled')
    expect(actionWords('DEFERRED TO COMMITTEE')).toBe('Deferred to committee')
  })
})
