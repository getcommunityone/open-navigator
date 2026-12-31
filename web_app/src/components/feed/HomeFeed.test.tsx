// @vitest-environment node
// Whose speakers Home hands the feed's "What people are talking about" card (#5831). Every name here is a test stand-in.
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it, vi } from 'vitest'

vi.mock('../../hooks/useMediaQuery', () => ({ useMediaQuery: () => false }))
vi.mock('./Feed', () => ({ default: ({ between }: { between: { talking: unknown } }) => <p>{`TALKING ${JSON.stringify(between.talking)}`}</p> }))
vi.mock('./NextMeetings', () => ({ default: () => null, useNextMeetings: () => ({ none: false }) }))
vi.mock('./WeeklyBox', () => ({ default: () => null }))
vi.mock('./FeedRails', () => ({ FollowCard: () => null, FollowedTopics: () => null, MyTownsCard: () => null, Shortcuts: () => null, SuggestedTopics: () => null }))
vi.mock('../place/VotesCard', () => ({ default: () => null }))
vi.mock('../MoneyMovesTeaser', () => ({ default: () => null }))

import type { FeedSource } from '../../utils/feed'
import HomeFeed from './HomeFeed'

const ID = 'testville_0100001'
const place = (id: string, name: string): FeedSource => ({ kind: 'place', jurisdictionId: id, name, followed: false })
const mine = place(ID, 'Testville, AL')
const other = place('otherton_0100002', 'Otherton, AL')

function talking(q: string, o: { sources?: FeedSource[]; town?: { stateCode: string; name: string } | null; townId?: string; townPending?: boolean } = {}) {
  const { sources = [mine], town = { stateCode: 'AL', name: 'Testville' }, townId, townPending = false } = o
  const html = renderToStaticMarkup(
    <HomeFeed
      params={new URLSearchParams(q)} sources={sources} own={{ label: 'My town', list: true }} ownFailed={false} saved={null} town={town} townId={townId} townPending={townPending}
      towns={[]} reader={{ signedIn: false, follows: [], pending: false, failed: false } as never} live={[]} titles={new Map()} weeklyAsked={false} onWeekly={() => {}}
    />,
  )
  return JSON.parse(/TALKING ([^<]*)</.exec(html)![1]!.replace(/&quot;/g, '"'))
}

describe('the feed’s count of speakers (#5831)', () => {
  it('is of the reader’s town, or the one of their towns the list is held to', () => {
    expect(talking('', { townId: ID })).toEqual({ state: null, townId: ID })
    expect(talking('town=otherton_0100002', { sources: [mine, other], townId: ID })).toEqual({ state: null, townId: 'otherton_0100002' })
  })
  it('is of the town in the address, and nobody’s while it is looked up or when we have no record of it', () => {
    const asked = { town: { stateCode: 'GA', name: 'Elsewhere' } }
    expect(talking('state=GA&city=Elsewhere', { ...asked, townId: 'elsewhere_1300001' })).toEqual({ state: null, townId: 'elsewhere_1300001' })
    expect(talking('state=GA&city=Elsewhere', { ...asked, townPending: true })).toBeNull()
    expect(talking('state=GA&city=Elsewhere', asked)).toBeNull()
  })
  it('is nobody’s for a reader whose town we have no record of, though the list is then the country’s', () => {
    expect(talking('', { sources: [] })).toBeNull()
  })
  it('is the state’s on a state’s address, and the country’s on National and for a reader with no town', () => {
    expect(talking('state=GA', { townId: ID })).toEqual({ state: 'GA', townId: null })
    expect(talking('scope=national', { townId: ID })).toEqual({ state: null, townId: null })
    expect(talking('', { sources: [], town: null })).toEqual({ state: null, townId: null })
  })
})
