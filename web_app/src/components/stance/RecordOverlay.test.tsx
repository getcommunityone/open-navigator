import { createRef } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import RecordOverlay from './RecordOverlay'

// Test-only names and hosts: nothing here is served by the app.
const noop = () => {}
const corner = { h: 'right', v: 'bottom' } as const

describe('RecordOverlay (#1699, #1700)', () => {
  const record = renderToStaticMarkup(
    <RecordOverlay
      content={{ kind: 'record', name: 'Test Site', lines: ['Operating', 'Testville · 2024', '', 'Supported by: a board'], source: { name: 'Epoch AI', url: 'https://epoch.ai/x' } }}
      corner={corner}
      headRef={createRef()}
      onClose={noop}
      onChoose={noop}
    />,
  )
  it('draws a record: a dialog named for the site, its lines, then the source line', () => {
    expect(record).toContain('role="dialog"')
    expect(record).toContain('aria-label="Test Site"')
    expect(record).toContain('data-keeps-escape=""')
    expect(record).toContain('data-h="right"')
    expect(record).toContain('data-v="bottom"')
    expect(record).toContain('dc-tl-card-name')
    expect(record).toContain('aria-label="Close"')
    expect(record.indexOf('Testville')).toBeLessThan(record.indexOf('Source: Epoch AI'))
    expect(record).toContain('Open on epoch.ai ↗')
  })
  it('leaves an empty line out', () => {
    expect(record).not.toContain('<p class="dc-tl-card-meta"></p>')
  })
  it('draws the chooser: a count heading and one button per record', () => {
    const html = renderToStaticMarkup(
      <RecordOverlay
        content={{ kind: 'choices', heading: '2 data center sites here', rows: [{ id: 'a', name: 'Site A', note: 'Operating' }, { id: 'b', name: 'Site B', note: null }] }}
        corner={corner}
        headRef={createRef()}
        onClose={noop}
        onChoose={noop}
      />,
    )
    expect(html).toContain('aria-label="2 data center sites here"')
    expect(html.match(/class="dc-tl-choice"/g)).toHaveLength(2)
    expect(html).toContain('Site B')
    expect(html).not.toContain('Source:')
  })
})
