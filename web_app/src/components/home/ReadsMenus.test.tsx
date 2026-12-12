import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import ReadsMenus from './ReadsMenus'

// #3351: the question never collapses to a letter; the Compare menu wraps below instead.
describe('ReadsMenus', () => {
  const html = (q: boolean, l: boolean) => renderToStaticMarkup(<ReadsMenus question={q ? <span>Question</span> : null} layer={l ? <span>Compare</span> : null} />)

  it('lets the row wrap at every width, so Compare can move to the next line', () => {
    const h = html(true, true)
    expect(h).toContain('flex-wrap')
    expect(h).not.toContain('nowrap')
  })

  it('keeps the question at least 22rem wide, or the whole row when narrower', () => {
    expect(html(true, true)).toContain('min-w-[min(100%,22rem)]')
  })

  it('draws nothing without either menu, and only Compare when there is no question', () => {
    expect(html(false, false)).toBe('')
    const h = html(false, true)
    expect(h).toContain('Compare')
    expect(h).not.toContain('data-question-wrap')
    expect(h).not.toContain('w-full')
  })
})
