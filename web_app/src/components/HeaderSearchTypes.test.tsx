// @vitest-environment node
// The type a search is kept to, shown in the box once chosen (#5817).
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { ChosenType } from './HeaderSearch'

const draw = (kind: Parameters<typeof ChosenType>[0]['kind']) => renderToStaticMarkup(<ChosenType kind={kind} onClear={() => {}} />)

describe('a chosen type', () => {
  it('is one button that names the type and says what pressing it does', () => {
    expect(draw('meetings')).toContain('aria-label="Searching Meetings. Search everything instead"')
    expect(draw('meetings')).toMatch(/>Meetings<span aria-hidden="true">×<\/span><\/button>$/)
  })
  it('shows nothing while everything is searched', () => {
    expect(draw('all')).toBe('')
  })
})
