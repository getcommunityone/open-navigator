import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import BasisLine from './BasisLine'

describe('BasisLine', () => {
  it('shows the first sentence and puts the rest behind "How we counted"', () => {
    const html = renderToStaticMarkup(<BasisLine className="b" text="Most were against: 6 of 8. Of 71 read, 8 spoke." />)
    expect(html).toContain('<p class="b">Most were against: 6 of 8.</p>')
    expect(html).toMatch(/<details[^>]*><summary>How we counted<\/summary><p class="b">Of 71 read, 8 spoke\.<\/p><\/details>/)
  })
  it('has no panel for a single sentence', () => {
    expect(renderToStaticMarkup(<BasisLine className="b" text="Only one." />)).not.toContain('<details')
  })
  it('folds the lead behind "How we counted" without dropping it (#3179)', () => {
    const html = renderToStaticMarkup(<BasisLine className="b" foldLead text="Most were against: 6 of 8. Of 71 read, 8 spoke." />)
    expect(html).not.toMatch(/^<p/)
    expect(html).toMatch(/<details[^>]*><summary>How we counted<\/summary><p class="b">Most were against: 6 of 8\. Of 71 read, 8 spoke\.<\/p><\/details>/)
    expect(renderToStaticMarkup(<BasisLine className="b" foldLead text="Only one." />)).toContain('<summary>How we counted</summary><p class="b">Only one.</p>')
  })
  it('hideLead still wins over foldLead, and with nothing left there is no line', () => {
    expect(renderToStaticMarkup(<BasisLine className="b" hideLead foldLead text="Most were against: 6 of 8. Of 71 read, 8 spoke." />)).toBe('')
  })
  it('claims nothing while the counts are loading, and holds its line (#3687)', () => {
    const html = renderToStaticMarkup(
      <BasisLine className="b" pending text="Not enough recorded meetings in Georgia discuss data centers yet to say more.">
        <p>Recordings</p>
      </BasisLine>,
    )
    expect(html).not.toContain('Not enough')
    expect(html).not.toContain('Recordings')
    expect(html).toBe('<p class="b" aria-hidden="true">\u00a0</p>')
  })
})
