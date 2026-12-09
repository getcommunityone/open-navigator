// #2206: the story h1 is the plain sentence; the select's options are never part of the heading's text.
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import SentenceHeading, { sentenceText, type Blank } from './SentenceHeading'

const topic: Blank = {
  id: 'topic',
  label: 'Topic',
  value: 'str',
  display: 'short-term rentals',
  options: [
    { value: 'dc', label: 'Data centers' },
    { value: 'str', label: 'short-term rentals' },
    { value: 'pb', label: 'Pickleball' },
  ],
  onChange: () => {},
}
const place: Blank = { id: 'place', label: 'Place', value: '', display: 'America', options: [], onChange: () => {} }
const template = [{ blank: 'place' }, ' is divided on ', { blank: 'topic' }, '.']

describe('SentenceHeading', () => {
  it('reads the sentence with each blank as its current choice', () => {
    expect(sentenceText(template, [place, topic])).toBe('America is divided on short-term rentals.')
  })

  it('keeps the options out of the h1 and the controls beside it', () => {
    const html = renderToStaticMarkup(<SentenceHeading template={template} blanks={[place, topic]} />)
    const h1 = html.match(/<h1[^>]*>(.*?)<\/h1>/)
    expect(h1?.[1]).toBe('America is divided on short-term rentals.')
    expect(html.indexOf('<select')).toBeGreaterThan(html.indexOf('</h1>'))
    expect(html).toContain('aria-label="Topic"')
  })
})

// #2832: the headline's ⓘ sat alone on a line under the sentence. It now rides in the last word's no-wrap span.
describe('SentenceHeading after (the ⓘ)', () => {
  const info = <span className="how-calculated">i</span>
  it('draws `after` inside the no-wrap span of the blank that ends the sentence, with its closing mark', () => {
    const html = renderToStaticMarkup(<SentenceHeading template={template} blanks={[place, topic]} after={info} />)
    expect(html).toMatch(/<span class="stance-nowrap">(?:(?!<\/span><span).)*\.<span class="how-calculated">i<\/span><\/span><\/div>/)
  })
  it('draws `after` with the last word when the sentence ends on text', () => {
    const t = [{ blank: 'place' }, ' talked about ', { blank: 'topic' }, ' in 89 meetings.']
    const html = renderToStaticMarkup(<SentenceHeading template={t} blanks={[place, topic]} after={info} />)
    expect(html).toContain('<span> in 89 <span class="stance-nowrap">meetings.<span class="how-calculated">i</span></span></span>')
  })
  it('draws nothing extra without `after`', () => {
    const html = renderToStaticMarkup(<SentenceHeading template={template} blanks={[place, topic]} />)
    expect(html).not.toContain('how-calculated')
  })
})
