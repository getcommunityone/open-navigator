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
    expect(html).toMatch(/<span class="home-topic-word"[^>]*>Flock and license plate <span class="home-topic-last">readers<span class="stance-blank-caret">/)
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
    expect(html).toMatch(/<span class="home-topic-last">readers<span class="stance-blank-caret">▾<\/span><span class="home-topic-tail">\.<\/span><\/span>/)
  })
  it('takes the title\'s closing period with it', () => {
    const caption = { template: [{ blank: 'place' }, ' hates ', { blank: 'topic' }, '.'], place: 'America' } as never
    const html = renderToStaticMarkup(<HomeStoryTitle caption={caption} topic="Flock and license plate readers" scope={{} as never} topicControl={control} />)
    expect(html).toContain('<span class="home-topic-tail">.</span>')
    expect(html).not.toMatch(/<\/span>\.$/)
  })
})
