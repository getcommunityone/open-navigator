// @vitest-environment node
// Save on a Reels clip, on a Home card and in the saved list (#5475). Every record here is a test stand-in.
import { readFileSync } from 'node:fs'
import { isValidElement, type ReactNode } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { currentNotice, undoNotice } from '../lib/notice'
import { MAX_SAVED, SAVED_NOTE, listSaved, toggleSaved } from '../lib/savedDecisions'
import type { Reel } from '../utils/reels'
import type { FeedPost } from './feed/posts'
import FeedPostCard from './feed/FeedPostCard'
import ReelDetails from './reels/ReelDetails'
import ReelStage from './reels/ReelStage'
import SaveDecisionButton, { pressSave } from './SaveDecisionButton'
import SavedDecisions, { NO_SAVED } from './settings/SavedDecisions'
import { LensCarousel, type ApiCard } from './StoryLenses'

vi.mock('./MeetingThumbnail', () => ({ default: () => <img data-testid="picture" alt="" /> }))

const kept = new Map<string, string>()
beforeEach(() => {
  kept.clear()
  vi.stubGlobal('window', {
    localStorage: { getItem: (k: string) => kept.get(k) ?? null, setItem: (k: string, v: string) => void kept.set(k, v) },
    addEventListener: () => {},
    removeEventListener: () => {},
  })
})
afterEach(() => vi.unstubAllGlobals())

const draw = (node: ReactNode) => renderToStaticMarkup(<QueryClientProvider client={new QueryClient()}><MemoryRouter>{node}</MemoryRouter></QueryClientProvider>)

/** The element tree a component draws, kept so a test can press a real button's handler (there is no DOM here). */
function treeOf(component: () => ReactNode): ReactNode {
  let tree: ReactNode = null
  const Capture = () => <>{(tree = component())}</>
  draw(<Capture />)
  return tree
}

type Press = (e: { stopPropagation: () => void }) => void
/** The handler of the button with this accessible name. */
function handler(node: ReactNode, label: string): Press | undefined {
  if (Array.isArray(node)) return node.map((n) => handler(n, label)).find(Boolean)
  if (!isValidElement<{ 'aria-label'?: string; onClick?: Press; children?: ReactNode }>(node)) return undefined
  return node.props['aria-label'] === label ? node.props.onClick : handler(node.props.children, label)
}
/** The props an element of this component is given, wherever it sits in the tree. */
function find<P>(node: ReactNode, component: (props: P) => ReactNode): P | undefined {
  if (Array.isArray(node)) return node.map((n) => find(n, component)).find(Boolean)
  if (!isValidElement<{ children?: ReactNode }>(node)) return undefined
  return node.type === component ? (node.props as P) : find(node.props.children, component)
}
const click = { stopPropagation: () => {} }
const entry = { id: 'd1', headline: 'Test decision', place: 'Testville, AL', date: '2026-01-02' }

const reel: Reel = {
  id: 'd1', kind: 'decision', topics: [], topicMentions: null, matchedPhrases: [], meetingId: 5, videoId: 'abcdefghijk', player: 'youtube', mediaUrl: null, start: 10, end: 50, headline: 'Test decision', outcome: 'Approved', voteYes: 4, voteNo: 1, theme: null, summary: null,
  jurisdictionId: 'testville_1', stateCode: 'AL', townName: 'Testville', place: 'Testville, AL', bodyName: null, date: '2026-01-02',
  meetingUrl: '/meetings/5?t=10', decisionUrl: '/decisions/d1',
}
const stage = (r: Reel, following = false) => <ReelStage reel={r} playing={false} following={following} onPlay={() => {}} onAction={() => {}} onMap={() => {}} />

const post: FeedPost = {
  key: 'm5', date: '2026-01-02', place: 'Testville, AL', placeUrl: null, body: 'City Council', topic: null, headline: 'Test decision', sentence: null, excerpt: null,
  excerptLabel: null, outcome: 'Approved', vote: '4–1 vote', note: null, subject: null, videoId: 'abcdefghijk', startSeconds: null, meetingUrl: '/meetings/5',
  decisionUrl: '/decisions/d1', decisionId: 'd1', placeId: null, townName: null, stateCode: null,
}

describe('the Save button', () => {
  it('says Save, and names the decision', () => {
    const html = draw(<SaveDecisionButton entry={entry} />)
    expect(html).toContain('aria-label="Save: Test decision"')
    expect(html).toMatch(/>Save<\/button>/)
    expect(html).toContain('min-h-[44px]')
  })

  it('says Saved once the decision is on the list', () => {
    toggleSaved(entry)
    const html = draw(<SaveDecisionButton entry={entry} />)
    expect(html).toContain('aria-label="Saved: Test decision. Press to take it off your list."')
    expect(html).toMatch(/>Saved<\/button>/)
  })

  it('saves on a press, and takes it off on the next', () => {
    const said: boolean[] = []
    const press = () => handler(treeOf(() => SaveDecisionButton({ entry, onChange: (on) => said.push(on) })), 'Save: Test decision')
    press()!(click)
    expect(listSaved().map((d) => d.id)).toEqual(['d1'])
    // Drawn again, the same button is now "Saved", and a press takes the decision off.
    expect(press()).toBeUndefined()
    handler(treeOf(() => SaveDecisionButton({ entry, onChange: (on) => said.push(on) })), 'Saved: Test decision. Press to take it off your list.')!(click)
    expect(listSaved()).toEqual([])
    expect(said).toEqual([true, false])
  })

  // #5502: a Home card passes no `onChange`, and the press saved nothing there.
  it('saves on a press when nobody is listening', () => {
    handler(treeOf(() => SaveDecisionButton({ entry })), 'Save: Test decision')!(click)
    expect(listSaved().map((d) => d.id)).toEqual(['d1'])
    expect(draw(<SaveDecisionButton entry={entry} />)).toMatch(/>Saved<\/button>/)
    handler(treeOf(() => SaveDecisionButton({ entry })), 'Saved: Test decision. Press to take it off your list.')!(click)
    expect(listSaved()).toEqual([])
  })

  it('pressSave saves first, then tells the caller which way it went', () => {
    expect(pressSave(entry)).toBe(true)
    expect(listSaved().map((d) => d.id)).toEqual(['d1'])
    const said: boolean[] = []
    expect(pressSave(entry, (on) => said.push(on))).toBe(false)
    expect(said).toEqual([false])
    expect(listSaved()).toEqual([])
  })

  it('says it is saved on this device, with the way to the list and Undo (#5593)', async () => {
    pressSave(entry)
    expect(currentNotice()).toMatchObject({ text: 'Saved on this device', link: { to: '/settings?section=saved', label: 'View' } })
    await undoNotice(currentNotice()!)
    expect(listSaved()).toEqual([])
  })

  it('says Removed, and Undo puts the row back where it was with its old date (#5593)', async () => {
    for (const id of ['d1', 'd2', 'd3']) toggleSaved({ ...entry, id }, new Date('2026-01-03T10:00:00Z'))
    const before = kept.get('saved-decisions')
    pressSave({ ...entry, id: 'd2' })
    expect(currentNotice()!.text).toBe('Removed from your saved list')
    expect(listSaved().map((d) => d.id)).toEqual(['d3', 'd1'])
    await undoNotice(currentNotice()!)
    expect(kept.get('saved-decisions')).toBe(before)
  })

  it('Undo of a save on a full list brings back the one it pushed out (#5593)', async () => {
    for (let i = 0; i < MAX_SAVED; i++) toggleSaved({ ...entry, id: `old${i}` })
    const before = kept.get('saved-decisions')
    pressSave(entry)
    expect(listSaved().some((d) => d.id === 'old0')).toBe(false)
    await undoNotice(currentNotice()!)
    expect(kept.get('saved-decisions')).toBe(before)
  })

  it('doesn’t say “on this device” when the browser refuses to keep it (#5593)', () => {
    window.localStorage.setItem = () => {
      throw new Error('refused')
    }
    pressSave(entry)
    expect(currentNotice()!.text).toBe('Saved until you close this page')
    window.localStorage.setItem = (k, v) => void kept.set(k, v)
    pressSave(entry)
  })

  it('never puts the save inside an optional call, where it is skipped when no one listens', () => {
    const source = readFileSync(new URL('./SaveDecisionButton.tsx', import.meta.url), 'utf8')
    expect(source).not.toMatch(/\?\.\(\s*toggleSaved/)
  })
})

describe('a Reels clip', () => {
  const sheet = (r: Reel, over: { following?: boolean; onFollow?: () => void } = { onFollow: () => {} }) => <ReelDetails reel={r} onClose={() => {}} onSkip={() => {}} {...over} />

  it('shows the outcome with its vote on the card, under the headline', () => {
    const html = draw(stage(reel))
    expect(html).toContain('aria-label="Outcome: Approved, 4 to 1"')
    expect(html.indexOf('</h2>')).toBeLessThan(html.indexOf('data-testid="reel-outcome"'))
    expect(html).toContain('aria-label="Next clip"')
    // Save and Follow are in Details (#5787).
    expect(html).not.toContain('aria-label="Save:')
    expect(html).not.toContain('aria-label="Follow Testville"')
  })

  it('has Save, then Follow, first in Details, and says what Follow turns on before the press', () => {
    const html = draw(sheet(reel))
    expect(html.indexOf('aria-label="Save: Test decision"')).toBeGreaterThan(-1)
    expect(html.indexOf('aria-label="Save: Test decision"')).toBeLessThan(html.indexOf('aria-label="Follow Testville"'))
    expect(html).toContain('Following Testville turns on its weekly email')
  })

  it('follows from the button', () => {
    const follow = vi.fn()
    handler(treeOf(() => ReelDetails({ reel, onFollow: follow, onClose: () => {}, onSkip: () => {} })), 'Follow Testville')!(click)
    expect(follow).toHaveBeenCalledOnce()
  })

  it('has no Follow button when the record names no town, and still has Save', () => {
    const html = draw(sheet({ ...reel, jurisdictionId: null }, {}))
    expect(html).not.toContain('Follow Testville')
    expect(html).toContain('aria-label="Save: Test decision"')
  })

  it('says Following, with no second button, for a town the reader follows', () => {
    const html = draw(sheet(reel, { following: true, onFollow: () => {} }))
    expect(html).toContain('Following Testville')
    expect(html).not.toContain('aria-label="Follow Testville"')
    expect(html).not.toContain('turns on its weekly email')
  })
})

describe('a Home decision card', () => {
  it('has Save in the row under the picture, after Details', () => {
    const html = draw(<FeedPostCard post={post} />)
    const at = ['data-testid="card-picture"', 'data-testid="card-row"', 'aria-label="Details: Test decision"', 'aria-label="Save: Test decision"'].map((m) => html.indexOf(m))
    expect(at).not.toContain(-1)
    expect([...at].sort((a, b) => a - b)).toEqual(at)
  })

  // #5502: the press goes through the card's own Save, with exactly what the card gives it.
  it('saves the decision when its Save is pressed, and takes it off on the next press', () => {
    const saveOf = () => {
      const save = find(treeOf(() => FeedPostCard({ post })), SaveDecisionButton)
      expect(save).toBeDefined()
      return treeOf(() => SaveDecisionButton(save!))
    }
    handler(saveOf(), 'Save: Test decision')!(click)
    expect(listSaved()).toEqual([expect.objectContaining({ id: 'd1', headline: 'Test decision', place: 'Testville, AL', date: '2026-01-02' })])
    expect(draw(<FeedPostCard post={post} />)).toContain('aria-label="Saved: Test decision. Press to take it off your list."')
    handler(saveOf(), 'Saved: Test decision. Press to take it off your list.')!(click)
    expect(listSaved()).toEqual([])
  })

  it('has no Save on a card with no decision', () => {
    const html = draw(<FeedPostCard post={{ ...post, outcome: null, decisionUrl: null, decisionId: null }} />)
    expect(html).not.toContain('data-testid="save-decision"')
    expect(html).not.toContain('>Details<')
  })
})

describe('the star on a decision card', () => {
  const card: ApiCard = { headline: 'Test decision', stats: [], jurisdiction: 'Testville', date: '2026-01-02', url: '/decisions/d1' }
  const carousel = () => draw(<LensCarousel cards={[card]} lens={{ id: 'decisions', em: '', label: 'Decisions', clr: '#0f766e' }} />)

  it('is off until the decision is saved', () => {
    expect(carousel()).toContain('aria-label="Save story"')
  })

  it('is on for a decision saved anywhere on the site: one list on this device', () => {
    toggleSaved(entry)
    const html = carousel()
    expect(html).toContain('aria-pressed="true"')
    expect(html).not.toContain('Saved to Following')
  })
})

describe('the saved list', () => {
  it('says it is empty in plain words, and that it is on this device', () => {
    const html = draw(<SavedDecisions />)
    expect(html).toContain(NO_SAVED)
    expect(html.split(SAVED_NOTE)).toHaveLength(2)
    expect(SAVED_NOTE).toBe('Saved on this device. No account needed.')
  })

  it('lists each saved decision, newest first, opening our own page for it', () => {
    toggleSaved(entry)
    toggleSaved({ id: 'd 2', headline: 'Second decision', place: 'Otherville, AL', date: null })
    const html = draw(<SavedDecisions />)
    expect(html).not.toContain(NO_SAVED)
    expect(html.match(/<li/g)).toHaveLength(2)
    expect(html.indexOf('href="/decisions/d%202"')).toBeGreaterThan(-1)
    expect(html.indexOf('href="/decisions/d%202"')).toBeLessThan(html.indexOf('href="/decisions/d1"'))
    expect(html).toContain('aria-label="Take off your list: Second decision"')
    expect(html.split(SAVED_NOTE)).toHaveLength(2)
  })
})
