// @vitest-environment node
// What the page's controls do. Without a DOM, the clip's stage is drawn as itself and its element tree is kept, so a test
// can press a real button's handler. Every record here is a test stand-in.
import { readFileSync } from 'node:fs'
import { isValidElement, type ReactNode } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { InfiniteQueryObserver, QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fetchReels, type ReelClip } from '../api/reels'
import { feedQuery } from '../components/reels/useReels'
import api from '../lib/api'
import { clearNotice, currentNotice, undoNotice } from '../lib/notice'
import ReelsPage from './ReelsPage'

const reader = vi.hoisted(() => ({ signedIn: true, follows: [] as unknown[], pending: false, failed: false }))
const stage = vi.hoisted(() => ({ tree: null as unknown, onAction: null as ((action: 'follow' | 'next', stay?: boolean) => void) | null }))
vi.mock('../components/reels/ReelStage', async (load) => {
  const real = (await load<typeof import('../components/reels/ReelStage')>()).default
  return {
    default: (props: Parameters<typeof real>[0]) => {
      const tree = real(props)
      stage.tree = tree
      stage.onAction = props.onAction
      return tree
    },
  }
})
vi.mock('../api/reels', () => ({ fetchReels: vi.fn() }))
vi.mock('../lib/api', () => ({ default: { get: vi.fn(async () => ({ data: { follows: [], all_off: false } })), post: vi.fn(), delete: vi.fn() } }))
vi.mock('../lib/analytics', () => ({ track: vi.fn() }))
vi.mock('../components/FollowTargetButton', () => ({ SIGN_IN_PROVIDERS: [], SignInToFollow: () => null }))
vi.mock('../components/feed/useReaderFollows', () => ({ useReaderFollows: () => reader }))
vi.mock('../contexts/AuthContext', () => ({ useAuth: () => ({ login: () => {} }) }))
const saved = vi.hoisted(() => ({ location: null as unknown }))
vi.mock('../contexts/LocationContext', () => ({ useLocation: () => saved }))
// The search panel is drawn as itself and what the page gave it is kept, as the stage is.
const panel = vi.hoisted(() => ({ everywhere: false, onPlay: null as ((choice: null) => void) | null }))
vi.mock('../components/reels/ReelSearch', async (load) => {
  const real = await load<typeof import('../components/reels/ReelSearch')>()
  const Real = real.default
  return {
    ...real,
    default: (props: Parameters<typeof Real>[0]) => {
      Object.assign(panel, { everywhere: props.everywhere, onPlay: props.onPlay })
      return <Real {...props} />
    },
  }
})
const went = vi.hoisted(() => vi.fn())
vi.mock('react-router-dom', async (load) => ({ ...(await load<typeof import('react-router-dom')>()), useNavigate: () => went }))
vi.mock('../hooks/useOfferedProviders', () => ({ useOfferedProviders: () => [] }))
vi.mock('../components/SiteHeader', () => ({ default: () => null }))
vi.mock('../components/AuthErrorBanner', () => ({ default: () => null }))
vi.mock('../instrumentation', () => ({ tracer: { startSpan: () => ({ end: () => {} }) } }))

const clip = (id: string, over: Partial<ReelClip> = {}): ReelClip => ({
  reel_id: id, kind: 'decision', event_decision_id: id, event_meeting_id: 5, video_id: 'abcdefghijk', player: 'youtube', start_seconds: 10, end_seconds: 50,
  headline: 'A test item', jurisdiction_id: `${id}_place`, jurisdiction_name: 'Testville city', state_code: 'AL', ...over,
})

/** The handler of the button with this accessible name in the drawn stage. */
function press(label: string): void {
  const find = (node: ReactNode): (() => void) | undefined => {
    if (Array.isArray(node)) return node.map(find).find(Boolean)
    if (!isValidElement<{ 'aria-label'?: string; onClick?: () => void; children?: ReactNode }>(node)) return undefined
    return node.props['aria-label'] === label ? node.props.onClick : find(node.props.children)
  }
  const onClick = find(stage.tree as ReactNode)
  if (!onClick) throw new Error(`no button named ${label}`)
  onClick()
}

/** The page with the feed's first page already loaded. */
async function open(items: ReelClip[], url = '/reels', total = items.length) {
  vi.mocked(fetchReels).mockResolvedValue({ items, total, kinds: [], limit: 12, offset: 0 })
  const qc = new QueryClient({ defaultOptions: { queries: { retryDelay: 0 } } })
  await qc.prefetchInfiniteQuery(feedQuery)
  const draw = () =>
    renderToStaticMarkup(
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={[url]}>
          <ReelsPage />
        </MemoryRouter>
      </QueryClientProvider>,
    )
  return { qc, draw }
}

/** Lets a mutation or a fetch that was started reach its request. */
const settle = () => new Promise((done) => setTimeout(done, 20))

beforeEach(() => {
  Object.assign(reader, { signedIn: true, follows: [] })
  Object.assign(stage, { tree: null })
  saved.location = null
  vi.mocked(fetchReels).mockReset()
  clearNotice()
  vi.mocked(api.post).mockReset().mockImplementation(async (_, body) => ({ data: { ...(body as object), following: true, follower_count: 1, created: true, weekly_email: true } }) as never)
  vi.mocked(api.delete).mockReset().mockResolvedValue({ data: { target_type: 'place', target_id: 'd1_place', following: false, follower_count: 0, created: false, weekly_email: false } } as never)
})

describe('Follow on a clip', () => {
  it('follows that clip’s town, once', async () => {
    const { draw } = await open([clip('d1'), clip('d2')], '/reels?reel=d2')
    draw()
    press('Follow Testville')
    await settle()
    expect(api.post).toHaveBeenCalledTimes(1)
    expect(api.post).toHaveBeenCalledWith('/follows', { target_type: 'place', target_id: 'd2_place' })
  })
  it('says what it turned on, in the page’s own line, and Undo takes the town out again (#5593)', async () => {
    const { draw } = await open([clip('d1')])
    draw()
    press('Follow Testville')
    await settle()
    expect(draw()).toContain('<div role="status" class="notice-at-line"><div class="notice" data-testid="notice"><p>Following Testville. Its weekly email is on.</p>')
    await undoNotice(currentNotice()!)
    expect(api.delete).toHaveBeenCalledWith('/follows?target_type=place&target_id=d1_place')
    expect(currentNotice()).toBeNull()
  })
  it('says so when the follow didn’t save', async () => {
    vi.mocked(api.post).mockRejectedValue(new Error('down'))
    const { draw } = await open([clip('d1')])
    draw()
    press('Follow Testville')
    await settle()
    expect(currentNotice()!.text).toBe('That follow didn’t save. Please try again.')
  })
  it('gives a signed-out reader’s prompt the clip’s town to keep (#5593)', () => {
    const source = readFileSync(new URL('./ReelsPage.tsx', import.meta.url), 'utf8')
    expect(source).toContain("follow={{ type: 'place', id: prompt.placeId, name: prompt.townName }}")
  })
  it('follows nothing for a signed-out reader', async () => {
    reader.signedIn = false
    const { draw } = await open([clip('d1')])
    draw()
    press('Follow Testville')
    await settle()
    expect(api.post).not.toHaveBeenCalled()
  })
  it('is absent, and a right swipe follows nothing, on a clip with no town id', async () => {
    const { draw } = await open([clip('d1', { jurisdiction_id: null })])
    draw()
    expect(() => press('Follow Testville')).toThrow('no button')
    stage.onAction!('follow')
    await settle()
    expect(api.post).not.toHaveBeenCalled()
  })
})

describe('everyone’s clips from the search, for a reader with a town (#5637)', () => {
  it('opens their list at its own address, in the search’s step of the history', async () => {
    saved.location = { state: 'AL', city: 'Testville', county: '', jurisdiction_id: 'testville_1' }
    vi.mocked(fetchReels).mockResolvedValue({ items: [clip('d1')], total: 1, kinds: [], limit: 12, offset: 0 })
    const qc = new QueryClient()
    // The page gives the keyboard back to itself after a choice; there is no page here to focus.
    vi.stubGlobal('document', { getElementById: () => null })
    renderToStaticMarkup(
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={[{ pathname: '/reels', state: { search: true } }]}>
          <ReelsPage />
        </MemoryRouter>
      </QueryClientProvider>,
    )
    expect(panel.everywhere).toBe(true)
    panel.onPlay!(null)
    expect(went).toHaveBeenCalledWith('/reels?tab=national', { replace: true, state: null })
    const source = readFileSync(new URL('../components/reels/ReelSearch.tsx', import.meta.url), 'utf8')
    expect(source).toContain('<Everywhere onPress={() => onPlay(null)} />')
    vi.unstubAllGlobals()
  })
})

describe('a next page that failed', () => {
  it('is asked for again by “next” at the last loaded clip', async () => {
    const { qc, draw } = await open([clip('d1')], '/reels', 24)
    vi.mocked(fetchReels).mockRejectedValue(new Error('down'))
    await new InfiniteQueryObserver(qc, feedQuery).fetchNextPage()
    vi.mocked(fetchReels).mockClear()
    draw()
    expect(fetchReels).not.toHaveBeenCalled()
    stage.onAction!('next')
    await settle()
    expect(fetchReels).toHaveBeenCalledWith({ limit: 12, offset: 12 })
  })
})
