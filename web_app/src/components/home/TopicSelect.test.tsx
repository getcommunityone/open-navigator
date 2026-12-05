import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { TopicSelect } from './HomeStoryTitle'

// #1825: a native select cannot wrap, so a long topic ran past the title's column, under the map. The word is drawn as
// text that wraps, and the select lies over it, unseen, for the click, the keyboard and screen readers.
describe('TopicSelect', () => {
  const html = renderToStaticMarkup(
    <TopicSelect word="Flock and license plate readers" control={{ value: 'flock', options: [{ value: 'flock', label: 'Flock' }, { value: 'data-centers', label: 'Data centers' }], onPick: () => {} }} />,
  )
  it('draws the word as wrapping text', () => {
    expect(html).toMatch(/<span class="home-topic-word"[^>]*>Flock and license plate <span class="home-topic-last">readers<span class="stance-blank-caret">/)
  })
  it('keeps a labelled select for the keyboard and screen readers', () => {
    expect(html).toContain('aria-label="Topic"')
    expect(html).toMatch(/<select[^>]*class="home-topic-select"/)
  })
})
