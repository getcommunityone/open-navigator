import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { readFileSync } from 'node:fs'
import type { Stance } from '../../utils/boxSplit'
import { contrastRatio } from '../../utils/folioRamp'
import { BOX_COLORS, QUESTION_COLOR } from '../home/storyColors'
import QuoteCard from './QuoteCard'
import { positionChipColors } from './quoteCardUtils'

// Test-only wording: nothing here is served by the app.
describe('QuoteCard (#1108)', () => {
  it('shows the real thumbnail, play label, place/date, highlighted quote and speaker row', () => {
    const html = renderToStaticMarkup(
      <QuoteCard
        place="Testville, MO"
        date="2026-05-07"
        quote="we need <mark>data center</mark> answers"
        side="against"
        speakerName="Test P."
        role="Resident"
        item="Rezoning for a site"
        videoId="7VghnjHd_1w"
        startSeconds={247}
        url="https://www.youtube.com/watch?v=7VghnjHd_1w&t=247s"
      />,
    )
    expect(html).toContain('https://i.ytimg.com/vi/7VghnjHd_1w/hqdefault.jpg')
    expect(html).toContain('alt="Recording of the Testville, MO meeting"')
    expect(html).toContain('Hear it at 4:07')
    expect(html).toContain('Test P.</span> · Testville, MO · May 7, 2026')
    expect(html).toMatch(/<mark[^>]*>data center<\/mark>/)
    expect(html).toContain('Test P.')
    expect(html).toContain('Spoke against')
    expect(html).toContain('On: Rezoning for a site')
    expect(html).not.toContain('In the meeting')
  })
  it('has no image without a video, and no speaker row for a meeting passage', () => {
    const html = renderToStaticMarkup(<QuoteCard place="Testville, MO" date={null} quote="a passage" meeting="Council" />)
    expect(html).not.toContain('<img')
    expect(html).not.toContain('qcard-speaker')
    expect(html).toContain('In the meeting · Council')
  })
  it('the header variant never shows the image and names the start time', () => {
    const html = renderToStaticMarkup(<QuoteCard variant="header" place="Testville, MO" quote="q" videoId="7VghnjHd_1w" startSeconds={65} />)
    expect(html).not.toContain('<img')
    expect(html).toContain('from 1:05')
  })
  it('draws no initials avatar and leaves a missing name out', () => {
    const html = renderToStaticMarkup(<QuoteCard place="Testville" quote="q" side="for" />)
    expect(html).not.toContain('qcard-avatar')
    expect(html).not.toContain('qcard-name')
    expect(html).toContain('Spoke for')
  })
  it('shows the AI summary, labelled, and the meeting analysis link when on record (#1124)', () => {
    const html = renderToStaticMarkup(
      <QuoteCard
        place="Testville, GA"
        quote="a passage"
        meeting="Council"
        summary="The board <b>discussed</b> a pause."
        analysisUrl="/meetings/12?state=GA"
      />,
    )
    expect(html).toContain('qcard-summary-label')
    // React-escaped: markup in the record is shown as text, never rendered.
    expect(html).toContain('The board &lt;b&gt;discussed&lt;/b&gt; a pause.')
    expect(html).toContain('class="qcard-summary-text"')
    expect(html).toContain('href="/meetings/12?state=GA"')
    expect(html).toContain('Open the meeting analysis →')
    expect(html).toContain('In the meeting · Council')
  })
  it('shows no summary block and no link without them (#1124)', () => {
    const html = renderToStaticMarkup(<QuoteCard place="Testville, GA" quote="a passage" summary="   " analysisUrl={null} />)
    expect(html).not.toContain('qcard-summary-label')
    expect(html).not.toContain('qcard-summary')
    expect(html).not.toContain('Open the meeting analysis')
  })
  it('names an attributed speaker instead of "In the meeting" (#1124)', () => {
    const html = renderToStaticMarkup(<QuoteCard place="Testville, GA" quote="a passage" meeting="Council" speakerName="Test P." role="Resident" />)
    expect(html).toContain('Test P.')
    expect(html).toContain('Resident')
    expect(html).not.toContain('In the meeting')
  })
})

describe('QuoteCard inline video (#1277, the story maps hover card)', () => {
  it('autoplay embeds the recording muted at the moment, with no play button', () => {
    const html = renderToStaticMarkup(<QuoteCard compact inlineVideo="autoplay" place="Testville, AZ" quote="q" videoId="7VghnjHd_1w" startSeconds={247} />)
    expect(html).toContain('<iframe')
    expect(html).toContain('youtube-nocookie.com/embed/7VghnjHd_1w?autoplay=1&amp;mute=1&amp;start=247&amp;playsinline=1&amp;controls=1')
    expect(html).not.toContain('qcard-play-btn')
    expect(html).not.toContain('<img')
    expect(html).toContain('qcard--compact')
  })
  it('click shows the still image and a play button, no player yet', () => {
    const html = renderToStaticMarkup(<QuoteCard inlineVideo="click" place="Testville, AZ" quote="q" videoId="7VghnjHd_1w" startSeconds={247} />)
    expect(html).not.toContain('<iframe')
    expect(html).toContain('hqdefault.jpg')
    expect(html).toContain('play the recording of the Testville, AZ meeting here')
  })
  it('without a video id shows the quote with no player', () => {
    const html = renderToStaticMarkup(<QuoteCard inlineVideo="autoplay" place="Testville, AZ" quote="a passage" />)
    expect(html).not.toContain('<iframe')
    expect(html).toContain('a passage')
  })
  it('compact leaves out the AI summary', () => {
    const html = renderToStaticMarkup(<QuoteCard compact place="Testville, AZ" quote="q" summary="A summary." />)
    expect(html).not.toContain('qcard-summary-label')
  })
  it('compact is person-first: quote, then who said it, then meeting · place · date; no filler (#1277)', () => {
    const html = renderToStaticMarkup(
      <QuoteCard compact place="Testville, AZ" date="2026-05-07" quote="the quoted words" meeting="City Council" speakerName="Test P." role="Resident" stanceNote="Public: Against" />,
    )
    const q = html.indexOf('the quoted words')
    const who = html.indexOf('Test P.')
    const at = html.indexOf('City Council · Testville, AZ · May 7, 2026')
    expect(html.indexOf('qcard-role')).toBeGreaterThan(q)
    expect(html.indexOf('qcard-role')).toBeLessThan(who)
    expect(q).toBeGreaterThan(-1)
    expect(who).toBeGreaterThan(q)
    expect(at).toBeGreaterThan(who)
    expect(html).not.toContain('In the meeting')
    const bare = renderToStaticMarkup(<QuoteCard compact place="Testville, AZ" quote="words" />)
    expect(bare).not.toContain('In the meeting')
    expect(bare).not.toContain('qcard-speaker')
  })
  it('names related state bills only when present, with what they do and their status, without comparing to the title (#1136, #1786)', () => {
    const bills = [
      { bill_id: 'b1', identifier: 'HB 1', title: 'A test moratorium', category: 'restrict' as const, aligns_with_title: true, status: 'passed_chamber', url: 'https://example.test/hb1' },
      { bill_id: 'b2', identifier: 'SB 2', title: null, category: 'incentive' as const, aligns_with_title: false, url: null },
      { bill_id: 'b3', identifier: 'HB 3', title: 'A protection act', category: 'protect' as const, status: 'enacted', url: null },
    ]
    const html = renderToStaticMarkup(<QuoteCard place="Testville, MO" quote="q" relatedBills={bills} />)
    expect(html).toContain('Related state bills')
    expect(html).toContain('href="https://example.test/hb1"')
    expect(html).toContain('HB 1: A test moratorium')
    expect(html).toContain('Restricts · passed chamber')
    expect(html).toContain('Incentivizes')
    expect(html).toContain('Protects · enacted')
    expect(html).not.toContain('agrees with the title')
    expect(html).not.toContain('runs against the title')
    expect(renderToStaticMarkup(<QuoteCard place="T" quote="q" relatedBills={[]} />)).not.toContain('qcard-bills')
    expect(renderToStaticMarkup(<QuoteCard place="T" quote="q" />)).not.toContain('Related state bill')
    // The compact map card names the closest bill as plain text: nothing to click.
    const compact = renderToStaticMarkup(<QuoteCard compact place="T" quote="q" relatedBills={bills} />)
    expect(compact).toContain('HB 1: A test moratorium')
    expect(compact).toContain('Restricts · passed chamber')
    expect(compact).toContain('2 more')
    expect(compact).not.toContain('href="https://example.test/hb1"')
  })
})

describe('QuoteCard chips (#1675)', () => {
  const card = (props: Record<string, unknown> = {}) => renderToStaticMarkup(<QuoteCard place="Testville, MO" date="2026-05-07" quote="q" speakerName="Test P." {...props} />)
  it('shows the role chip before the name, place and date, and the quote before the chips', () => {
    const html = card({ role: 'Resident', side: 'for', item: 'An item' })
    expect(html.indexOf('qcard-quote')).toBeLessThan(html.indexOf('qcard-role'))
    expect(html.indexOf('qcard-role')).toBeLessThan(html.indexOf('qcard-side'))
    expect(html.indexOf('qcard-side')).toBeLessThan(html.indexOf('Test P.'))
    expect(html.indexOf('Test P.')).toBeLessThan(html.indexOf('Testville, MO'))
    expect(html.indexOf('Testville, MO')).toBeLessThan(html.indexOf('May 7, 2026'))
    expect(html).toContain('data-role="resident"')
  })
  it('says "Role not on record" for a missing or not-stated role', () => {
    for (const role of [null, undefined, '', 'Not stated']) expect(card({ role, side: 'for' })).toContain('Role not on record')
  })
  it('keeps the served words for a role it has no kind for', () => {
    const html = card({ role: 'Expert', side: 'against' })
    expect(html).toContain('data-role="other"')
    expect(html).toContain('Expert')
  })
  it('prints the name exactly as served, and leaves a missing name out', () => {
    expect(card({ speakerName: 'Audra T.', role: 'Resident' })).toContain('>Audra T.<')
    const none = card({ speakerName: null, role: 'Resident', side: 'for' })
    expect(none).not.toContain('qcard-name')
    expect(none).toContain('Testville, MO')
  })
  it('gives a resident and an official different words and different icons', () => {
    const res = card({ role: 'Resident' })
    const off = card({ role: 'Mayor' })
    expect(res).toContain('qcard-role--resident')
    expect(off).toContain('qcard-role--official')
    expect(res.match(/<path d="([^"]+)"/)![1]).not.toBe(off.match(/<path d="([^"]+)"/)![1])
    expect(off).toContain('Official · Mayor')
  })
  it('never gives a role chip a stance colour', () => {
    const html = card({ role: 'Resident', side: 'for' })
    const roleChip = html.match(/<span class="qcard-role[^>]*>/)![0]
    expect(roleChip).not.toContain('style=')
    const css = readFileSync(new URL('./QuoteCard.css', import.meta.url), 'utf8')
    const roleRules = css.match(/\.qcard-role[^{]*\{[^}]*\}/g)!.join('\n').toLowerCase()
    for (const c of [BOX_COLORS.for, BOX_COLORS.against, BOX_COLORS.neutral, QUESTION_COLOR]) expect(roleRules).not.toContain(c.toLowerCase())
  })
  it('draws the position chip in the stance colour, with the stance words', () => {
    const cases: [Stance, string, string][] = [
      ['for', 'Spoke for', BOX_COLORS.for],
      ['against', 'Spoke against', BOX_COLORS.against],
      ['question', 'Asked a question', QUESTION_COLOR],
      ['neutral', 'Took no side', BOX_COLORS.neutral],
    ]
    for (const [side, words, colour] of cases) {
      const html = card({ side })
      expect(html).toContain(`data-side="${side}"`)
      expect(html).toContain(`>${words}<`)
      expect(html.toLowerCase()).toContain(`background:${colour.toLowerCase()}`)
      const { color, background } = positionChipColors(side)
      expect(contrastRatio(background, color)).toBeGreaterThanOrEqual(4.5)
    }
  })
  it('shows no chips when the record has no speaker', () => {
    const html = renderToStaticMarkup(<QuoteCard place="Testville, MO" quote="q" meeting="Council" />)
    expect(html).not.toContain('qcard-role')
    expect(html).not.toContain('qcard-side')
  })
})

// Test-only wording: nothing here is served by the app.
describe('QuoteCard counts line (#1691)', () => {
  const counts = 'Testville: 7 meetings where a topic came up; 3 spoke against · 2 spoke for.'
  it('puts the counts above the quote', () => {
    const html = renderToStaticMarkup(<QuoteCard compact place="Testville, MO" quote="a passage" side="against" speakerName="Test P." role="Resident" counts={counts} />)
    expect(html).toContain(counts)
    expect(html.indexOf('qcard-counts')).toBeGreaterThan(-1)
    expect(html.indexOf('qcard-counts')).toBeLessThan(html.indexOf('<blockquote'))
  })
  it('with counts and no quote draws no blockquote, chips, speaker or empty element, and keeps the children', () => {
    const html = renderToStaticMarkup(
      <QuoteCard compact place="" quote="" counts={counts}>
        <a className="map-hover-open">Open</a>
      </QuoteCard>,
    )
    expect(html).toContain(counts)
    expect(html).toContain('map-hover-open')
    for (const gone of ['<blockquote', 'qcard-chips', 'qcard-role', 'qcard-side', 'qcard-speaker', 'qcard-where', 'qcard-meeting', '<img']) expect(html).not.toContain(gone)
    expect(html).not.toMatch(/<(p|span|div|figcaption)[^>]*><\/(p|span|div|figcaption)>/)
  })
  it('draws no counts element without a line or with a blank one', () => {
    expect(renderToStaticMarkup(<QuoteCard compact place="T" quote="q" />)).not.toContain('qcard-counts')
    expect(renderToStaticMarkup(<QuoteCard compact place="T" quote="q" counts="  " />)).not.toContain('qcard-counts')
  })
})

// Test-only wording: nothing here is served by the app.
describe('QuoteCard speaker first (#2450, the map quote cards)', () => {
  it('leads with the name and role, then the quote, and does not repeat the name under it', () => {
    const html = renderToStaticMarkup(
      <QuoteCard compact speakerFirst place="Testville, AL" date="2026-05-07" quote="the <mark>shelter</mark> words" meeting="City Council" speakerName="Test P." role="Resident" counts="Testville · 5 meetings" />,
    )
    expect(html).toContain('qcard--lead')
    expect(html.indexOf('qcard-lead-name')).toBeLessThan(html.indexOf('<blockquote'))
    expect(html.match(/Test P\./g)).toHaveLength(1)
    expect(html).toContain('Testville, AL · City Council · May 7, 2026')
    expect(html).toContain('Testville · 5 meetings')
  })
  it('says the record names no one, in one small line, and still gives place and date', () => {
    const html = renderToStaticMarkup(<QuoteCard compact speakerFirst place="Testville, AL" date="2026-05-07" quote="words" meeting="Council" />)
    expect(html).toContain('Speaker not named in the record')
    expect(html).toContain('Testville, AL · Council · May 7, 2026')
    expect(html).not.toContain('qcard-lead-name')
  })
  it('shows the date once when the meeting title already holds it (#2979)', () => {
    const title = 'Tuscaloosa Projects Committee Meeting - Apr 21, 2026'
    const html = renderToStaticMarkup(<QuoteCard compact speakerFirst place="Tuscaloosa County, AL" date="2026-04-21" quote="words" meeting={title} speakerName="Test P." />)
    // #3057: the map card leads with the place, then the meeting; #2979: its date shows once.
    expect(html).toContain(`Tuscaloosa County, AL · ${title}`)
    expect(html.match(/Apr 21, 2026/g)).toHaveLength(1)
    const full = renderToStaticMarkup(<QuoteCard place="Tuscaloosa County, AL" date="2026-04-21" quote="words" meeting={title} />)
    expect(full.match(/Apr 21, 2026/g)).toHaveLength(1)
    const wide = renderToStaticMarkup(
      <QuoteCard layout="media-meta-quote" compact speakerFirst place="Tuscaloosa County, AL" date="2026-04-21" meeting={title} counts="Alabama · 9 meetings" quote="words" videoId="7VghnjHd_1w" />,
    )
    expect(wide.match(/Apr 21, 2026/g)).toHaveLength(1)
  })
  it('a counts-only card has no speaker line', () => {
    const html = renderToStaticMarkup(<QuoteCard compact speakerFirst place="" quote="" counts="Testville · 5 meetings" />)
    expect(html).not.toContain('qcard-lead')
    expect(html).not.toContain('Speaker not named')
  })
  it('sets no label in all caps (#2456)', () => {
    const css = readFileSync(new URL('./QuoteCard.css', import.meta.url), 'utf8') + readFileSync(new URL('./CountyMeetingPager.css', import.meta.url), 'utf8')
    expect(css).not.toMatch(/text-transform:\s*uppercase/)
    expect(css).not.toMatch(/letter-spacing/)
  })
})

// Test-only wording: nothing here is served by the app.
describe('QuoteCard layout="media-meta-quote" (#2609)', () => {
  const long = 'we came tonight to talk about the <mark>short-term rental</mark> rules. ' + 'Every word is shown. '.repeat(30) + 'The end.'
  const card = (o: Partial<Parameters<typeof QuoteCard>[0]> = {}) =>
    renderToStaticMarkup(
      <QuoteCard layout="media-meta-quote" compact speakerFirst place="Testville, MS" date="2026-05-07" meeting="City Council" counts="Mississippi · 119 meetings" quote={long} videoId="7VghnjHd_1w" startSeconds={60} speakerName="Test F." {...o}>
        <button type="button">Click Mississippi to see its counties</button>
      </QuoteCard>,
    )

  it('puts the video and its details in one row, then the speaker and the full quote', () => {
    const html = card()
    const at = (s: string) => html.indexOf(s)
    expect(html).toContain('data-layout="media-meta-quote"')
    // Order (#3057): media, the place, the meeting and date, the totals (secondary), the drill link, then the speaker and the quote.
    expect(at('hqdefault.jpg')).toBeGreaterThan(-1)
    expect(at('hqdefault.jpg')).toBeLessThan(at('Testville, MS'))
    expect(at('Testville, MS')).toBeLessThan(at('City Council · May 7, 2026'))
    expect(at('City Council · May 7, 2026')).toBeLessThan(at('Mississippi · 119 meetings'))
    expect(at('Mississippi · 119 meetings')).toBeLessThan(at('Click Mississippi'))
    expect(at('Click Mississippi')).toBeLessThan(at('Test F.:'))
    expect(at('Test F.:')).toBeLessThan(at('we came tonight'))
    // The quote is the API's whole passage, with no ellipsis added.
    expect(html).toContain('The end.')
    expect(html).not.toContain('…')
    expect(html).toMatch(/<mark[^>]*>short-term rental<\/mark>/)
  })

  it('says "Speaker not named in the record:" when the record names no one', () => {
    const html = card({ speakerName: null })
    expect(html).toContain('Speaker not named in the record:')
    expect(html.indexOf('Speaker not named in the record:')).toBeLessThan(html.indexOf('we came tonight'))
  })

  it('without the counts line, the place leads the details and no totals are drawn (#3057)', () => {
    const html = card({ counts: null })
    expect(html.indexOf('Testville, MS')).toBeLessThan(html.indexOf('City Council · May 7, 2026'))
    expect(html).not.toContain('data-counts')
    expect(html).not.toContain('Mississippi · 119')
  })

  it('shows the role when the record has no name, and "not named" only with neither (#3057)', () => {
    const roleOnly = card({ speakerName: null, role: 'Resident' })
    expect(roleOnly).toContain('Resident:')
    expect(roleOnly).not.toContain('Speaker not named in the record')
    expect(card({ speakerName: 'Rob D.', role: 'Resident' })).toContain('Rob D. · Resident:')
    expect(card({ speakerName: null, role: null })).toContain('Speaker not named in the record:')
    expect(card({ speakerName: null, role: '  ' })).toContain('Speaker not named in the record:')
  })

  it('a card with no video draws no empty video box, only a small "No video" note with the details (#3179)', () => {
    const html = card({ videoId: null })
    expect(html).toContain('data-layout="media-meta-quote"')
    expect(html).toContain('data-no-video=""')
    expect(html).toContain('No video')
    expect(html).not.toContain('No video of this meeting')
    expect(html).not.toContain('qcard-media')
    expect(html).toContain('is-novideo')
    expect(html).not.toContain('<img')
    expect(html).not.toContain('<iframe')
    expect(card()).not.toContain('data-no-video')
  })

  it('a counts card with no quote has the note and its counts, no empty video box (#3179)', () => {
    const html = renderToStaticMarkup(<QuoteCard layout="media-meta-quote" compact counts="California · 1,194 meetings" place="" quote="" />)
    expect(html).toContain('data-no-video=""')
    expect(html).not.toContain('qcard-media')
    expect(html).toContain('California · 1,194 meetings')
    expect(html).not.toContain('data-quote')
  })
})

// Test-only wording: nothing here is served by the app.
describe('QuoteCard map hover card without a video (#3057)', () => {
  const card = (o: Partial<Parameters<typeof QuoteCard>[0]> = {}) =>
    renderToStaticMarkup(<QuoteCard compact speakerFirst place="Testville, MS" date="2026-05-07" meeting="City Council" quote="a passage" {...o} />)

  it('leads with the place, the meeting and the date on one line, then the speaker and the quote', () => {
    const html = card({ speakerName: 'Rob D.' })
    const at = (s: string) => html.indexOf(s)
    expect(at('Testville, MS · City Council · May 7, 2026')).toBeGreaterThan(-1)
    expect(at('Testville, MS · City Council · May 7, 2026')).toBeLessThan(at('Rob D.'))
    expect(at('Rob D.')).toBeLessThan(at('a passage'))
    // Said once: it no longer repeats under the quote.
    expect(html.split('May 7, 2026').length).toBe(2)
    expect(html).not.toContain('data-counts')
  })

  it('a role with no name leads the quote instead of "not named"', () => {
    const html = card({ role: 'Council member' })
    expect(html).toContain('Council member')
    expect(html).not.toContain('Speaker not named in the record')
  })

  it('a quote with neither name nor role says it was not named', () => {
    expect(card()).toContain('Speaker not named in the record')
  })
})

// Test-only wording: nothing here is served by the app.
describe('QuoteCard meeting link on the home map card (#3161)', () => {
  const href = '/meetings/video/AqiDrz7i1Mg?t=4758'
  it('the compact hover card links our meeting page at the quoted second', () => {
    const html = renderToStaticMarkup(
      <QuoteCard compact speakerFirst place="Testville County, AL" quote="a passage" videoId="AqiDrz7i1Mg" startSeconds={4758} analysisUrl={href} />,
    )
    expect(html).toContain(`href="${href}"`)
    expect(html).toContain('Open the meeting at 1:19:18 →')
  })
  it('the media-meta-quote slot card links it too, beside the video', () => {
    const html = renderToStaticMarkup(
      <QuoteCard layout="media-meta-quote" compact speakerFirst place="Testville County, AL" quote="a passage" videoId="AqiDrz7i1Mg" startSeconds={4758} analysisUrl={href} />,
    )
    expect(html).toContain('data-layout="media-meta-quote"')
    expect(html).toContain(`href="${href}"`)
    expect(html).toContain('Open the meeting at 1:19:18 →')
  })
  it('no link without a meeting page', () => {
    for (const layout of [undefined, 'media-meta-quote'] as const) {
      const html = renderToStaticMarkup(<QuoteCard layout={layout} compact speakerFirst place="T" quote="q" videoId="AqiDrz7i1Mg" analysisUrl={null} />)
      expect(html).not.toContain('/meetings/video/')
      expect(html).not.toContain('qcard-analysis')
    }
  })
  it('without a start second the link says only the meeting', () => {
    const html = renderToStaticMarkup(<QuoteCard compact place="T" quote="q" analysisUrl="/meetings/video/AqiDrz7i1Mg" />)
    expect(html).toContain('Open the meeting →')
  })
})

// #3494: the map's meeting popup shows a still, never a player, and the badge only when the recording opens.
describe('QuoteCard still image (#3494)', () => {
  const base = { place: 'Testville, MO', date: '2026-05-07', quote: 'a passage', videoId: '7VghnjHd_1w', startSeconds: 247, compact: true }
  it('links the still to the quote moment, with the play badge, and loads no player', () => {
    const html = renderToStaticMarkup(
      <QuoteCard {...base} inlineVideo="autoplay" thumbnailUrl="https://i.ytimg.com/vi/7VghnjHd_1w/hqdefault.jpg" playHref="/meetings/m1?t=247" />,
    )
    expect(html).toContain('src="https://i.ytimg.com/vi/7VghnjHd_1w/hqdefault.jpg"')
    expect(html).toMatch(/<a class="qcard-media" href="\/meetings\/m1\?t=247"[^>]*data-still-media=""/)
    expect(html).toContain('data-play-badge=""')
    expect(html).not.toContain('<iframe')
    expect(html).not.toContain('target="_blank"')
  })
  it('shows no play badge and nothing to click when the recording has nowhere to open', () => {
    const html = renderToStaticMarkup(<QuoteCard {...base} thumbnailUrl="https://example.test/frame.jpg" playHref={null} />)
    expect(html).toContain('src="https://example.test/frame.jpg"')
    expect(html).toContain('qcard-media--still')
    expect(html).not.toContain('data-play-badge')
    expect(html).not.toMatch(/<a class="qcard-media"/)
  })
  it('has no image box without a thumbnail, even with a video id', () => {
    const html = renderToStaticMarkup(<QuoteCard {...base} thumbnailUrl={null} playHref="/meetings/m1?t=247" />)
    expect(html).not.toContain('<img')
    expect(html).not.toContain('data-still-media')
    expect(html).not.toContain('data-play-badge')
  })
})


// #2457: the reason line under a side, in the speaker's own words. Test-only wording.
describe('QuoteCard stance reason (#2457)', () => {
  const base = { place: 'Testville, MO', date: '2026-05-07', quote: 'a <mark>data center</mark> passage', speakerName: 'Test P.' }

  it('shows "Against, because" with the verbatim words under the side', () => {
    const html = renderToStaticMarkup(<QuoteCard {...base} side="against" stanceEvidence="we   do not want it here" />)
    expect(html).toContain('data-reason="against"')
    expect(html).toContain('Against, because:</span> “we do not want it here”')
  })

  it('shows it in the map card and the wide column layout too', () => {
    const compact = renderToStaticMarkup(<QuoteCard {...base} compact speakerFirst side="for" stanceEvidence="jobs for our town" />)
    expect(compact).toContain('For, because:</span> “jobs for our town”')
    const wide = renderToStaticMarkup(
      <QuoteCard {...base} compact speakerFirst layout="media-meta-quote" videoId="7VghnjHd_1w" side="against" stanceEvidence="too much water" />,
    )
    expect(wide).toContain('Against, because:</span> “too much water”')
  })

  it('puts the side chip beside the speaker in the wide column layout', () => {
    const wide = renderToStaticMarkup(
      <QuoteCard {...base} compact speakerFirst layout="media-meta-quote" videoId="7VghnjHd_1w" side="against" stanceEvidence="too much water" />,
    )
    expect(wide).toMatch(/qcard-mmq-speaker[^>]*>[^<]*<\/span> <span class="qcard-side qcard-mmq-side" data-side="against"/)
    const none = renderToStaticMarkup(<QuoteCard {...base} compact speakerFirst layout="media-meta-quote" videoId="7VghnjHd_1w" />)
    expect(none).not.toContain('qcard-mmq-side')
  })

  it('leaves the line out with no words, no side, or a side that is not for or against', () => {
    for (const props of [
      { side: 'against' as const, stanceEvidence: '   ' },
      { side: 'against' as const, stanceEvidence: null },
      { side: null, stanceEvidence: 'some words' },
      { side: 'question' as const, stanceEvidence: 'what about noise' },
      { side: 'neutral' as const, stanceEvidence: 'some words' },
    ]) {
      const html = renderToStaticMarkup(<QuoteCard {...base} {...props} />)
      expect(html).not.toContain('qcard-reason')
      expect(html).not.toContain('because:')
    }
  })
})

describe('QuoteCard archive.org audio_url fallback (#3064)', () => {
  const base = { place: 'Testville, GA', quote: 'a <mark>data center</mark> passage' }

  it('renders a native video player with controls and #t= when YouTube is absent', () => {
    const html = renderToStaticMarkup(
      <QuoteCard {...base} layout="media-meta-quote" compact videoId={null} audioUrl="https://archive.org/download/op-test/clip.mp4" startSeconds={95.6} />,
    )
    expect(html).toContain('data-archive-media="video"')
    expect(html).toContain('<video')
    expect(html).toContain('src="https://archive.org/download/op-test/clip.mp4#t=95"')
    expect(html).toContain('controls=""')
    expect(html).not.toContain('data-no-video')
    expect(html).not.toContain('<iframe')
  })

  it('renders a native audio element for audio-only archive.org files', () => {
    const html = renderToStaticMarkup(
      <QuoteCard {...base} videoId={null} audioUrl="https://archive.org/download/op-test/clip.mp3" startSeconds={30} />,
    )
    expect(html).toContain('data-archive-media="audio"')
    expect(html).toContain('<audio')
    expect(html).toContain('src="https://archive.org/download/op-test/clip.mp3#t=30"')
  })

  it('keeps YouTube when both videoId and audioUrl are present', () => {
    const html = renderToStaticMarkup(
      <QuoteCard {...base} videoId="7VghnjHd_1w" audioUrl="https://archive.org/download/op-test/clip.mp4" startSeconds={15} />,
    )
    expect(html).toContain('i.ytimg.com/vi/7VghnjHd_1w/hqdefault.jpg')
    expect(html).not.toContain('data-archive-media')
  })

  it('shows a play button in click mode before loading the archive.org element', () => {
    const html = renderToStaticMarkup(
      <QuoteCard {...base} inlineVideo="click" videoId={null} audioUrl="https://archive.org/download/op-test/clip.mp4" startSeconds={120} />,
    )
    expect(html).toContain('qcard-media--archive-btn')
    expect(html).toContain('Hear it at 2:00')
    expect(html).not.toContain('<video')
  })

  it('rejects insecure or non-archive.org URLs and falls back to No video', () => {
    for (const bad of ['http://archive.org/download/op-test/clip.mp4', 'https://evil.example/clip.mp4', 'javascript:alert(1)']) {
      const html = renderToStaticMarkup(<QuoteCard {...base} layout="media-meta-quote" compact videoId={null} audioUrl={bad} />)
      expect(html).toContain('data-no-video=""')
      expect(html).not.toContain('data-archive-media')
      expect(html).not.toContain('<video')
      expect(html).not.toContain('<audio')
    }
  })

  it('does not replace a still-only popup card with an archive.org player', () => {
    const html = renderToStaticMarkup(
      <QuoteCard {...base} videoId={null} thumbnailUrl="https://op.example/m1.jpg" audioUrl="https://archive.org/download/op-test/clip.mp4" />,
    )
    expect(html).toContain('data-still-media=""')
    expect(html).not.toContain('data-archive-media')
  })
})
