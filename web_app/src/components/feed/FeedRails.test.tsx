// @vitest-environment node
// The "Your place" card on home (#5474). Every place here is a test stand-in.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

vi.mock('../FollowTargetButton', () => ({
  default: (p: { targetType: string; targetId: string; name?: string | null; following?: boolean }) => (
    <button data-follow={`${p.targetType}:${p.targetId}`}>{p.following ? 'Following' : 'Follow'} {p.name}</button>
  ),
}))
vi.mock('../home/FindMyTown', () => ({ default: () => <form data-find-town="1">Enter your ZIP code</form> }))

import type { FollowItem } from '../../lib/follows'
import type { ReaderFollows } from './useReaderFollows'
import { FollowedTopics, YourPlace } from './FeedRails'

const nobody: ReaderFollows = { signedIn: false, follows: [], pending: false, failed: false }
const town = { stateCode: 'AL', name: 'Testville', id: 'testville_0100001' }
const follow = (target_type: 'place' | 'topic', target_id: string, label: string) => ({ target_type, target_id, label, url: null }) as unknown as FollowItem

function draw(node: React.ReactNode) {
  return renderToStaticMarkup(<MemoryRouter>{node}</MemoryRouter>)
}

describe('Your place on home', () => {
  it('asks for a town when none is chosen, with no Follow button', () => {
    const html = draw(<YourPlace town={null} reader={nobody} />)
    expect(html).toContain('data-testid="home-find-town"')
    expect(html).toContain('Enter your ZIP code')
    expect(html).not.toContain('data-follow=')
  })

  it('puts Follow first for a chosen town, before its links', () => {
    const html = draw(<YourPlace town={town} reader={nobody} />)
    const at = ['data-follow="place:testville_0100001"', 'Show its meetings here', 'Open Testville', 'Change town'].map((m) => html.indexOf(m))
    expect(at).not.toContain(-1)
    expect([...at].sort((a, b) => a - b)).toEqual(at)
    expect(html).toContain('Follow Testville')
    expect(html).not.toContain('data-find-town')
  })

  it('has no second Follow for a town the reader already follows: it is in the list of places', () => {
    const reader = { ...nobody, signedIn: true, follows: [follow('place', town.id, 'Testville, AL')] }
    const html = draw(<YourPlace town={town} reader={reader} />)
    expect(html).not.toContain('data-testid="home-follow-town"')
    expect(html).toContain('Following Testville, AL')
    expect(html.split('data-follow="place:testville_0100001"').length - 1).toBe(1)
  })

  it('has no Follow for a town we hold no record of', () => {
    const html = draw(<YourPlace town={{ stateCode: 'AL', name: 'Nowhere' }} reader={nobody} />)
    expect(html).not.toContain('data-follow=')
    expect(html).toContain('Change town')
  })

  it('keeps the #town anchor on the card', () => {
    expect(draw(<YourPlace town={null} reader={nobody} />)).toContain('id="town"')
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
