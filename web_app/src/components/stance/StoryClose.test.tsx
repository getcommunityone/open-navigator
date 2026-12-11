import { describe, expect, it } from 'vitest'
import { infoPanelKeepsEscape } from './StoryClose'

// No DOM in this suite, so the document is a stand-in that answers the one selector StoryClose asks.
const docWith = (markers: string[]) => ({
  querySelector: (sel: string) => (markers.includes(sel) ? ({} as Element) : null),
}) as Pick<Document, 'querySelector'>

describe('StoryClose Escape with the ⓘ (#3071)', () => {
  it('keeps Escape for the panel while an ⓘ panel is open, whatever has focus', () => {
    expect(infoPanelKeepsEscape(docWith(['[data-keeps-escape-open]']))).toBe(true)
  })
  it('lets Escape close the story when no ⓘ panel is open', () => {
    expect(infoPanelKeepsEscape(docWith([]))).toBe(false)
  })
})
