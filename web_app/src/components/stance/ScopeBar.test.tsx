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

describe('mobile story bar top spacing (#4783)', () => {
  const css = readFileSync(new URL('../../styles/stance.css', import.meta.url), 'utf8')

  it('gives .stance-story .stance-top comfortable top padding on phones below the sticky header', () => {
    const mobileBlock = css.match(/@media\s*\(max-width:\s*767px\)\s*\{\s*\.stance-story \.stance-top\s*\{([^}]*)\}/s)
    expect(mobileBlock, 'expected mobile .stance-story .stance-top rule in stance.css').toBeTruthy()
    const body = mobileBlock![1]
    const padTop = body.match(/padding-top:\s*(\d+)px/)
    expect(padTop, 'expected explicit padding-top in px').toBeTruthy()
    expect(Number(padTop![1])).toBeGreaterThanOrEqual(12)
  })
})
