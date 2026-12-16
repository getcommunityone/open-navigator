import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { SpellingCorrection } from './SpellingCorrection'

describe('SpellingCorrection (#4141)', () => {
  it('names the spelling searched and the one typed', () => {
    const out = renderToStaticMarkup(<SpellingCorrection correctedQuery="walt maddox" correctedFrom="walt madddox" />)
    expect(out).toContain('Showing results for')
    expect(out).toContain('“walt maddox”')
    expect(out).toContain('Nothing matched “walt madddox”.')
  })

  it('renders nothing when the query was searched as typed', () => {
    expect(renderToStaticMarkup(<SpellingCorrection correctedQuery={null} correctedFrom={null} />)).toBe('')
  })
})
