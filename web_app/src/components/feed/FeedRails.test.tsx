// @vitest-environment node
// The cards beside the feed (#5474, #5532). Every place here is a test stand-in.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

vi.mock('../FollowTargetButton', () => ({
  default: (p: { targetType: string; targetId: string; name?: string | null; following?: boolean }) => (
    <button data-follow={`${p.targetType}:${p.targetId}`}>{p.following ? 'Following' : 'Follow'} {p.name}</button>
  ),
}))
vi.mock('../NewsletterSignup', () => ({
  default: (p: { jurisdictionId: string; buttonLabel?: string }) => <button data-signup={p.jurisdictionId}>{p.buttonLabel}</button>,
}))

import type { FollowItem } from '../../lib/follows'
import { SAVED_PATH } from '../../lib/savedDecisions'
import type { MyTown } from '../../utils/myTowns'
import type { LiveStory } from '../../utils/storyNav'
import type { ReaderFollows } from './useReaderFollows'
import { FollowedTopics, MyTownsCard, SuggestedTopics, WeeklyEmailCard } from './FeedRails'

const nobody: ReaderFollows = { signedIn: false, follows: [], pending: false, failed: false }
const testville: MyTown = { stateCode: 'AL', name: 'Testville', county: false, id: 'testville_0100001', label: 'Testville, AL', active: true }
const otherton: MyTown = { stateCode: 'AL', name: 'Otherton', county: false, id: 'otherton_0100002', label: 'Otherton, AL', active: false }
const follow = (target_type: 'place' | 'topic', target_id: string, label: string, url: string | null = null) => ({ target_type, target_id, label, url }) as unknown as FollowItem

function draw(node: React.ReactNode) {
  return renderToStaticMarkup(<MemoryRouter>{node}</MemoryRouter>)
}

describe('My towns on home (#5524, #5532)', () => {
  it('draws nothing for a reader with no town who follows no place: the picture card asks for the town (#5484)', () => {
    expect(draw(<MyTownsCard towns={[]} reader={nobody} />)).toBe('')
  })

  it('is called My Town with one town, opens its page, and lets the reader change it', () => {
    const html = draw(<MyTownsCard towns={[testville]} reader={nobody} />)
    expect(html).toContain('>My Town</h2>')
    expect(html).toMatch(/<a [^>]*href="\/jurisdiction\/testville_0100001"[^>]*>Testville, AL<\/a>/)
    // One town needs no word saying which is the active one.
    expect(html).not.toContain('(active)')
    expect(html).toContain('>Change town</button>')
    expect(html).toContain(`href="${SAVED_PATH}"`)
  })

  it('is called My Towns with two, and marks the active one', () => {
    const reader = { ...nobody, signedIn: true, follows: [follow('place', otherton.id!, 'Otherton, AL')] }
    const html = draw(<MyTownsCard towns={[testville, otherton]} reader={reader} />)
    expect(html).toContain('>My Towns</h2>')
    expect(html.split('(active)').length - 1).toBe(1)
    expect(html.indexOf('(active)')).toBeGreaterThan(html.indexOf('Testville, AL'))
    expect(html.indexOf('(active)')).toBeLessThan(html.indexOf('Otherton, AL'))
    // The followed one has its switch. The other isn't followed, so nothing here says it is.
    expect(html).toContain('data-follow="place:otherton_0100002"')
    expect(html).not.toContain('data-follow="place:testville_0100001"')
  })

  it('lists another followed place (a school district) once, under the towns', () => {
    const reader = { ...nobody, signedIn: true, follows: [follow('place', 'district_1', 'Testville City Schools', '/jurisdiction/district_1')] }
    const html = draw(<MyTownsCard towns={[testville]} reader={reader} />)
    expect(html.indexOf('Testville City Schools')).toBeGreaterThan(html.indexOf('Testville, AL'))
    expect(html).toContain('href="/jurisdiction/district_1"')
    expect(html).toContain('data-follow="place:district_1"')
  })

  it('says what they are when a reader follows places and has no town', () => {
    const reader = { ...nobody, signedIn: true, follows: [follow('place', 'district_1', 'Testville City Schools')] }
    expect(draw(<MyTownsCard towns={[]} reader={reader} />)).toContain('>Places you follow</h2>')
  })

  it('leaves the #town anchor to the weekly email: one element on the page has it', () => {
    expect(draw(<MyTownsCard towns={[testville]} reader={nobody} />)).not.toContain('id="town"')
  })
})

describe('the weekly email beside a feed that opens the page', () => {
  it('is the site’s own sign-up for the town, and says how often it comes', () => {
    const html = draw(<WeeklyEmailCard town={testville} placeId={testville.id} />)
    expect(html).toContain('id="town"')
    expect(html).toContain('data-signup="testville_0100001"')
    expect(html).toContain('Get Testville’s weekly email')
    expect(html).toContain('One email a week, on Mondays.')
  })

  it('is not drawn for a town we hold no record of', () => {
    expect(draw(<WeeklyEmailCard town={testville} placeId={undefined} />)).toBe('')
  })
})

describe('topics on home', () => {
  const live = [{ id: 'data-centers', title: 'Data centers' }, { id: 'housing', title: 'Housing' }] as unknown as LiveStory[]

  it('lists a followed topic by its title', () => {
    const reader = { ...nobody, signedIn: true, follows: [follow('topic', 'data-centers', 'data-centers')] }
    const html = draw(<FollowedTopics reader={reader} titles={new Map([['data-centers', 'Data centers']])} />)
    expect(html).toContain('href="/stories/data-centers"')
    expect(html).toContain('Following Data centers')
  })

  it('has no empty card for a reader who follows none: the topics to follow say how to start', () => {
    expect(draw(<FollowedTopics reader={nobody} titles={new Map()} />)).toBe('')
    expect(draw(<SuggestedTopics live={live} reader={nobody} />)).toContain('Following a topic also turns on its alerts')
  })

  it('says a failed load is a failed load, not that the reader follows nothing', () => {
    expect(draw(<FollowedTopics reader={{ ...nobody, signedIn: true, failed: true }} titles={new Map()} />)).toContain('role="alert"')
  })

  it('suggests only topics the reader doesn’t follow, and tells a signed-out reader about the sign-in before the click', () => {
    const reader = { ...nobody, signedIn: true, follows: [follow('topic', 'data-centers', 'data-centers')] }
    const html = draw(<SuggestedTopics live={live} reader={reader} />)
    expect(html).not.toContain('data-follow="topic:data-centers"')
    expect(html).toContain('data-follow="topic:housing"')
    expect(html).not.toContain('You’ll be asked to sign in.')
    expect(draw(<SuggestedTopics live={live} reader={nobody} />)).toContain('You’ll be asked to sign in.')
  })
})
