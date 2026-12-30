// @vitest-environment node
// Officials in the Topic map (#5623): the picture, the clips beside it, the short list and the dark scrollbars. Every record
// here is a test stand-in. Without a DOM, a press is the handler of the real button in the element tree.
import { readFileSync } from 'node:fs'
import { isValidElement, type ReactNode } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { MeetingMap, Moment } from '../../../api/reelMap'
import { officialWeb } from '../../../utils/officialWeb'
import { reelFromClip } from '../../../utils/reels'
import OfficialsTab, { Beside } from './OfficialsTab'
import OfficialWeb from './OfficialWeb'
import TopicMap from './TopicMap'

const screen = vi.hoisted(() => ({ wide: false }))
vi.mock('../../../hooks/useMediaQuery', () => ({ useMediaQuery: (q: string) => !q.includes('max-height') && screen.wide }))
vi.mock('../../../api/reels', () => ({ fetchReels: vi.fn() }))
vi.mock('../../../api/reelMap', () => ({ fetchMeetingMap: vi.fn(), fetchReelsOverview: vi.fn() }))

type Official = NonNullable<Moment['officials']>[number]
const mayor: Official = { name: 'Ann Test', role: 'Mayor', heard: false }
const bo: Official = { name: 'Bostwick', role: 'Council member', heard: true }
const cy: Official = { name: 'Cyrano', role: 'Council member', heard: true }
const office: Official = { name: null, role: 'Council member', heard: false }
const m = (id: string, start: number, ...officials: Official[]): Moment => ({
  reel_id: id, kind: 'decision', event_decision_id: id, event_meeting_id: 5, video_id: 'abcdefghijk', player: 'youtube', start_seconds: start, end_seconds: start + 40, headline: `Test item ${id}`,
  jurisdiction_name: 'Testville city', state_code: 'AL', meeting_date: '2026-01-02', theme: 'Parks', officials,
})
const three = [m('a', 10, mayor, bo), m('b', 75, mayor, bo, cy), m('c', 140, office)]
const answer = (moments: Moment[], roster: MeetingMap['roster'] = []): MeetingMap => ({
  meeting: { event_meeting_id: 5, video_id: 'abcdefghijk', jurisdiction_name: 'Testville city', state_code: 'AL', meeting_date: '2026-01-02' },
  moments, roster, town_meetings: [{ event_meeting_id: 5, meeting_date: '2026-01-02', body_name: 'City Council', moments: moments.length }],
})
const row = { currentId: 'a', onPlay: () => {} }
const words = (html: string) => html.split(/<[^>]*>/).join('')
const tags = (html: string, id: string) => html.match(new RegExp(`<[^>]*data-testid="${id}"[^>]*>`, 'g')) ?? []
const tab = (moments: Moment[], roster?: MeetingMap['roster']) => renderToStaticMarkup(<OfficialsTab data={answer(moments, roster)} town="Testville" {...row} />)

/** Every element of a drawn tree that can be pressed. */
type Pressable = { 'data-testid'?: string; 'aria-label'?: string; onClick: () => void }
function pressable(node: ReactNode, found: Pressable[] = []): Pressable[] {
  if (Array.isArray(node)) node.forEach((n) => pressable(n, found))
  else if (isValidElement<{ children?: ReactNode; onClick?: () => void }>(node)) {
    if (node.props.onClick) found.push(node.props as Pressable)
    pressable(node.props.children, found)
  }
  return found
}

beforeEach(() => {
  screen.wide = false
})

describe('the picture', () => {
  const web = officialWeb(three)
  const draw = (picked: string | null, onPick: (key: string | null) => void = () => {}) => OfficialWeb({ web, total: 3, picked, onPick })
  it('has a circle for each person, a line for each pair, and a title and a key made from them', () => {
    const html = tab(three)
    expect([tags(html, 'official-circle').length, tags(html, 'official-line').length]).toEqual([3, 3])
    expect(html).toContain('Test and Bostwick spoke on the most decisions together: 2 of 3')
    for (const label of ['Number: decisions they spoke on; bigger circle for more', 'Line: spoke on the same decision; thicker for more']) expect(html).toContain(label)
    expect(html).toContain('data-chart-frame')
  })
  it('says a line isn’t a vote or an agreement', () => {
    expect(words(tab(three))).toContain('A line isn’t a vote, and it doesn’t mean two people agreed.')
  })
  it('says which names are only as heard, on the circle, in the key and beside it', () => {
    const html = tab(three)
    expect(html).toContain('aria-label="Council member Bostwick, 2 decisions, name as heard in the meeting"')
    expect(html).toContain('aria-label="Ann Test, Mayor, 2 decisions"')
    expect(html).toContain('Name as heard in the meeting; spelling may be wrong')
    const listed = [m('a', 10, mayor, { name: 'Dee Test', role: 'City manager', heard: false })]
    expect(tab(listed)).not.toContain('spelling may be wrong')
  })
  it('presses a person or a line, and pressing it again lets go', () => {
    const picks: (string | null)[] = []
    const [line, circle] = ['official-line', 'official-circle'].map((id) => pressable(draw(null, (k) => picks.push(k))).find((p) => p['data-testid'] === id)!)
    line!.onClick()
    circle!.onClick()
    pressable(draw(web.ring[0]!.key, (k) => picks.push(k))).find((p) => p['data-testid'] === 'official-circle')!.onClick()
    expect(picks).toEqual([web.ties.find((t) => t.key === picks[0])!.key, web.ring[0]!.key, null])
  })
  it('marks the one chosen, dims whoever shares no decision with them, and adds the colour to the key', () => {
    const apart = officialWeb([m('a', 10, mayor, bo), m('b', 75, cy)])
    const html = renderToStaticMarkup(OfficialWeb({ web: apart, total: 2, picked: 'Ann Test|Mayor', onPick: () => {} }))
    const circle = (name: string) => tags(html, 'official-circle').find((t) => t.includes(name))!
    expect(circle('Ann Test')).toContain('aria-pressed="true"')
    expect([circle('Bostwick').includes('opacity-35'), circle('Cyrano').includes('opacity-35')]).toEqual([false, true])
    expect(html).toContain('The one you chose')
    expect(renderToStaticMarkup(draw(null))).not.toContain('The one you chose')
  })
})

describe('beside the picture', () => {
  const web = officialWeb(three)
  const beside = (key: string | null) => <Beside web={web} total={3} picked={{ key, from: 'picture' }} onPick={() => {}} {...row} />
  it('lists everyone until one is chosen, and an office with no name apart', () => {
    const text = words(renderToStaticMarkup(beside(null)))
    expect(text).toContain('Press a person to see their clips')
    expect(text.slice(text.indexOf('Also on record, with no name'))).toContain('One line can be more than one person.')
    expect(text.slice(text.indexOf('Also on record, with no name'))).not.toContain('Bostwick')
  })
  it('has the clips of the person chosen, and a button for each person they share a decision with', () => {
    const html = renderToStaticMarkup(beside('Bostwick|Council member'))
    expect(words(html)).toContain('Spoke on 2 of 3 decisions. Name as heard in the meeting; spelling may be wrong.')
    expect(tags(html, 'map-moment')).toHaveLength(2)
    expect(tags(html, 'official-pair').map((t) => t.match(/aria-label="([^"]*)"/)![1])).toEqual(['Ann Test: 2 decisions with Bostwick', 'Council member Cyrano: 1 decision with Bostwick'])
  })
  it('has the clips both spoke on for a line, and says that isn’t an agreement', () => {
    const tie = web.ties.find((t) => t.moments.length === 2)!
    const html = renderToStaticMarkup(beside(tie.key))
    expect(words(html)).toContain('Both spoke on these 2 decisions. That doesn’t mean they agreed.')
    expect(tags(html, 'map-moment')).toHaveLength(2)
    expect(html).not.toContain('Test item c')
  })
})

describe('with fewer than two people named', () => {
  it('is a short list with the clips, no picture, and still says it isn’t how anyone voted', () => {
    const html = tab([m('a', 10, bo, office)])
    expect(html).not.toContain('official-web')
    expect(words(html)).toContain('BostwickCouncil member. Name as heard in the meeting; spelling may be wrong.')
    expect(words(html)).toContain('Council memberNo name we can rely on')
    expect(words(html)).toContain('not how anyone voted')
  })
  it('labels the town’s list as today’s, and says so when the record names no one', () => {
    const roster = [{ name: 'Dee Test', role: 'Council member', heard: false }]
    const alone = words(tab([m('a', 10)], roster))
    expect(alone).toContain('Testville’s officials today')
    expect(alone).toContain('They may not have been at this meeting.')
    expect(alone).toContain('The record of these clips doesn’t say which officials spoke.')
    // Offices on the record come first, then the town's list.
    const both = words(tab([m('a', 10, office)], roster))
    expect(both.indexOf('On record for these decisions')).toBeLessThan(both.indexOf('officials today'))
    expect(both).not.toContain('doesn’t say which officials spoke')
    expect(words(tab([m('a', 10)]))).toContain('we have no list of Testville’s officials yet')
  })
})

describe('in the Topic map', () => {
  const open = (which: 'officials' | 'topics') => {
    const qc = new QueryClient()
    qc.setQueryData(['reels', 'meeting-map', 5], answer(three))
    return renderToStaticMarkup(
      <QueryClientProvider client={qc}><MemoryRouter><TopicMap reel={reelFromClip(three[0]!)!} tab={which} onTab={() => {}} onClose={() => {}} onPlay={() => {}} onChoose={() => {}} /></MemoryRouter></QueryClientProvider>,
    )
  }
  it('has dark scrollbars in every part that scrolls: the sheet sets them and nothing inside sets them back', () => {
    for (const wide of [false, true]) {
      screen.wide = wide
      const html = open('officials')
      expect(tags(html, 'topic-map')[0]).toContain('[color-scheme:dark]')
      expect(tags(html, 'topic-map')[0]).toContain('[scrollbar-color:#4b5f5b_transparent]')
      expect(html.match(/\[color-scheme:|\[scrollbar-color:/g)).toHaveLength(2)
    }
  })
  it('keeps the page under it still, so the page’s light scrollbar isn’t beside it, and gives it back after', () => {
    const code = readFileSync(new URL('./TopicMap.tsx', import.meta.url), 'utf8')
    expect(code).toMatch(/page\.overflow = 'hidden'\s+return \(\) => {\s+page\.overflow = before/)
  })
  it('on a phone gives the picture the room: the line of moments is once, at the end, with no bar under it', () => {
    const html = open('officials')
    expect(tags(html, 'meeting-track')).toHaveLength(1)
    expect(html.indexOf('official-web')).toBeLessThan(html.indexOf('meeting-track'))
    expect(html).not.toContain('aria-label="Jump to a moment"')
    expect(open('topics')).toContain('aria-label="Jump to a moment"')
  })
})
