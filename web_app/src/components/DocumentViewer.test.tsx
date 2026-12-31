// The document viewer (#5714). react-pdf is stood in for: it needs a canvas, and Promise.withResolvers that CI's Node
// doesn't have.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import DocumentViewer, { OriginalOnlyCard, PdfPages, PdfToolbar } from './DocumentViewer'

vi.mock('react-pdf', () => ({
  Document: () => null,
  Page: ({ pageNumber }: { pageNumber: number }) => <canvas data-drawn={pageNumber} />,
  pdfjs: { GlobalWorkerOptions: {} },
}))

const URL = 'https://example.gov/agenda.pdf'
const count = (html: string, part: string) => html.split(part).length - 1

describe('DocumentViewer', () => {
  it('offers the original and a download while the file loads', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <DocumentViewer url={URL} label="Agenda" caption="December 7, 2026" />
      </MemoryRouter>,
    )
    expect(html).toContain('Loading the file…')
    // Without it the page grows as wide as a zoomed PDF on a phone (the compare page), instead of scrolling inside the box.
    expect(html).toContain('class="mb-6 min-w-0 ')
    expect(html).toContain(`href="${URL}" target="_blank"`)
    expect(html).toContain(`href="/api/document/proxy?url=${encodeURIComponent(URL)}" download="agenda-december-7-2026.pdf"`)
  })

  it('shows one button, the original, for a file it cannot show', () => {
    const word = renderToStaticMarkup(<OriginalOnlyCard url={URL} noun="Word document" />)
    expect(word).toContain('This is a Word document, so we can’t show it here.')
    expect(count(word, '<a ')).toBe(1)
    expect(word).toContain('Open the original')
    expect(renderToStaticMarkup(<OriginalOnlyCard url={URL} noun="file" />)).toContain('We can’t show this file here.')
    expect(renderToStaticMarkup(<OriginalOnlyCard url={URL} />)).toContain('We couldn’t load this file here.')
  })

  it('never calls a copy archive.org saved the original', () => {
    const saved = 'https://web.archive.org/web/20260201000000if_/https://example.gov/a.pdf'
    const card = renderToStaticMarkup(<OriginalOnlyCard url={saved} />)
    const viewer = renderToStaticMarkup(
      <MemoryRouter>
        <DocumentViewer url={saved} label="Agenda" />
      </MemoryRouter>,
    )
    expect(card).toContain('Open the copy archive.org saved')
    expect(viewer).toContain('Open at archive.org')
    expect(card + viewer).not.toMatch(/original</)
  })

  it('says which page of how many, with zoom buttons that stop at the ends', () => {
    const html = renderToStaticMarkup(<PdfToolbar page={3} pages={12} zoom={0.75} onZoom={() => {}} />)
    expect(html).toContain('Page 3 of 12')
    expect(html).toMatch(/aria-label="Zoom out"[^>]*disabled=""/)
    expect(html).not.toMatch(/aria-label="Zoom in"[^>]*disabled=""/)
  })

  it('keeps a place for all 500 pages of a packet and draws only the ones asked for', () => {
    const heights = Array.from({ length: 500 }, () => 900)
    const html = renderToStaticMarkup(<PdfPages heights={heights} width={700} first={1} last={3} onRatio={() => {}} />)
    expect(count(html, 'data-page=')).toBe(500)
    expect(count(html, 'data-drawn=')).toBe(3)
    // Nothing is drawn before the width is known.
    expect(renderToStaticMarkup(<PdfPages heights={[0]} width={0} first={1} last={1} onRatio={() => {}} />)).not.toContain('data-drawn=')
  })
})
