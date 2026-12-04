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
