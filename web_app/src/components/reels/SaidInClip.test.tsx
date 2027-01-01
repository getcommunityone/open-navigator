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
  reel_id: 'd1', kind: 'decision', event_decision_id: 'd1', event_meeting_id: 5, video_id: 'abcdefghijk', player: 'youtube', start_seconds: 10, end_seconds: 50, headline: 'Council approves a test item',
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
  // Each kind was found in a real clip, after the API's own filter had read its captions.
  it.each([
    ['a house number set apart from its street', ["Hi, I'm Jane E., 12, Example Drive, Northwest"]],
    ['a state and ZIP code, with the misheard street before them', ["right, I'm Jane E., um, 4 sell win score,", 'Anytown, Georgia 30000. OK']],
    ['a person by the street they live on', ['go back once more. Joan on 10th Avenue.', 'Across the street']],
    ['a surname spelled out', ["I'm Jane E., that's E X A M P L E, with the firm"]],
    ['a full name beside a shortened one', ['do I have Jane E., Joan Example, and anybody else']],
    ['a full name after a shortened one, over two captions', ['This is uh John S. and', 'Joan Example. Did they call']],
    ['who is asking for a permit', ['where Joan Example is petitioning for', 'a certificate']],
    ['a family and its health', ['We lost my mother 2 years ago from', 'an illness. She lived there']],
    ['a child spoken to', ["and your dad said he'd like you to go home"]],
  ])('leave out %s', (_, lines) => {
    const cues = ['hello all', 'and so', ...lines, 'and', 'that is all'].map((text, i) => cue(10 + 2 * i, text))
    expect(saidInClip(cues, 10, 50)?.text).toMatch(/^(hello all )?(and so )?… (and )?that is all$/)
  })
  it('leave out the answer to "state your name and address", which runs over several captions', () => {
    const lines = ['welcome', 'and so', 'please state your name and address', 'and county. And her brother', 'Joan Example, Example Drive as well', 'Anytown, Example County. OK', 'and your role', 'thank you', 'the item is a license']
    expect(saidInClip(lines.map((text, i) => cue(10 + 4 * i, text)), 10, 50)?.text).toBe('welcome … the item is a license')
  })
  it('leave out an answer that began before the clip did, and never show what was said before it', () => {
    const cues = [cue(4, 'please state your name and address'), cue(8, 'good evening'), cue(12, 'Joan Example, Example Court, Anytown'), cue(16, 'OK'), cue(20, 'and your role'), cue(24, 'thank you'), cue(28, 'the item is a license')]
    expect(saidInClip(cues, 10, 50)).toEqual({ text: '… the item is a license', leftOut: true })
  })
  it('keep lines that only look private (#5891)', () => {
    const fine = [
      'This is Z3026. Tommy S. Petitions to rezone', 'the applicant is Todd P. Uh three requests', 'Ms. June L. Good morning. It is',
      'structure on the property located at (address removed) in the', 'The property located to the west.', 'a $317,000 into the Stillman Boulevard Bridge.',
      'and $6 million for Greensboro Avenue', 'we appreciate your support for youth sports', 'the foundation of every child', 'bike Lanes on 108th Avenue',
      'homes facing Paul W. Bryant Drive', 'right up there. Um So they are requesting',
    ]
    const hidden = fine.filter((line) => saidInClip([cue(10, 'hello'), cue(14, line), cue(18, 'that is all')], 10, 50)?.leftOut)
    expect(hidden).toEqual([])
  })
  it('still leave out the lines those look like (#5891)', () => {
    const giveAway = [
      'Tommy S. Example wants to rezone', 'property located at four Example in the', 'dancing at 1385. Example Road,', 'at 1507 Paul W. Bryant Drive',
      'students Jane D. and the rest', 'my kids ride that bus', 'three students from the grade', 'a child was there',
    ]
    const shown = giveAway.filter((line) => !saidInClip([cue(10, 'hello'), cue(12, 'and so'), cue(14, line), cue(16, 'and'), cue(18, 'that is all')], 10, 50)?.leftOut)
    expect(shown).toEqual([])
    // Cut between two captions, it is still read as one.
    expect(saidInClip([cue(10, 'the property located at'), cue(14, 'four Example in the'), cue(18, 'and so'), cue(22, 'that is all')], 10, 50)?.leftOut).toBe(true)
  })
  it('keep a business’s everyday name, also cut between two captions, and still leave out a person’s (#5989)', () => {
    const leftOut = (...lines: string[]) => saidInClip([cue(10, 'hello'), ...lines.map((l, i) => cue(14 + i, l)), cue(30, 'that is all')], 10, 50)?.leftOut
    expect(leftOut('Harbor Lantern LLC doing business as Miss Tea House')).toBe(false)
    expect(leftOut('Harbor Lantern LLC doing business as', 'Miss Tea House Miss Tea House')).toBe(false)
    expect(leftOut('Harbor Lantern LLC doing business as Miss Tea House', 'my name is Jane Example')).toBe(true)
  })
  it('keep officials, bodies, amounts and places that only look like one of these', () => {
    const text = 'the City Council approved 10,000 square feet on Example Road, and Council Member Joan Example asked about item 41422 and a a a plan'
    expect(saidInClip([cue(10, text)], 10, 50)).toEqual({ text, leftOut: false })
    const streets = 'the Library on 10th Avenue, Traffic on Example Road and the lots on 5th Street need work'
    expect(saidInClip([cue(10, streets)], 10, 50)).toEqual({ text: streets, leftOut: false })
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
  it('isn’t there at all without timed captions in the clip', async () => {
    for (const segments of [[], [cue(90, 'later on')]]) expect(await details(segments)).not.toMatch(/Said in this clip|reel-said|Machine-made|data-loading/)
  })
  it('keeps its room while it loads, claims nothing yet, and says when the load failed', async () => {
    const page = (qc: QueryClient) =>
      renderToStaticMarkup(
        <QueryClientProvider client={qc}>
          <MemoryRouter><ReelDetails reel={reel} onClose={() => {}} onSkip={() => {}} /></MemoryRouter>
        </QueryClientProvider>,
      )
    const waiting = page(new QueryClient())
    expect(waiting).toMatch(/min-height:224px[^>]*data-loading/)
    expect(waiting).not.toMatch(/Said in this clip|reel-said|Machine-made/)
    // A drawing to text can't ask again as the page does on opening, so it shows the failed answer as it stands.
    const qc = new QueryClient({ defaultOptions: { queries: { retryOnMount: false } } })
    qc.getQueryCache().build(qc, { queryKey: transcriptQuery('abcdefghijk').queryKey }).setState({ status: 'error', error: new Error('down'), fetchStatus: 'idle' })
    expect(words(page(qc))).toMatch(/The words said in this clip could not be loaded right now\.\s+Try again/)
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
