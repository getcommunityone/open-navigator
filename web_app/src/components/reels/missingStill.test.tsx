// @vitest-environment node
// Missing YouTube still handling on the Reels card and Home's strip (#5785). Every record here is a test stand-in.
import { isValidElement, type ReactNode } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import type { Reel } from '../../utils/reels'
import { placeIn } from '../../utils/reelChoice'
import { lookAtStill, videosAhead, visibleStripReels, withoutGone } from './missingStill'
import { ReelsStripView } from './ReelsStrip'

vi.mock('../../lib/api', () => ({ default: { get: vi.fn(async () => ({ data: {} })) } }))

const makeReel = (n: number, over: Partial<Reel> = {}): Reel => ({
  id: `r${n}`,
  kind: 'topic',
  meetingId: null,
  videoId: `vid0000000${n}`.slice(0, 11),
  player: 'youtube',
  mediaUrl: null,
  start: 10,
  end: 70,
  headline: `Topic ${n}`,
  outcome: null,
  voteYes: null,
  voteNo: null,
  theme: null,
  summary: null,
  jurisdictionId: `town_${n}`,
  stateCode: 'IA',
  townName: `Town ${n}`,
  place: `Town ${n}, IA`,
  bodyName: 'Board of Supervisors',
  date: '2026-12-01',
  topics: [{ slug: 'data-center', name: 'Data center' }],
  topicMentions: 5,
  matchedPhrases: ['data center'],
  meetingUrl: `/meetings/video/vid0000000${n}`.slice(0, 27),
  decisionUrl: null,
  ...over,
})

type Props = { children?: ReactNode; [name: string]: unknown }
function all(node: ReactNode, wanted: (props: Props, type: unknown) => boolean): { type: unknown; props: Props }[] {
  if (Array.isArray(node)) return node.flatMap((n) => all(n, wanted))
  if (!isValidElement<Props>(node)) return []
  return [...(wanted(node.props, node.type) ? [{ type: node.type, props: node.props }] : []), ...all(node.props.children, wanted)]
}

function capture(component: () => ReactNode): ReactNode {
  let tree: ReactNode = null
  const Capture = () => <>{(tree = component())}</>
  renderToStaticMarkup(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <Capture />
      </MemoryRouter>
    </QueryClientProvider>,
  )
  return tree
}

describe('a clip whose YouTube video is gone, on /reels (#5785)', () => {
  type Img = Parameters<typeof lookAtStill>[2] & object
  const answer = (naturalWidth: number | null) => {
    const onGone = vi.fn()
    const img = { naturalWidth: naturalWidth ?? 0, src: '', onload: null } as Img
    lookAtStill('PhZMyx_n3fE', onGone, img)
    expect(img.src).toBe('https://i.ytimg.com/vi/PhZMyx_n3fE/hqdefault.jpg')
    // No answer at all is an error event, which nothing listens for.
    if (naturalWidth !== null) (img.onload as unknown as () => void)()
    return onGone
  }

  it('is told by YouTube’s small grey picture, never by a picture that can’t be fetched', () => {
    expect(answer(120)).toHaveBeenCalledWith('PhZMyx_n3fE')
    expect(answer(480)).not.toHaveBeenCalled()
    expect(answer(null)).not.toHaveBeenCalled()
  })

  it('is looked for on the card and the two clips after it, playing or not', () => {
    const list = [1, 2, 3, 4, 5].map((n) => makeReel(n))
    list[2] = makeReel(3, { videoId: 'openpublica:3', player: 'file' })
    expect(videosAhead(list, 1)).toEqual([list[1]!.videoId, list[3]!.videoId])
    expect(videosAhead([list[0]!, makeReel(6, { videoId: list[0]!.videoId })], 0)).toEqual([list[0]!.videoId])
    expect(videosAhead(list, 4)).toEqual([list[4]!.videoId])
    expect(videosAhead([], -1)).toEqual([])
  })

  it('leaves the list with every clip of its video, and the reader’s place goes to the next clip', () => {
    const [a, b, c] = [makeReel(1), makeReel(2), makeReel(3)]
    const again = makeReel(4, { videoId: b!.videoId })
    const left = withoutGone([a!, b!, again, c!], [b!.videoId])
    expect(left.map((r) => r.id)).toEqual(['r1', 'r3'])
    expect(left[placeIn(left, { index: 1, id: 'r2', picked: [] }, false)]!.id).toBe('r3')
    const file = makeReel(9, { videoId: 'openpublica:9', player: 'file' })
    expect(withoutGone([file], ['openpublica:9'])).toEqual([file])
  })
})

describe('missing YouTube still on Home’s ReelsStrip (#5785)', () => {
  it('drops clips whose video still is missing, backfills from pool, keeps file clips, and hides the strip if none remain', () => {
    const pool = [1, 2, 3, 4, 5].map((n) => makeReel(n))
    const initial = pool.slice(0, 4)

    // Dropping clip 1 promotes clip 5 from pool so all 4 slots stay filled with live videos.
    const afterOneGone = visibleStripReels(initial, pool, [pool[0]!.videoId], 4)
    expect(afterOneGone.map((r) => r.id)).toEqual(['r2', 'r3', 'r4', 'r5'])

    // Open Publica file clips are never dropped by YouTube still failures.
    const op = makeReel(9, { videoId: 'openpublica:9', player: 'file', mediaUrl: 'https://archive.org/download/op-9/m.mp4' })
    expect(visibleStripReels([pool[0]!, op], undefined, [pool[0]!.videoId, 'openpublica:9'], 4).map((r) => r.id)).toEqual(['r9'])

    // If every clip's video is gone, visible list is empty so ReelsStripView renders nothing.
    expect(visibleStripReels([pool[0]!], undefined, [pool[0]!.videoId], 4)).toEqual([])
  })

  it('drops a clip on YouTube’s grey picture, and keeps it when the picture can’t be fetched', () => {
    const r = makeReel(1, { videoId: 'PhZMyx_n3fE' })
    const onMissing = vi.fn()
    const tree = capture(() => ReelsStripView({ reels: [r], total: 1 }))
    const clip = all(tree, (p) => p.reel === r)[0]!
    const clipTree = (clip.type as (props: Props) => ReactNode)({ ...clip.props, onMissing })
    const img = all(clipTree, (_, type) => type === 'img')[0]!
    expect(img.props.onError).toBeUndefined()
    const load = img.props.onLoad as (e: { currentTarget: { naturalWidth: number } }) => void
    load({ currentTarget: { naturalWidth: 480 } })
    expect(onMissing).not.toHaveBeenCalled()
    load({ currentTarget: { naturalWidth: 120 } })
    expect(onMissing).toHaveBeenCalledOnce()
  })
})
