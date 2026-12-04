import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import SourceLine from './SourceLine'

// Test-only names and hosts: nothing here is served by the app.
describe('SourceLine (#1700)', () => {
  it('names the source in plain text and links out with the host in the link text', () => {
    const html = renderToStaticMarkup(<SourceLine name="Epoch AI" url="https://www.epoch.ai/data/data-centers" />)
    expect(html).toContain('Source: Epoch AI')
    expect(html).toMatch(/<a href="https:\/\/www\.epoch\.ai\/data\/data-centers"[^>]*>Open on epoch\.ai ↗<\/a>/)
    expect(html).toContain('target="_blank"')
    expect(html).toContain('rel="noopener noreferrer"')
    // The name is never the link.
    expect(html).not.toMatch(/<a [^>]*>[^<]*Epoch AI/)
  })
  it('draws the name with no link when the URL has no usable host', () => {
    const html = renderToStaticMarkup(<SourceLine name="Epoch AI" url="not a url" />)
    expect(html).toContain('Source: Epoch AI')
    expect(html).not.toContain('<a ')
    expect(renderToStaticMarkup(<SourceLine name="Epoch AI" url={null} />)).not.toContain('<a ')
  })
  it('draws the name with no link for a host in the no-link set', () => {
    const html = renderToStaticMarkup(<SourceLine name="A Registry" url="https://www.registry.example.org/f/1" noLink={new Set(['registry.example.org'])} />)
    expect(html).toContain('Source: A Registry')
    expect(html).not.toContain('<a ')
  })
  it('draws nothing when there is neither a name nor a link', () => {
    expect(renderToStaticMarkup(<SourceLine name={null} url={null} />)).toBe('')
  })
  it('draws only the link, with no "Source:" label, when the name is missing', () => {
    const html = renderToStaticMarkup(<SourceLine name={null} url="https://epoch.ai/x" />)
    expect(html).not.toContain('Source:')
    expect(html).toContain('Open on epoch.ai ↗')
  })
})
