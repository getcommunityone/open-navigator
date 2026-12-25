import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import HomeStoryTitle, { TopicSelect } from './HomeStoryTitle'

// #1825: a native select cannot wrap, so a long topic ran past the title's column, under the map. The word is drawn as
// text that wraps, and the select lies over it, unseen, for the click, the keyboard and screen readers.
describe('TopicSelect', () => {
  const html = renderToStaticMarkup(
    <TopicSelect word="Flock and license plate readers" control={{ value: 'flock', options: [{ value: 'flock', label: 'Flock' }, { value: 'data-centers', label: 'Data centers' }], onPick: () => {} }} />,
  )
  it('draws the word as wrapping text', () => {
    expect(html).toMatch(/<span class="home-topic-word"><span aria-hidden="true">Flock and license plate <\/span><span class="home-topic-last"><span aria-hidden="true">readers<span class="stance-blank-caret">/)
  })
  it('keeps a labelled select for the keyboard and screen readers', () => {
    expect(html).toContain('aria-label="Topic"')
    expect(html).toMatch(/<select[^>]*class="home-topic-select"/)
  })
})

// The title's closing period sat alone on a line under a topic that wrapped: it now rides on the topic's last word.
describe('TopicSelect closing punctuation', () => {
  const control = { value: 'flock', options: [{ value: 'flock', label: 'Flock' }], onPick: () => {} }
  it('keeps the period on the line of the last word', () => {
    const html = renderToStaticMarkup(<TopicSelect word="Flock and license plate readers" tail="." control={control} />)
    expect(html).toMatch(/<span class="home-topic-last"><span aria-hidden="true">readers<span class="stance-blank-caret">▾<\/span><span class="home-topic-tail">\.<\/span><\/span><\/span>/)
  })
  it('takes the title\'s closing period with it', () => {
    const caption = { template: [{ blank: 'place' }, ' were against ', { blank: 'topic' }, '.'], place: 'America' } as never
    const html = renderToStaticMarkup(<HomeStoryTitle caption={caption} topic="Flock and license plate readers" scope={{} as never} topicControl={control} />)
    expect(html).toContain('<span class="home-topic-tail">.</span>')
    expect(html).not.toMatch(/<\/span>\.$/)
  })
})

// #2832: the ⓘ sat alone on a line under the home title. A word joiner glues it to the title's last word.
describe('HomeStoryTitle ⓘ', () => {
  it('a title that ends on the topic draws the ⓘ on the topic\'s last word, outside the screen-reader-hidden text', () => {
    const control = { value: 'dc', options: [{ value: 'dc', label: 'Data centers' }], onPick: () => {} }
    const caption = { template: [{ blank: 'place' }, ' is divided on ', { blank: 'topic' }, '.'], place: 'America', basis: 'Counted from 12 meetings.' } as never
    const html = renderToStaticMarkup(<HomeStoryTitle caption={caption} topic="data centers" scope={{} as never} topicControl={control} />)
    expect(html).toMatch(/<span class="home-topic-last"><span aria-hidden="true">centers<span class="stance-blank-caret">▾<\/span><span class="home-topic-tail">\.<\/span><\/span><span class="how-calculated"/)
    expect(html.match(/class="how-calculated"/g)).toHaveLength(1)
  })
  it('a title that ends on text draws the ⓘ with its last word, in a span that doesn\'t wrap', () => {
    const control = { value: 'pb', options: [{ value: 'pb', label: 'Pickleball' }], onPick: () => {} }
    const caption = { template: [{ blank: 'place' }, ' mostly wants the ', { blank: 'topic' }, ' courts.'], place: 'Alabama', basis: 'Counted from 12 meetings.' } as never
    const html = renderToStaticMarkup(<HomeStoryTitle caption={caption} topic="pickleball" scope={{} as never} topicControl={control} />)
    expect(html).toMatch(/ <span class="home-place-nowrap">courts\.<span class="how-calculated"/)
  })
  it('a plain title (no controls) draws the ⓘ with its last word', () => {
    const caption = { template: ['What residents said about data centers.'], place: 'America', basis: 'Counted from 12 meetings.' } as never
    const html = renderToStaticMarkup(<HomeStoryTitle caption={caption} topic="data centers" scope={{} as never} />)
    expect(html).toMatch(/<span class="home-place-nowrap">centers\.<span class="how-calculated"/)
  })
})

// #4773, #5166: the real h2 holds only the plain sentence (sr-only); PlaceControl, TopicSelect (and its <option>s), and the ⓘ
// sit in a sibling div, matching components/stance/SentenceHeading (#2206).
describe('HomeStoryTitle accessible heading (#4773, #5166)', () => {
  it('renders a semantic h2 and keeps dropdown options, carets, place hint, and ⓘ out of it', () => {
    const control = {
      value: 'dc',
      options: [
        { value: 'dc', label: 'Data centers' },
        { value: 'pb', label: 'Pickleball' },
        { value: 'str', label: 'Short-term rentals' },
      ],
      onPick: () => {},
    }
    const caption = {
      template: ['What ', { blank: 'place' }, ' said about ', { blank: 'topic' }, '.'],
      place: 'America',
      basis: 'Counted from 12 meetings.',
    } as never
    const html = renderToStaticMarkup(
      <HomeStoryTitle
        id="home-story-dc"
        className="font-display home-story-headline"
        caption={caption}
        topic="data centers"
        scope={{ stateName: null, stateCode: null, city: null } as never}
        onPlaceApply={() => {}}
        topicControl={control}
      />,
    )
    const h2 = html.match(/<h2[^>]*>(.*?)<\/h2>/)
    expect(h2?.[1]).toBe('What America said about data centers.')
    expect(h2?.[0]).toContain('class="sr-only"')
    expect(h2?.[1]).not.toContain('▾')
    expect(h2?.[1]).not.toContain('Choose a place')
    expect(h2?.[1]).not.toContain('Pickleball')
    expect(h2?.[1]).not.toContain('how-calculated')
    expect(html.indexOf('<select')).toBeGreaterThan(html.indexOf('</h2>'))
    expect(html.indexOf('how-calculated')).toBeGreaterThan(html.indexOf('</h2>'))
    expect(html.indexOf('id="home-story-dc"')).toBeGreaterThan(html.indexOf('</h2>'))
    expect(html).toContain('aria-label="Topic"')
  })
})
