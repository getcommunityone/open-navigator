// @vitest-environment node
// What the page's controls do. Without a DOM, the clip's stage is drawn as itself and its element tree is kept, so a test
// can press a real button's handler. Every record here is a test stand-in.
import { isValidElement, type ReactNode } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { InfiniteQueryObserver, QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fetchReels, type ReelClip } from '../api/reels'
import { feedQuery } from '../components/reels/useReels'
import { followTarget } from '../lib/follows'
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
vi.mock('../lib/follows', () => ({ followTarget: vi.fn(), reportSubscribe: vi.fn() }))
vi.mock('../components/FollowTargetButton', () => ({ SIGN_IN_PROVIDERS: [], SignInToFollow: () => null }))
vi.mock('../components/feed/useReaderFollows', () => ({ useReaderFollows: () => reader }))
vi.mock('../contexts/AuthContext', () => ({ useAuth: () => ({ login: () => {} }) }))
vi.mock('../contexts/LocationContext', () => ({ useLocation: () => ({ location: null }) }))
vi.mock('../hooks/useOfferedProviders', () => ({ useOfferedProviders: () => [] }))
vi.mock('../components/SiteHeader', () => ({ default: () => null }))
vi.mock('../components/AuthErrorBanner', () => ({ default: () => null }))
vi.mock('../instrumentation', () => ({ tracer: { startSpan: () => ({ end: () => {} }) } }))

const clip = (id: string, over: Partial<ReelClip> = {}): ReelClip => ({
  event_decision_id: id, event_meeting_id: 5, video_id: 'abcdefghijk', start_seconds: 10, end_seconds: 50,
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
  vi.mocked(fetchReels).mockResolvedValue({ items, total, limit: 12, offset: 0 })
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
  vi.mocked(fetchReels).mockReset()
  vi.mocked(followTarget).mockReset().mockResolvedValue({ created: true, weekly_email: true } as never)
})

describe('Follow on a clip', () => {
  it('follows that clip’s town, once', async () => {
    const { draw } = await open([clip('d1'), clip('d2')], '/reels?reel=d2')
    draw()
    press('Follow Testville')
    await settle()
    expect(followTarget).toHaveBeenCalledTimes(1)
    expect(followTarget).toHaveBeenCalledWith('place', 'd2_place')
  })
  it('follows nothing for a signed-out reader', async () => {
    reader.signedIn = false
    const { draw } = await open([clip('d1')])
    draw()
    press('Follow Testville')
    await settle()
    expect(followTarget).not.toHaveBeenCalled()
  })
  it('is absent, and a right swipe follows nothing, on a clip with no town id', async () => {
    const { draw } = await open([clip('d1', { jurisdiction_id: null })])
    draw()
    expect(() => press('Follow Testville')).toThrow('no button')
    stage.onAction!('follow')
    await settle()
    expect(followTarget).not.toHaveBeenCalled()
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
