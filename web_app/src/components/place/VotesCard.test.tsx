// #5633: the short "How your officials voted" card. Every name, place and vote here is made up.
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import type { OfficialVoteItem, OfficialVotesResponse } from '../../api/officialVotes'
import OfficialVotes, { officialVotesQuery } from './OfficialVotes'
import VotesCard, { VotesCardView } from './VotesCard'

const vote = (n: number, over: Partial<OfficialVoteItem> = {}): OfficialVoteItem => ({
  id: `v${n}`,
  title: `Test rule number ${n} on cameras`,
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
  topics: items.length ? [{ query_id: 'license-plate-readers', title: 'License plate readers', votes: 1234, split: 1 }] : [],
  items,
  total: 1234,
  split_total: items.filter((i) => i.is_split).length,
  ...over,
})
const draw = (data: OfficialVotesResponse | undefined) =>
  renderToStaticMarkup(<MemoryRouter><VotesCardView placeId="testville_0100001" placeName="Testville, AL" data={data} /></MemoryRouter>)

describe('the short card of how officials voted', () => {
  it('names the place and the topic, and puts every member under the vote the record gives them', () => {
    const html = draw(answer([vote(1)]))
    expect(html).toContain('Testville, AL · split votes first')
    expect(html).toContain('License plate readers')
    expect(html).toContain('Passed 2–1')
    expect(/data-vote="yes".*?<\/p>/.exec(html)![0]).toContain('Alder, Cedar')
    expect(/data-vote="no".*?<\/p>/.exec(html)![0]).toContain('Birch')
    expect(html).toContain('Absent: Elm')
  })

  it('shows the first two in the record’s order and opens the whole list', () => {
    const html = draw(answer([vote(1), vote(2), vote(3), vote(4)]))
    expect([...html.matchAll(/Test rule number (\d)/g)].map((m) => m[1])).toEqual(['1', '2'])
    expect(html).toContain('href="/jurisdiction/testville_0100001/government#official-votes"')
    expect(html).toContain('All 1,234 recorded votes')
  })

  it('names no one when the record gives only the result', () => {
    const html = draw(answer([vote(1, { names_known: false, yes: null, no: null, is_split: false, members: [] })]))
    expect(html).toContain('The record gives the result, not how each member voted.')
    expect(html).not.toContain('data-vote=')
    expect(html).not.toContain('split votes first')
  })

  it('says when a vote was on something other than the item itself', () => {
    expect(draw(answer([vote(1, { action: 'TABLED' })]))).toContain('Action recorded: Tabled')
  })

  it('is not drawn for a place whose votes we don’t hold, nor while they load', () => {
    expect(draw(answer([], { total: 0 }))).toBe('')
    expect(draw(undefined)).toBe('')
  })

  it('says the number the Government tab says: one request, under one key', () => {
    const client = new QueryClient()
    client.setQueryData(officialVotesQuery('testville_0100001').queryKey, answer([vote(1), vote(2), vote(3), vote(4)]))
    const both = (node: React.ReactNode) => renderToStaticMarkup(<QueryClientProvider client={client}><MemoryRouter>{node}</MemoryRouter></QueryClientProvider>)
    expect(both(<VotesCard placeId="testville_0100001" placeName="Testville, AL" />)).toContain('All 1,234 recorded votes')
    expect(both(<OfficialVotes jurisdictionId="testville_0100001" placeName="Testville" />)).toContain('1,234 recorded votes')
  })
})
