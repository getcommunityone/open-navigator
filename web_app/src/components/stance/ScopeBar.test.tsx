import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import ScopeBar from './ScopeBar'

const bar = (heading?: string) =>
  renderToStaticMarkup(
    <MemoryRouter>
      <ScopeBar
        backTo="/"
        backLabel="Data stories"
        title="The Data Center Story"
        label="National"
        stateCode={undefined}
        stateName={null}
        city={null}
        current="Overview"
        heading={heading ? <h1>{heading}</h1> : undefined}
        placeOpen={false}
        onPlaceOpenChange={() => {}}
        onApply={() => {}}
      />
    </MemoryRouter>,
  )

describe('the story\'s bar says when it carries the place and topic controls (#1764)', () => {
  it('is marked when its heading is the sentence whose blanks are the controls', () => {
    // On a phone the site header leaves out its row of topic chips when this mark is in the page.
    expect(bar('Oregon talked about data centers')).toMatch(/<header class="stance-top" data-story-bar=""/)
  })

  it('is not marked when it has no such heading, so a page without the controls keeps the chips', () => {
    expect(bar()).toMatch(/<header class="stance-top">/)
    expect(bar()).not.toContain('data-story-bar')
  })
})

describe('mobile story bar top spacing (#4783, #4791)', () => {
  const css = readFileSync(new URL('../../styles/stance.css', import.meta.url), 'utf8')

  it('gives .stance-story .stance-top balanced top padding on phones below the sticky header', () => {
    const mobileBlock = css.match(/@media\s*\(max-width:\s*767px\)\s*\{\s*\.stance-story \.stance-top\s*\{([^}]*)\}/s)
    expect(mobileBlock, 'expected mobile .stance-story .stance-top rule in stance.css').toBeTruthy()
    const body = mobileBlock![1]
    const padTop = body.match(/padding-top:\s*(\d+)px/)
    expect(padTop, 'expected explicit padding-top in px').toBeTruthy()
    expect(Number(padTop![1])).toBeGreaterThanOrEqual(6)
    expect(Number(padTop![1])).toBeLessThanOrEqual(10)
  })

  it('gives the mobile story bottom bar and fixed Next button balanced bottom inset so neither clips (#4791)', () => {
    const sbarBlock = css.match(/\.stance-story\[data-sbar\]\s*\{([^}]*)\}/s)
    expect(sbarBlock, 'expected mobile .stance-story[data-sbar] rule').toBeTruthy()
    const sbarH = sbarBlock![1].match(/--sbar-h:\s*(\d+)px/)
    expect(sbarH).toBeTruthy()
    expect(Number(sbarH![1])).toBeGreaterThanOrEqual(72)

    const barBlock = css.match(/\.story-bottombar\s*\{\s*position:\s*fixed;([^}]*)\}/s)
    expect(barBlock, 'expected mobile fixed .story-bottombar rule').toBeTruthy()
    const barPadBottom = barBlock![1].match(/padding:\s*[^;]*calc\((\d+)px\s*\+\s*env\(safe-area-inset-bottom\)\)/)
    expect(barPadBottom, 'expected explicit safe-area bottom padding on .story-bottombar').toBeTruthy()
    expect(Number(barPadBottom![1])).toBeGreaterThanOrEqual(12)

    const nextBlock = css.match(/@media\s*\(max-width:\s*767px\)\s*\{\s*\.folio \.story-next-fixed\s*\{([^}]*)\}/s)
    expect(nextBlock, 'expected mobile .folio .story-next-fixed rule').toBeTruthy()
    const nextBottom = nextBlock![1].match(/bottom:\s*calc\((\d+)px\s*\+\s*env\(safe-area-inset-bottom\)\)/)
    expect(nextBottom, 'expected explicit safe-area bottom offset on .story-next-fixed').toBeTruthy()
    expect(Number(nextBottom![1])).toBeGreaterThanOrEqual(12)
    expect(nextBlock![1]).toContain('box-sizing: border-box')
  })
})
