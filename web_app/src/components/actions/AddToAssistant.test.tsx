import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import AddToAssistant from './AddToAssistant'

describe('AddToAssistant (#2307)', () => {
  it('renders nothing until the hosted address is set', () => {
    expect(renderToStaticMarkup(<AddToAssistant url={null} />)).toBe('')
  })

  it('shows the button once an address is set', () => {
    const html = renderToStaticMarkup(<AddToAssistant url="https://www.communityone.com/mcp" />)
    expect(html).toContain('data-add-to-assistant')
    expect(html).toContain('Add to your AI assistant')
  })
})
