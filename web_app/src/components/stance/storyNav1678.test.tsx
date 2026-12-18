import { readFileSync } from 'node:fs'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import ProgressPips from './ProgressPips'

describe('story navigation names (#1678)', () => {
  it('prints each screen name on the wide-screen progress segments', () => {
    const html = renderToStaticMarkup(
      <ProgressPips count={3} active={1} labels={['Overview', 'Coming up', 'Who spoke up']} onJump={() => {}} />,
    )
    expect(html).toContain('stance-pip-name')
    expect(html).toContain('Overview')
    expect(html).toContain('Coming up')
    expect(html).toContain('Who spoke up')
    expect(html).toContain('aria-label="2 of 3: Coming up"')
  })

  it('says where the reader is in one form, "2 of 3", never "One to go" beside it (#4566)', () => {
    const html = renderToStaticMarkup(
      <ProgressPips count={3} active={1} labels={['Overview', 'Coming up', 'Who spoke up']} onJump={() => {}} />,
    )
    expect(html).toMatch(/class="stance-pips-left"[^>]*>2 of 3</)
    expect(html).not.toMatch(/to go|Last one/)
    expect(renderToStaticMarkup(<ProgressPips count={3} active={2} />)).toMatch(/>3 of 3</)
  })

  const css = readFileSync(new URL('../../styles/stance.css', import.meta.url), 'utf8')

  it('shows a scrollbar on a pinned story column and leaves room under the fixed Next', () => {
    expect(css).toContain('scrollbar-width: thin')
    expect(css).toMatch(/\.stance-game\[data-mode='pinned'\] \.stance-act \{[^}]*padding: 16px 48px 88px 28px/s)
    expect(css).toContain('.stance-more-below')
  })

  it('leaves the same room under the fixed Next on a wide reduced-motion screen (#4568)', () => {
    expect(css).toMatch(/\.stance-story\[data-fade\] \.stance-act \{[^}]*padding: 16px 48px calc\(88px \+ env\(safe-area-inset-bottom\)\) 28px/s)
  })

  it('does not repeat the screen name in the bar and the box on a wide screen', () => {
    expect(css).toContain('.stance-story .stance-top:has(.stance-pips.is-jump) .stance-counter { display: none; }')
    expect(css).toContain('.stance-story .stance-card-title { display: none; }')
  })
})
