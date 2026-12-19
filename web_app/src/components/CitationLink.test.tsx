import { describe, expect, it } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import CitationLink from './CitationLink'

const render = (props: Partial<Parameters<typeof CitationLink>[0]>) =>
  renderToStaticMarkup(
    <MemoryRouter>
      <CitationLink meetingId="m1" startSeconds={90} {...props} />
    </MemoryRouter>,
  )

describe('CitationLink (#3064)', () => {
  it('shows name and role when both are present', () => {
    expect(render({ speakerName: 'Jane D.', speakerRole: 'Resident' })).toContain('Jane D., Resident')
  })

  it('shows role alone when name is absent', () => {
    const out = render({ speakerName: null, speakerRole: 'Resident' })
    expect(out).toContain('Said by <span class="font-medium text-gray-900">Resident</span>')
    expect(out).not.toContain('Speaker not identified')
  })

  it('shows name alone when role is absent', () => {
    expect(render({ speakerName: 'Jane D.', speakerRole: null })).toContain('>Jane D.<')
  })

  it('shows Speaker not identified when both are absent or blank', () => {
    expect(render({ speakerName: null, speakerRole: null })).toContain('Speaker not identified')
    expect(render({ speakerName: '  ', speakerRole: '  ' })).toContain('Speaker not identified')
  })
})
