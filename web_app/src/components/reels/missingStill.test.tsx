// @vitest-environment node
// Missing YouTube still handling on the Reels card and Home's strip (#5785). Every record here is a test stand-in.
import { isValidElement, type ReactNode } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import type { Reel } from '../../utils/reels'
import { saysVideoGone, visibleStripReels } from './missingStill'
import ReelStage from './ReelStage'
import ReelStill from './ReelStill'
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

describe('missing YouTube still on the Reels card (#5785)', () => {
  it('takes only YouTube’s own small grey picture, on the still every video has, as a sign the video is gone', () => {
    expect(saysVideoGone('youtube', { naturalWidth: 120 })).toBe(true)
    // The large stills are missing for many good videos: only the last one counts.
    expect(saysVideoGone('youtube', { naturalWidth: 120 }, false)).toBe(false)
    expect(saysVideoGone('youtube', { naturalWidth: 480 })).toBe(false)
    expect(saysVideoGone('file', { naturalWidth: 120 })).toBe(false)
  })

  it('wires onMissing from ReelStage through to ReelStill with the clip', () => {
    const r = makeReel(1, { videoId: 'PhZMyx_n3fE' })
    const onMissing = vi.fn()
    const tree = capture(() =>
      ReelStage({
        reel: r,
        playing: false,
        following: false,
        onPlay: () => {},
        onAction: () => {},
        onMap: () => {},
        onMissing,
      }),
    )
    const still = all(tree, (_, type) => type === ReelStill)[0]!
    expect(still.props.videoId).toBe('PhZMyx_n3fE')
    ;(still.props.onMissing as () => void)()
    expect(onMissing).toHaveBeenCalledWith(r)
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
