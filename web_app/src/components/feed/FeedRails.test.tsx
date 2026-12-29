// @vitest-environment node
// The "Your place" card on home (#5474, #5484). Every place here is a test stand-in.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

vi.mock('../FollowTargetButton', () => ({
  default: (p: { targetType: string; targetId: string; name?: string | null; following?: boolean }) => (
    <button data-follow={`${p.targetType}:${p.targetId}`}>{p.following ? 'Following' : 'Follow'} {p.name}</button>
  ),
}))

import type { FollowItem } from '../../lib/follows'
import type { ReaderFollows } from './useReaderFollows'
import { DATA_EXPLORER_ENTRY } from '../../utils/dataExplorerPaths'
import { FollowedTopics, MapsCard, YourPlace } from './FeedRails'

const nobody: ReaderFollows = { signedIn: false, follows: [], pending: false, failed: false }
const town = { stateCode: 'AL', name: 'Testville', id: 'testville_0100001' }
const follow = (target_type: 'place' | 'topic', target_id: string, label: string) => ({ target_type, target_id, label, url: null }) as unknown as FollowItem

function draw(node: React.ReactNode) {
  return renderToStaticMarkup(<MemoryRouter>{node}</MemoryRouter>)
}

describe('Your place on home', () => {
  it('draws nothing for a reader with no town who follows no place: the band at the top asks for the town (#5484)', () => {
    expect(draw(<YourPlace town={null} reader={nobody} />)).toBe('')
  })

  it('names a chosen town and gives its three links', () => {
    const html = draw(<YourPlace town={town} reader={nobody} />)
    const at = ['Your place', 'Testville, Alabama', 'Show its meetings here', 'Open Testville', 'Change town'].map((m) => html.indexOf(m))
    expect(at).not.toContain(-1)
    expect([...at].sort((a, b) => a - b)).toEqual(at)
    expect(html).toContain('href="/?state=AL&amp;city=Testville"')
    expect(html).toContain('href="/jurisdiction/testville_0100001"')
  })

  it('repeats neither the ZIP box nor the town’s Follow button: both are the band’s (#5484)', () => {
    const html = draw(<YourPlace town={town} reader={nobody} />)
    expect(html).not.toContain('data-follow=')
    expect(html).not.toContain('<input')
    expect(html).not.toContain('ZIP')
  })

  it('lists the places a reader follows, each with its switch', () => {
    const reader = { ...nobody, signedIn: true, follows: [follow('place', town.id, 'Testville, AL'), follow('place', 'otherton_0100002', 'Otherton, AL')] }
    const html = draw(<YourPlace town={town} reader={reader} />)
    expect(html).toContain('Following Testville, AL')
    expect(html).toContain('Following Otherton, AL')
    expect(html.split('data-follow="place:testville_0100001"').length - 1).toBe(1)
  })

  it('still lists followed places for a reader with no town chosen, under a heading that says what they are', () => {
    const reader = { ...nobody, signedIn: true, follows: [follow('place', 'otherton_0100002', 'Otherton, AL')] }
    const html = draw(<YourPlace town={null} reader={reader} />)
    expect(html).toContain('>Places you follow</h2>')
    expect(html).not.toContain('>Your place</h2>')
    expect(html).toContain('Following Otherton, AL')
    expect(html).not.toContain('Change town')
  })

  it('opens a town we hold no record of by its name', () => {
    const html = draw(<YourPlace town={{ stateCode: 'AL', name: 'Nowhere' }} reader={nobody} />)
    expect(html).toContain('href="/your-town?state=AL&amp;city=Nowhere"')
    expect(html).toContain('Change town')
  })

  it('leaves the #town anchor to the band: one element on the page has it', () => {
    expect(draw(<YourPlace town={town} reader={nobody} />)).not.toContain('id="town"')
  })
})

describe('Topics you follow on home', () => {
  it('says how to start when the reader follows none', () => {
    expect(draw(<FollowedTopics reader={nobody} titles={new Map()} />)).toContain('Follow a topic to build your feed')
  })

  it('lists a followed topic by its title', () => {
    const reader = { ...nobody, signedIn: true, follows: [follow('topic', 'data-centers', 'data-centers')] }
    const html = draw(<FollowedTopics reader={reader} titles={new Map([['data-centers', 'Data centers']])} />)
    expect(html).toContain('href="/stories/data-centers"')
    expect(html).toContain('Following Data centers')
  })
})

describe('the Maps card on home (#5505)', () => {
  it('opens the map itself, in the same tab, where the Maps tab opens', () => {
    const html = draw(<MapsCard />)
    const link = /<a [^>]*data-testid="feed-maps-link"[^>]*>/.exec(html)![0]
    expect(link).toContain(`href="${DATA_EXPLORER_ENTRY}"`)
    expect(link).not.toContain('target=')
    expect(DATA_EXPLORER_ENTRY).toBe('/data-explorer/map/us/2024/median_household_income')
  })
})
