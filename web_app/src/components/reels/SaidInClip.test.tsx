// "Said in this clip" (#5591). Every line here is a test stand-in.
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import api from '../../lib/api'
import { reelFromClip } from '../../utils/reels'
import { saidInClip, transcriptQuery } from './clipWords'
import ReelDetails from './ReelDetails'
import ReelStage from './ReelStage'

vi.mock('../../lib/api', () => ({ default: { get: vi.fn() } }))

const cue = (start: number, text: string) => ({ start, text })
const reel = reelFromClip({
  event_decision_id: 'd1', event_meeting_id: 5, video_id: 'abcdefghijk', start_seconds: 10, end_seconds: 50, headline: 'Council approves a test item',
})!
const words = (html: string) => html.split(/<[^>]*>/).join(' ')

/** Details as it opens, once the recording's transcript has answered. */
async function details(segments: { start: number; text: string }[]) {
  vi.mocked(api.get).mockResolvedValue({ data: { video_id: 'abcdefghijk', has_transcript: segments.length > 0, segment_count: segments.length, segments } } as never)
  const qc = new QueryClient()
  await qc.prefetchQuery(transcriptQuery('abcdefghijk'))
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <ReelDetails reel={reel} onClose={() => {}} onSkip={() => {}} />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

beforeEach(() => vi.mocked(api.get).mockReset())

describe('the words of a clip', () => {
  it('are the captions that start in it, in order, and no others', () => {
    const cues = [cue(9.9, 'before it'), cue(10, 'the next item is'), cue(49.9, 'the bridge repair'), cue(50, 'after it')]
    expect(saidInClip(cues, 10, 50)).toEqual({ text: 'the next item is the bridge repair', leftOut: false })
  })
  it('are said once when captions roll, without sound marks, and not in capitals', () => {
    const cues = [cue(10, 'THE NEXT ITEM'), cue(10.01, 'THE NEXT ITEM IS THE BRIDGE'), cue(14, '[Applause]')]
    expect(saidInClip(cues, 10, 50)?.text).toBe('The next item is the bridge')
  })
  it('are null with no captions there, or only sounds', () => {
    expect(saidInClip([], 10, 50)).toBeNull()
    expect(saidInClip([cue(60, 'later')], 10, 50)).toBeNull()
    expect(saidInClip([cue(12, '[Music]')], 10, 50)).toBeNull()
  })
  it('leave out a line that may still name a resident, with the lines beside it, and keep the rest', () => {
    const cues = [cue(10, 'the next speaker please'), cue(12, 'good evening my name is'), cue(14, 'Jane Example'), cue(16, 'thank you'), cue(18, 'I support the bridge repair')]
    const said = saidInClip(cues, 10, 50)!
    expect(said).toEqual({ text: '… thank you I support the bridge repair', leftOut: true })
    expect(saidInClip([cue(10, 'Ms. Jane Example is here')], 10, 50)).toBeNull()
  })
  it('leave out a street number the filter missed and anything about a child, but keep the filter’s own mark', () => {
    for (const line of ['at 12 Example Street tonight', 'my daughter Ann walks there']) {
      expect(saidInClip([cue(10, 'hello'), cue(12, 'and so'), cue(14, line), cue(16, 'and'), cue(18, 'that is all')], 10, 50)?.text).toBe('hello … that is all')
    }
    expect(saidInClip([cue(10, 'the lot at (address removed) is vacant')], 10, 50)).toEqual({ text: 'the lot at (address removed) is vacant', leftOut: false })
  })
})

describe('Said in this clip, in Details', () => {
  it('shows the words, marked as machine-made, in a box the keyboard can scroll', async () => {
    const html = await details([cue(5, 'too early'), cue(12, 'we now take up the bridge repair')])
    expect(html).toMatch(/<h3[^>]*>Said in this clip<\/h3>/)
    expect(words(html)).toContain('Machine-made captions, may have mistakes')
    expect(html).toMatch(/tabindex="0"[^>]*><p[^>]*>we now take up the bridge repair<\/p>/i)
    expect(html).not.toContain('too early')
    expect(html).not.toContain('left out for privacy')
  })
  it('says so when words are left out', async () => {
    const html = await details([cue(12, 'my name is Jane Example'), cue(14, 'and'), cue(16, 'the bridge needs repair')])
    expect(words(html)).toContain('“…” is where words are left out for privacy')
    expect(html).not.toContain('Example')
  })
  it('isn’t there at all without timed captions in the clip, nor while they load', async () => {
    for (const segments of [[], [cue(90, 'later on')]]) expect(await details(segments)).not.toMatch(/Said in this clip|reel-said|Machine-made/)
    const waiting = renderToStaticMarkup(
      <QueryClientProvider client={new QueryClient()}>
        <MemoryRouter><ReelDetails reel={reel} onClose={() => {}} onSkip={() => {}} /></MemoryRouter>
      </QueryClientProvider>,
    )
    expect(waiting).not.toMatch(/Said in this clip|reel-said|Machine-made/)
  })
  it('asks the meeting page’s own route, whose words are already filtered', async () => {
    await details([])
    expect(vi.mocked(api.get).mock.calls).toEqual([['/meeting/abcdefghijk/transcript']])
  })
  it('is only in Details: the card itself asks for no transcript', () => {
    const html = renderToStaticMarkup(
      <QueryClientProvider client={new QueryClient()}>
        <MemoryRouter><ReelStage reel={reel} playing following={false} onPlay={() => {}} onAction={() => {}} onMap={() => {}} /></MemoryRouter>
      </QueryClientProvider>,
    )
    expect(html).not.toContain('Said in this clip')
    expect(html).toContain('cc_load_policy=1')
  })
})
