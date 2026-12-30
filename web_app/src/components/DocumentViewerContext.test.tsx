// The document dialog's provider (#5714). The dialog itself is Radix's: it keeps the focus inside, closes on Escape and
// holds the page still.
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { DocumentViewerProvider, useDocumentViewer } from './DocumentViewerContext'

function Trigger() {
  return <span>{useDocumentViewer() ? 'has a viewer' : 'no viewer'}</span>
}

describe('DocumentViewerProvider', () => {
  it('gives its page a viewer and draws no dialog until a file is opened', () => {
    const html = renderToStaticMarkup(
      <DocumentViewerProvider>
        <Trigger />
      </DocumentViewerProvider>,
    )
    expect(html).toBe('<span>has a viewer</span>')
    expect(renderToStaticMarkup(<Trigger />)).toContain('no viewer')
  })
})
